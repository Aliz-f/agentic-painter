"""Select eight original distinct-subject runs from the committed seed snapshot.

Never reads or changes the personal runtime data directory.
"""

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from build_seed_manifest import build

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.infrastructure.persistence.seed import validate_seed_store  # noqa: E402

PRIMARY = {
    "c894abc73c8d46dc8f577b02676de0a1": "01-geometric-shapes",
    "c81f77500ea94911a38d2084ae6a03b2": "02-countryside-house",
    "ca0fb304adf2456a8c530a673c38c481": "03-sailboat",
    "adf1c04f368a406ea9d7248ed381659f": "04-blue-robot",
    "71097c4d03c64d598499880ef8a4c42e": "05-mountain-sunset",
    "1a54b88c908b405ca74c6251439f4244": "06-owl",
    "f6d3e6554fef46ac9e96e86c97786399": "07-cactus",
    "54c66647229443b2b71afac7823b67a3": "08-lighthouse",
}
REPEATS = {
    "c33c817961754a3886411af3133f0ba3",
    "643c854f99b741dd95c0c3403092ff24",
}


def select(seed: Path, destination: Path) -> None:
    manifest = validate_seed_store(seed)
    ids = {run["id"] for run in manifest["runs"]}
    if ids not in (set(PRIMARY), set(PRIMARY) | REPEATS):
        raise ValueError("Unexpected seed inventory; review before changing anything.")
    destination.mkdir()
    database = seed / "painter.sqlite3"
    target = destination / database.name
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            dst.execute("PRAGMA foreign_keys=ON")
            with dst:
                for run_id in sorted(ids - set(PRIMARY)):
                    dst.execute("DELETE FROM execution_event WHERE run_id=?", (run_id,))
                    dst.execute("DELETE FROM painting_round WHERE run_id=?", (run_id,))
                    dst.execute("DELETE FROM painting_run WHERE id=?", (run_id,))
            dst.execute("PRAGMA journal_mode=DELETE")
            dst.execute("VACUUM")
            # Verify selected canonical rows are identical, not reconstructed.
            for run_id in PRIMARY:
                for table, field, order in (
                    ("painting_run", "id", "id"),
                    ("painting_round", "run_id", "round_number"),
                    ("execution_event", "run_id", "sequence"),
                ):
                    query = f"SELECT * FROM {table} WHERE {field}=? ORDER BY {order}"
                    if src.execute(query, (run_id,)).fetchall() != dst.execute(
                        query, (run_id,)
                    ).fetchall():
                        raise ValueError("Selected canonical rows changed.")
    (destination / "runs").mkdir()
    for run_id in PRIMARY:
        shutil.copytree(seed / "runs" / run_id, destination / "runs" / run_id)
    selected = build(destination)
    expected = {
        path: meta
        for path, meta in manifest["files"].items()
        if path.startswith("runs/") and path.split("/")[1] in PRIMARY
    }
    if {p: m for p, m in selected["files"].items() if p.startswith("runs/")} != expected:
        raise ValueError("Selected original artifacts changed.")
    (destination / "manifest.json").write_text(
        json.dumps(selected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    validate_seed_store(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Replace the tracked seed only")
    args = parser.parse_args()
    seed = ROOT / "examples" / "seed-data"
    manifest = validate_seed_store(seed)
    ids = {run["id"] for run in manifest["runs"]}
    if ids not in (set(PRIMARY), set(PRIMARY) | REPEATS):
        raise SystemExit("Unexpected seed inventory; nothing changed.")
    for run in manifest["runs"]:
        print(PRIMARY.get(run["id"], "EXCLUDE repeat"), run["id"], run["status"])
    if ids == set(PRIMARY):
        print("Eight primary runs already selected; nothing changed.")
        return
    if not args.apply:
        print("Preview only. Use --apply after reviewing the selection.")
        return
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--", "examples/seed-data"], cwd=ROOT, text=True
    ).strip():
        raise SystemExit("Commit or reconcile existing seed changes first.")
    with tempfile.TemporaryDirectory(dir=seed.parent, prefix=".seed-selection-") as directory:
        stage = Path(directory) / "selected"
        previous = Path(directory) / "previous"
        select(seed, stage)
        seed.rename(previous)
        try:
            stage.rename(seed)
        except BaseException:
            previous.rename(seed)
            raise
    print("Selected and verified eight original runs. Review Git diff and commit the seed.")


if __name__ == "__main__":
    main()
