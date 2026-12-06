"""Build explicit, integrity-checked evidence archives, never recursive directory ZIPs."""

import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from app.infrastructure.persistence.sqlite import CONVERSATION_KINDS, TERMINAL, encode


class ExportNotReady(RuntimeError):
    """The selected run is active or changed while an archive was being read."""


def build_export(store, run_id):
    run = store.get_run(run_id)
    if run["status"] not in TERMINAL:
        raise ExportNotReady("Only terminal runs can be exported.")
    if run["summary"].get("artifact_integrity", {}).get("status") == "failed":
        raise RuntimeError("Run has failed artifact integrity.")
    rounds = store.list_rounds(run_id)
    events = store.raw_events(run_id)
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for row in rounds:
            if row["status"] == "error":
                raise RuntimeError("Round has failed artifact integrity.")
            number = row["round_number"]
            for name, digest, expected in (
                (row["image_path"], row["image_sha256"], f"round_{number:03d}.png"),
                (row["review_path"], row["review_sha256"], f"review_{number:03d}.json"),
            ):
                if name is not None:
                    if name != expected:
                        raise RuntimeError("Unexpected artifact name.")
                    archive.writestr(name, store.checked_file(run_id, name, digest))
        archive.writestr(
            "summary.json", json.dumps(run["summary"], indent=2, allow_nan=False) + "\n"
        )
        archive.writestr("events.jsonl", "".join(encode(event) + "\n" for event in events))
        archive.writestr(
            "conversation.log",
            "".join(
                encode(event) + "\n" for event in events if event["kind"] in CONVERSATION_KINDS
            ),
        )
    # Terminal metadata can change only through reconciliation. Reject a mixed
    # snapshot rather than returning an archive inconsistent with its summary.
    if store.get_run(run_id) != run:
        raise ExportNotReady("Run changed during export; retry.")
    return buffer.getvalue()
