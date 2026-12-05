"""Phase 07 local evidence journal; transactional persistence follows in Phase 08."""

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.infrastructure.agents.trace import safe_trace

CONVERSATION_KINDS = frozenset(
    {"message", "tool_call", "tool_result", "review", "painter_handoff", "run_end"}
)


class WorkflowJournal:
    def __init__(self, root: Path, secret: str, *, progress: bool = False):
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / uuid4().hex
        self.path.mkdir()
        self.secret = secret
        self.progress = progress
        self.sequence = 0
        for name in ("events.jsonl", "conversation.log"):
            (self.path / name).touch(exist_ok=False)
        if progress:
            print(f"Output directory: {self.path}", flush=True)

    def json_file(self, name: str, data: dict, *, immutable: bool = False):
        target = self.path / name
        if immutable and target.exists():
            raise RuntimeError("Attempt to overwrite round evidence.")
        temporary = self.path / f".{name}.tmp"
        temporary.write_text(
            json.dumps(safe_trace(data, self.secret), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)

    def png_file(self, name: str, png: bytes, *, immutable: bool = False):
        target = self.path / name
        if immutable and target.exists():
            raise RuntimeError("Attempt to overwrite round image.")
        temporary = self.path / f".{name}.tmp"
        temporary.write_bytes(png)
        temporary.replace(target)

    def emit(self, kind: str, round_number: int, **payload):
        self.sequence += 1
        entry = safe_trace(
            {
                "sequence": self.sequence,
                "timestamp": datetime.now(UTC).isoformat(),
                "kind": kind,
                "round_number": round_number,
                **payload,
            },
            self.secret,
        )
        with (self.path / "events.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, allow_nan=False) + "\n")
        if kind in CONVERSATION_KINDS:
            with (self.path / "conversation.log").open("a", encoding="utf-8") as file:
                file.write(json.dumps(entry, allow_nan=False) + "\n")
        if self.progress and kind in {
            "turn_start",
            "painter_handoff",
            "model_request",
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
            elif kind == "tool_result":
                result = entry.get("result", {})
                state = result.get("status", "error" if "error" in result else "unknown")
                detail += f" — {state}"
                if state != "ok":
                    detail += f": {str(result.get('message', result.get('error', '')))[:300]}"
            elif kind in {"run_end", "painter_handoff"}:
                detail = entry["reason"]
            print(f"[round {round_number:02d}] {label} {kind}: {detail}", flush=True)
