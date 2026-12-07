"""Offline regression tests for selection and packaging safeguards."""

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from prepare_submission import inspect_path, scan_evidence  # noqa: E402
from select_submission_seed import PRIMARY, select, validate_seed_store  # noqa: E402

SEED = SCRIPTS.parent / "examples" / "seed-data"


def test_selection_preserves_all_selected_original_artifacts(tmp_path):
    original = validate_seed_store(SEED)
    stage = tmp_path / "selected"
    select(SEED, stage)
    selected = validate_seed_store(stage)
    assert [run["id"] for run in selected["runs"]] == list(PRIMARY)
    assert {p: m for p, m in selected["files"].items() if p.startswith("runs/")} == {
        p: m
        for p, m in original["files"].items()
        if p.startswith("runs/") and p.split("/")[1] in PRIMARY
    }
    assert validate_seed_store(SEED) == original


@pytest.mark.parametrize(
    "name",
    [
        "../escape",
        "/absolute",
        ".env",
        "backend/.env.local",
        "data/runs/private.png",
        "backend/.venv/file",
        "frontend/node_modules/file",
        "examples/seed-data/painter.sqlite3-wal",
    ],
)
def test_archive_rejects_runtime_or_private_paths(name):
    with pytest.raises(ValueError):
        inspect_path(name)


def test_archive_allows_example_environment_and_seed():
    inspect_path(".env.example")
    inspect_path("examples/seed-data/painter.sqlite3")


def test_evidence_scan_reports_path_without_secret(tmp_path):
    path = tmp_path / "events.jsonl"
    # Synthetic marker built at runtime, never an actual provider credential.
    secret = "cm_api_" + "Z" * 24
    path.write_text(secret)
    with pytest.raises(ValueError, match="events.jsonl") as error:
        scan_evidence(tmp_path)
    assert secret not in str(error.value)
