"""Validated, crash-recoverable initialization from the bundled example store."""

import fcntl
import json
import os
import shutil
import sqlite3
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path, PurePosixPath

from PIL import Image

from app.infrastructure.persistence.files import atomic_write, sync_directory, valid_run_id
from app.infrastructure.persistence.sqlite import CONVERSATION_KINDS, SQLiteRunStore

SEED_VERSION = 1
STAGE_NAME = ".painter-seed-stage"
MARKER_NAME = ".painter-seed-initializing"


class SeedDataError(RuntimeError):
    """The bundled seed or an interrupted seed publication is invalid."""


def _digest(path: Path) -> str:
    value = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _load_manifest(seed_root: Path) -> tuple[dict, str]:
    path = seed_root / "manifest.json"
    try:
        raw = path.read_bytes()
        manifest = json.loads(raw)
    except (OSError, ValueError, TypeError) as exc:
        raise SeedDataError("Example seed manifest is missing or invalid.") from exc
    if (
        not isinstance(manifest, dict)
        or manifest.get("version") != SEED_VERSION
        or not isinstance(manifest.get("files"), dict)
        or not isinstance(manifest.get("runs"), list)
    ):
        raise SeedDataError("Unsupported example seed manifest.")
    return manifest, sha256(raw).hexdigest()


def _safe_relative(name: str) -> Path:
    pure = PurePosixPath(name)
    if (
        not name
        or pure.is_absolute()
        or ".." in pure.parts
        or pure.as_posix() != name
        or pure.parts[0] not in ("painter.sqlite3", "runs")
        or (pure.parts[0] == "painter.sqlite3" and len(pure.parts) != 1)
        or (pure.parts[0] == "runs" and len(pure.parts) != 3)
    ):
        raise SeedDataError("Example seed manifest contains an unsafe path.")
    if pure.parts[0] == "runs":
        try:
            valid_run_id(pure.parts[1])
        except ValueError as exc:
            raise SeedDataError("Example seed contains an invalid run ID.") from exc
    return Path(*pure.parts)


def _validate_files(seed_root: Path, manifest: dict, *, include_database: bool = True) -> None:
    expected = {}
    for name, metadata in manifest["files"].items():
        relative = _safe_relative(name)
        if not include_database and relative == Path("painter.sqlite3"):
            continue
        if (
            not isinstance(metadata, dict)
            or type(metadata.get("size")) is not int
            or metadata["size"] < 0
            or not isinstance(metadata.get("sha256"), str)
            or len(metadata["sha256"]) != 64
        ):
            raise SeedDataError("Example seed manifest has invalid file metadata.")
        expected[relative.as_posix()] = metadata

    if any(path.is_symlink() for path in seed_root.rglob("*")):
        raise SeedDataError("Example seed must not contain symbolic links.")
    actual = {
        path.relative_to(seed_root).as_posix()
        for path in seed_root.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }
    if not include_database:
        actual.discard("painter.sqlite3")
    if actual != set(expected):
        raise SeedDataError("Example seed file inventory does not match its manifest.")
    for name, metadata in expected.items():
        path = seed_root / name
        if path.is_symlink() or path.stat().st_size != metadata["size"]:
            raise SeedDataError(f"Example seed file size mismatch: {name}")
        if _digest(path) != metadata["sha256"]:
            raise SeedDataError(f"Example seed file hash mismatch: {name}")


