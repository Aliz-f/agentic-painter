"""Durable workflow journal with SQLite canonical records and file projections."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.infrastructure.agents.trace import safe_trace
from app.infrastructure.persistence.files import atomic_write, sync_directory
from app.infrastructure.persistence.sqlite import CONVERSATION_KINDS


class WorkflowJournal:
    def __init__(
        self, root: Path, secret: str, *, progress: bool, run_id: str, created_at: str, store
    ):
        self.path = store.run_path(run_id)
        self.path.mkdir()
        sync_directory(root)
        self.secret = secret
        self.progress = progress
        self.created_at = created_at
        self.store = store
        self.terminal = False
        self.cancellation_reason = "cancelled"
        self.sequence = 0
        for name in ("events.jsonl", "conversation.log"):
            (self.path / name).touch(exist_ok=False)
        if progress:
            print(f"Output directory: {self.path}", flush=True)

    def json_file(self, name: str, data: dict, *, immutable: bool = False):
        data = safe_trace(data, self.secret)
        if name == "summary.json":
            self.store.checkpoint(self.path.name, data)
        atomic_write(
            self.path / name,
            (json.dumps(data, indent=2, allow_nan=False) + "\n").encode(),
            immutable=immutable,
        )

    def png_file(self, name: str, png: bytes, *, immutable: bool = False):
        atomic_write(self.path / name, png, immutable=immutable)

    def start(self):
        self.store.start(self.path.name)

    def abort_if_active(self, status, reason):
        if not self.terminal:
            self.store.abort(self.path.name, status, reason)
            self.terminal = True

    def flush(self):
        self.store.project(self.path.name)

    def finish(self, summary):
        self._emit(
            "run_end",
            summary["active_round"],
            terminal_summary=safe_trace(summary, self.secret),
            status=summary["status"],
            reason=summary["stop_reason"],
            **(
                {"diagnostic": summary["termination_diagnostic"]}
                if summary.get("termination_diagnostic") is not None
                else {}
            ),
        )

    def emit(self, kind: str, round_number: int, **payload):
        self._emit(kind, round_number, **payload)

    def _emit(self, kind: str, round_number: int, *, terminal_summary=None, **payload):
        if self.terminal:
            raise RuntimeError("Run journal is terminal.")
        entry = safe_trace(
            {
                "sequence": self.sequence + 1,
                "timestamp": datetime.now(UTC).isoformat(),
                "kind": kind,
                "round_number": round_number,
                **payload,
            },
            self.secret,
        )
        self.store.append(self.path.name, entry, terminal_summary)
        self.sequence += 1
        self.terminal = terminal_summary is not None
        if self.terminal:
            if terminal_summary["status"] == "completed":
                (self.path / "partial.png").unlink(missing_ok=True)
                sync_directory(self.path)
            self.store.project(self.path.name)
        else:
            self._append_projection(entry)
        if self.progress and kind in {
            "turn_start",
            "painter_handoff",
            "model_request",
            "model_attempt",
            "model_result",
            "tool_result",
            "review",
            "run_end",
        }:
            label = entry.get("author", "")
            detail = entry.get("name", "")
            if kind == "review":
                detail = entry["review"]["decision"]
            elif kind == "model_request":
                detail = f"#{entry['number']} (turn #{entry['turn_request']})"
            elif kind == "model_attempt":
                detail = (
                    f"request #{entry['number']} attempt {entry['attempt']}/{entry['max_attempts']}"
                    f" (up to {entry['attempt_timeout_seconds']}s)"
                )
            elif kind == "model_result":
                detail = (
                    f"request #{entry['number']} attempt {entry['attempt']}: "
                    f"{entry['outcome']} after {entry['elapsed_seconds']}s"
                )
                if entry["outcome"] == "error":
                    detail += f" — {entry['failure_kind']}: {entry['hint']}"
                    detail += f" ({entry['retry_decision']})"
                    if entry["retrying"]:
                        detail += f"; retry in {entry['retry_delay_seconds']}s"
            elif kind == "tool_result":
                result = entry.get("result", {})
                state = result.get("status", "error" if "error" in result else "unknown")
                detail += f" — {state}"
                if state != "ok":
                    detail += f": {str(result.get('message', result.get('error', '')))[:300]}"
            elif kind in {"run_end", "painter_handoff"}:
                detail = entry["reason"]
            print(f"[round {round_number:02d}] {label} {kind}: {detail}", flush=True)

    def _append_projection(self, entry):
        with (self.path / "events.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, allow_nan=False) + "\n")
        if entry["kind"] in CONVERSATION_KINDS:
            with (self.path / "conversation.log").open("a", encoding="utf-8") as file:
                file.write(json.dumps(entry, allow_nan=False) + "\n")
