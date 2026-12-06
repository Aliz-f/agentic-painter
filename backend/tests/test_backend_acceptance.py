"""Negative cases for the read-only local evidence validator."""

import json
from io import BytesIO
from zipfile import ZipFile

import pytest

from app.infrastructure.agents.evidence import EvidenceError
from app.validate_backend import extract_checked, main, read_sse


@pytest.mark.parametrize("extra", ["../escape", ".env", "summary.json"])
def test_acceptance_rejects_unexpected_or_duplicate_archive_entries(tmp_path, extra):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name in (
            "summary.json",
            "events.jsonl",
            "conversation.log",
            "round_001.png",
            "review_001.json",
        ):
            archive.writestr(name, b"fixture")
        if extra == "summary.json":
            with pytest.warns(UserWarning):
                archive.writestr(extra, b"duplicate")
        else:
            archive.writestr(extra, b"fixture")
    target = tmp_path / "output"
    target.mkdir()
    with pytest.raises(EvidenceError, match="allowlist"):
        extract_checked(buffer.getvalue(), target, 1)
    assert not list(target.iterdir())
    assert not (tmp_path / "escape").exists()


@pytest.mark.parametrize("suffix", ["", "\n\n"])
def test_acceptance_rejects_bad_sse_envelope(suffix):
    payload = json.dumps({"id": 2, "type": "run.completed"})
    frame = f"id: 1\nevent: run.completed\ndata: {payload}{suffix}"
    with pytest.raises(EvidenceError):
        read_sse(frame.encode())


def test_acceptance_cli_rejects_invalid_id_without_http(capsys):
    assert main(["--run-id", "../secret"]) == 1
    assert "../secret" not in capsys.readouterr().err
