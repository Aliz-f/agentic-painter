"""Read-only acceptance of an already completed local HTTP run; never starts inference."""

import argparse
import json
import re
import sys
from hashlib import sha256
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from app.infrastructure.agents.evidence import EvidenceError, require, verify_run
from app.infrastructure.persistence.files import valid_run_id
from app.infrastructure.persistence.sqlite import CONVERSATION_KINDS, event_type

MAX_BYTES = 64 * 1024 * 1024


def fetch(port, path, media, *, headers=None, status=200):
    # Fixed loopback, no proxy, redirects, credentials or arbitrary URL input.
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        require(response.status == status, "Unexpected HTTP status during validation.")
        if media:
            require(
                response.getheader("Content-Type", "").split(";")[0] == media,
                "Unexpected HTTP response media type.",
            )
        data = response.read(MAX_BYTES + 1)
        require(len(data) <= MAX_BYTES, "Response exceeds validation size limit.")
        return data
    finally:
        connection.close()


def read_sse(data):
    require(data.endswith(b"\n\n"), "Incomplete SSE stream.")
    events = []
    for block in data.decode("utf-8").split("\n\n"):
        if not block or block.startswith(":"):
            continue
        fields = {}
        for line in block.splitlines():
            key, value = line.split(": ", 1)
            require(key not in fields, "Duplicate SSE frame field.")
            fields[key] = value
        require(set(fields) == {"id", "event", "data"}, "Invalid SSE frame fields.")
        event = json.loads(fields["data"])
        require(
            int(fields["id"]) == event["id"] and fields["event"] == event["type"],
            "SSE frame disagrees with event envelope.",
        )
        events.append(event)
    return events


def extract_checked(data, target, count):
    names = {"summary.json", "events.jsonl", "conversation.log"}
    for n in range(1, count + 1):
        names.update((f"round_{n:03d}.png", f"review_{n:03d}.json"))
    with ZipFile(BytesIO(data)) as archive:
        require(
            len(archive.infolist()) == len(names) and set(archive.namelist()) == names,
            "ZIP evidence allowlist mismatch.",
        )
        require(
            sum(item.file_size for item in archive.infolist()) <= MAX_BYTES,
            "Expanded ZIP exceeds validation size limit.",
        )
        for name in sorted(names):
            # Exact generated basenames only, no archive-controlled destination.
            (target / name).write_bytes(archive.read(name))


def validate_backend(run_id, port=8000, *, require_assignment=True):
    valid_run_id(run_id)
    require(type(port) is int and 1 <= port <= 65535, "Invalid local port.")
    base = f"/api/v1/runs/{run_id}"

    def get_json(path):
        return json.loads(fetch(port, path, "application/json"))

    require(get_json("/api/health")["status"] == "ok", "Backend is not ready.")
    run = get_json(base)
    require(run["id"] == run_id and run["status"] == "completed", "Run must be completed.")
    rounds = get_json(base + "/rounds")
    count = run["summary"]["rounds_completed"]
    require(type(count) is int and 1 <= count <= 30, "Invalid completed round count.")
    require(len(rounds) == count, "API round count mismatch.")
    with TemporaryDirectory(prefix="painter-validation-") as directory:
        target = Path(directory) / run_id
        target.mkdir()
        extract_checked(fetch(port, base + "/export", "application/zip"), target, count)
        verified = verify_run(
            target, require_current_source=True, require_assignment=require_assignment
        )
        summary = json.loads((target / "summary.json").read_text())
        require(summary == run["summary"], "API and ZIP summaries differ.")
        raw = [json.loads(line) for line in (target / "events.jsonl").read_text().splitlines()]
        for n, row in enumerate(rounds, 1):
            path = base + f"/rounds/{n}"
            png = (target / f"round_{n:03d}.png").read_bytes()
            review = json.loads((target / f"review_{n:03d}.json").read_text())
            require(
                row["round_number"] == n
                and row["run_id"] == run_id
                and row["status"] == "reviewed"
                and row["image_url"] == path + "/image"
                and row["image_sha256"] == sha256(png).hexdigest()
                and row["review_sha256"]
                == sha256((target / f"review_{n:03d}.json").read_bytes()).hexdigest()
                and row["critic_feedback"] == review
                and get_json(path) == row
                and fetch(port, path + "/image", "image/png") == png,
                "API round, PNG or review differs from exported evidence.",
            )
        conversation = get_json(base + "/conversation")
        require(
            conversation == [entry for entry in raw if entry["kind"] in CONVERSATION_KINDS],
            "API conversation differs from exported evidence.",
        )
        events = read_sse(fetch(port, base + "/events", "text/event-stream"))
        require(len(events) == len(raw) and len(events) > 0, "SSE event count mismatch.")
        for n, (event, entry) in enumerate(zip(events, raw, strict=True), 1):
            payload = {
                k: v
                for k, v in entry.items()
                if k not in ("sequence", "timestamp", "round_number", "kind", "author")
            }
            if entry["kind"] == "snapshot":
                payload["image_url"] = base + f"/rounds/{entry['round_number']}/image"
            author = entry.get("author")
            agent = author if author in ("painter", "critic") else None
            require(
                event["id"] == entry["sequence"] == n
                and event["run_id"] == run_id
                and event["type"] == event_type(entry)
                and event["timestamp"] == entry["timestamp"]
                and event["round_number"] == (entry["round_number"] or None)
                and event["agent"] == agent
                and event["payload"] == payload,
                f"SSE envelope differs from exported evidence at sequence {n}.",
            )
        require(events[-1]["type"] == "run.completed", "SSE did not end in completion.")
        cursor = len(events) // 2
        resumed = read_sse(
            fetch(
                port, base + "/events", "text/event-stream", headers={"Last-Event-ID": str(cursor)}
            )
        )
        require(resumed == events[cursor:], "SSE replay differs after reconnect.")
        require(
            not fetch(port, base + f"/events?after={len(events)}", None, status=204),
            "Terminal SSE cursor was not drained.",
        )
        metrics = get_json(base + "/metrics")
        require(
            metrics["run_id"] == run_id
            and metrics["status"] == "completed"
            and metrics["rounds_reviewed"] == count
            and metrics["rounds_completed_events"] == count
            and metrics["model_requests_prepared"] == verified["model_requests"],
            "API metrics disagree with verified evidence.",
        )
        if run["summary"].get("transport_evidence_version"):
            for key in ("provider_attempts", "provider_retries", "provider_errors"):
                require(
                    metrics[key] == run["summary"][key],
                    "API transport counters disagree with verified evidence.",
                )
        require(get_json(base) == run, "Run changed during validation.")
    return {"verified": True, "run_id": run_id, "events": len(events), **verified}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, type=str)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    try:
        require(re.fullmatch(r"[0-9a-f]{32}", args.run_id), "Invalid run ID.")
        report = validate_backend(args.run_id, args.port)
    except EvidenceError:
        print("Backend acceptance failed: evidence or configuration mismatch.", file=sys.stderr)
        return 1
    except Exception:
        # Never echo HTTP response text, provider data, paths or arbitrary exceptions.
        print(
            "Backend acceptance failed: invalid input, transport or evidence data.", file=sys.stderr
        )
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