def _json_lines(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    except (OSError, ValueError, TypeError) as exc:
        raise SeedDataError(f"Invalid example evidence projection: {path.name}") from exc


def _validate_published_runs(output_root: Path, manifest: dict) -> None:
    expected = {
        name.removeprefix("runs/"): metadata
        for name, metadata in manifest["files"].items()
        if name.startswith("runs/")
    }
    actual = {
        path.relative_to(output_root).as_posix()
        for path in output_root.rglob("*")
        if path.is_file()
    }
    if actual != set(expected):
        raise SeedDataError("Interrupted example run inventory is incomplete.")
    for name, metadata in expected.items():
        path = output_root / name
        if (
            path.is_symlink()
            or path.stat().st_size != metadata["size"]
            or _digest(path) != metadata["sha256"]
        ):
            raise SeedDataError(f"Interrupted example artifact mismatch: {name}")


def validate_seed_store(seed_root: Path) -> dict:
    """Validate byte inventory, database relationships and original artifacts."""
    seed_root = Path(seed_root).resolve()
    manifest, _ = _load_manifest(seed_root)
    _validate_files(seed_root, manifest)
    database = seed_root / "painter.sqlite3"
    try:
        # The distributed snapshot has no WAL. Immutable mode keeps validation
        # read-only even when the bundle is mounted read-only in Docker.
        uri = database.as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise SeedDataError("Example seed database integrity check failed.")
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise SeedDataError("Example seed database schema is unsupported.")
            layout = db.execute("SELECT root_relative FROM store_layout").fetchall()
            if [row[0] for row in layout] != ["runs"]:
                raise SeedDataError("Example seed database has the wrong artifact layout.")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise SeedDataError("Example seed database has broken relationships.")
            runs = db.execute("SELECT * FROM painting_run ORDER BY created_at, id").fetchall()
            expected_ids = [item.get("id") for item in manifest["runs"]]
            if not runs or [row["id"] for row in runs] != expected_ids:
                raise SeedDataError("Example seed run inventory does not match the database.")
            if any(row["status"] not in ("completed", "failed", "interrupted") for row in runs):
                raise SeedDataError("Example seed contains a non-terminal run.")

            if {p.name for p in (seed_root / "runs").iterdir()} != set(expected_ids):
                raise SeedDataError("Example run directories do not match the manifest.")

            for run, record in zip(runs, manifest["runs"], strict=True):
                run_id = valid_run_id(run["id"])
                run_path = seed_root / "runs" / run_id
                summary = json.loads(run["summary_json"])
                for key in ("subject", "status", "stop_reason", "created_at"):
                    if record.get(key) != run[key]:
                        raise SeedDataError(f"Example manifest metadata mismatch: {run_id}")
                for key, summary_key in (
                    ("reviewed_rounds", "rounds_completed"),
                    ("model_id", "model_id"),
                    ("elapsed_seconds", "elapsed_seconds"),
                ):
                    if record.get(key) != summary.get(summary_key):
                        raise SeedDataError(f"Example manifest summary mismatch: {run_id}")
                if json.loads((run_path / "summary.json").read_text()) != summary:
                    raise SeedDataError(f"Example summary projection mismatch: {run_id}")
                event_rows = db.execute(
                    "SELECT sequence, payload_json FROM execution_event "
                    "WHERE run_id = ? ORDER BY sequence",
                    (run_id,),
                ).fetchall()
                if [row["sequence"] for row in event_rows] != list(
                    range(1, len(event_rows) + 1)
                ):
                    raise SeedDataError(f"Example event sequence is incomplete: {run_id}")
                events = [json.loads(row["payload_json"]) for row in event_rows]
                if _json_lines(run_path / "events.jsonl") != events:
                    raise SeedDataError(f"Example event projection mismatch: {run_id}")
                visible = [event for event in events if event["kind"] in CONVERSATION_KINDS]
                if _json_lines(run_path / "conversation.log") != visible:
                    raise SeedDataError(f"Example conversation projection mismatch: {run_id}")

                rounds = db.execute(
                    "SELECT * FROM painting_round WHERE run_id = ? ORDER BY round_number",
                    (run_id,),
                ).fetchall()
                for round_row in rounds:
                    for field, digest_field in (
                        ("image_path", "image_sha256"),
                        ("review_path", "review_sha256"),
                    ):
                        name = round_row[field]
                        if not name:
                            continue
                        path = run_path / name
                        if path.name != name or _digest(path) != round_row[digest_field]:
                            raise SeedDataError(f"Example artifact mismatch: {run_id}/{name}")
                    if round_row["review_path"]:
                        review = json.loads((run_path / round_row["review_path"]).read_text())
                        if review != json.loads(round_row["critic_feedback_json"]):
                            raise SeedDataError(
                                f"Example review differs from database: {run_id}"
                            )
                        if review["image_sha256"] != round_row["image_sha256"]:
                            raise SeedDataError(
                                f"Example review references the wrong image: {run_id}"
                            )

                for image_path in run_path.glob("*.png"):
                    with Image.open(image_path) as image:
                        image.verify()
                    with Image.open(image_path) as image:
                        if image.format != "PNG" or image.size != (200, 200) or image.mode != "RGB":
                            raise SeedDataError(
                                f"Example image is not a 200x200 RGB PNG: {run_id}/{image_path.name}"
                            )
    except SeedDataError:
        raise
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        raise SeedDataError("Example seed store is inconsistent.") from exc
    return manifest


def _copy_seed(seed_root: Path, stage: Path) -> None:
    stage.mkdir()
    shutil.copyfile(seed_root / "manifest.json", stage / "manifest.json")
    shutil.copyfile(seed_root / "painter.sqlite3", stage / "painter.sqlite3")
    shutil.copytree(seed_root / "runs", stage / "runs", copy_function=shutil.copyfile)
    sync_directory(stage / "runs")
    sync_directory(stage)


def _remove_stage(stage: Path) -> None:
    if not stage.exists():
        return
    if stage.is_symlink() or not stage.is_dir():
        raise SeedDataError("Unsafe interrupted example seed staging path.")
    shutil.rmtree(stage)


@contextmanager
def _store_lock(store: SQLiteRunStore):
    store.database.parent.mkdir(parents=True, exist_ok=True)
    with store.database.with_suffix(".run.lock").open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def initialize_seed_store(output_root: Path, seed_root: Path) -> bool:
    """Install the bundle only when no database or unrelated history exists."""
    seed_root = Path(seed_root).resolve()
    output_root = Path(output_root).resolve()
    store = SQLiteRunStore(output_root)
    if store.root.name != "runs":
        raise SeedDataError("Example initialization requires the standard runs layout.")
    base = store.database.parent
    stage = base / STAGE_NAME
    marker = base / MARKER_NAME

    # Normal restarts must not wait for an active CLI painting or require seed files.
    if store.database.exists() and not marker.exists():
        return False

    with _store_lock(store):
        if store.database.exists():
            if not marker.exists():
                return False
            _, manifest_digest = _load_manifest(seed_root)
            if marker.is_file() and marker.read_text(encoding="ascii") == manifest_digest:
                _remove_stage(stage)
                marker.unlink()
                sync_directory(base)
            return False

        if not marker.exists() and output_root.exists() and any(output_root.iterdir()):
            return False
        manifest = validate_seed_store(seed_root)
        _, manifest_digest = _load_manifest(seed_root)
        recovering = marker.is_file()
        if recovering and marker.read_text(encoding="ascii") != manifest_digest:
            raise SeedDataError("Interrupted example initialization uses another seed.")

        root_has_files = output_root.exists() and any(output_root.iterdir())
        if root_has_files:
            if not recovering:
                return False
            _validate_published_runs(output_root, manifest)

        atomic_write(marker, manifest_digest.encode("ascii"))
        _remove_stage(stage)
        _copy_seed(seed_root, stage)
        validate_seed_store(stage)

        if not root_has_files:
            if output_root.exists():
                output_root.rmdir()
            os.replace(stage / "runs", output_root)
            sync_directory(base)
        else:
            shutil.rmtree(stage / "runs")
        os.replace(stage / "painter.sqlite3", store.database)
        sync_directory(base)
        (stage / "manifest.json").unlink()
        stage.rmdir()
        marker.unlink()
        sync_directory(base)
    return True
