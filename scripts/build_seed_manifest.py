"""Rebuild the deterministic manifest for an already reconciled example store."""

import argparse
import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    value = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def build(seed_root: Path) -> dict:
    database = seed_root / "painter.sqlite3"
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        runs = db.execute(
            """SELECT id, subject, status, stop_reason, created_at,
                      json_extract(summary_json, '$.rounds_completed') AS reviewed_rounds,
                      json_extract(summary_json, '$.model_id') AS model_id,
                      json_extract(summary_json, '$.elapsed_seconds') AS elapsed_seconds
               FROM painting_run ORDER BY created_at, id"""
        ).fetchall()
    files = {}
    for path in sorted(seed_root.rglob("*")):
        if path.is_file() and path.name not in (
            "manifest.json",
            "painter.run.lock",
            "painter.sqlite3-wal",
            "painter.sqlite3-shm",
        ):
            files[path.relative_to(seed_root).as_posix()] = {
                "size": path.stat().st_size,
                "sha256": digest(path),
            }
    return {
        "version": 1,
        "description": "Inspected real-model painting experiments; terminal states preserved.",
        "runs": [dict(row) for row in runs],
        "files": files,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-root", type=Path, default=ROOT / "examples" / "seed-data")
    args = parser.parse_args()
    manifest = build(args.seed_root)
    path = args.seed_root / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {path} with {len(manifest['runs'])} runs and {len(manifest['files'])} files.")


if __name__ == "__main__":
    main()
