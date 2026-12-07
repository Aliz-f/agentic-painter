"""Read-only verification of the original local painting evidence bundle."""

import json
import re
import tomllib
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from platform import python_version

from app.domain.painting import MAX_ROUNDS
from app.infrastructure.agents.critic import ReviewValidationError, validate_review
from app.infrastructure.agents.vision import png_part, snapshot_sha256
from app.infrastructure.agents.workflow_journal import CONVERSATION_KINDS

EVIDENCE_VERSION = 1
COURSE_MODEL = "openai/jwwqblcgkizlhxjjbkcp"
COURSE_API_BASE = "https://api.lehmus-ai.oulu.fi/v1"
COURSE_PINS = {"google-adk": "2.14.1", "litellm": "1.109.1"}
BACKEND_ROOT = Path(__file__).resolve().parents[3]


class EvidenceError(ValueError):
    """The evidence is incomplete or internally inconsistent."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def provenance(painter_instruction: str, critic_instruction: str, *, api_base=None) -> dict:
    """Fingerprint source and effective prompts without capturing secrets or host paths."""
    root = BACKEND_ROOT
    sources = sorted([*(root / "app").rglob("*.py"), *(root / "prompts").glob("*.txt")])
    digest = sha256()
    for path in sources:
        name = path.relative_to(root).as_posix().encode()
        digest.update(name + b"\0" + sha256(path.read_bytes()).digest())
    return {
        "source_sha256": digest.hexdigest(),
        "lock_sha256": sha256((root / "uv.lock").read_bytes()).hexdigest()
        if (root / "uv.lock").is_file()
        else None,
        # Never persist arbitrary endpoint URLs: they may embed credentials.
        "api_base": COURSE_API_BASE if api_base == COURSE_API_BASE else None,
        "painter_instruction_sha256": sha256(painter_instruction.encode()).hexdigest(),
        "critic_instruction_sha256": sha256(critic_instruction.encode()).hexdigest(),
        "python": python_version(),
        "packages": {name: version(name) for name in ("google-adk", "litellm", "pillow")},
    }


def assignment_configuration_matches(manifest, current):
    """Check recorded assignment configuration, not external provider authenticity."""
    recorded = manifest.get("provenance") or {}
    packages = recorded.get("packages") or {}
    python = re.fullmatch(r"([0-9]+)\.([0-9]+)\.[0-9]+", str(recorded.get("python", "")))
    lock = BACKEND_ROOT / "uv.lock"
    if not lock.is_file() or not current["lock_sha256"]:
        return False
    locked = tomllib.loads(lock.read_text(encoding="utf-8"))["package"]
    pillow_versions = {item["version"] for item in locked if item["name"] == "pillow"}
    return (
        manifest.get("model_id") == COURSE_MODEL
        and recorded.get("api_base") == COURSE_API_BASE
        and recorded.get("lock_sha256") == current["lock_sha256"]
        and python is not None
        and (int(python[1]), int(python[2])) >= (3, 11)
        and all(packages.get(name) == pin for name, pin in COURSE_PINS.items())
        and len(pillow_versions) == 1
        and packages.get("pillow") in pillow_versions
    )


def _read_events(path):
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    require(all(isinstance(event, dict) for event in events), "Invalid event object.")
    return events


def verify_run(
    path: Path,
    *,
    manifest=None,
    pending_completion=False,
    require_current_source=False,
    require_assignment=False,
) -> dict:
    """Verify completed evidence, optionally before committing the terminal event.

    Checks internal consistency and exact bytes, not artistic quality or provider authenticity.
    Accepts the final manifest in memory only for the engine's pre-completion check.
    """
    try:
        return _verify_run(
            Path(path), manifest, pending_completion, require_current_source, require_assignment
        )
    except EvidenceError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise EvidenceError("Missing or invalid evidence file/field.") from exc


def verify_transport(events, manifest, *, require_marker=False):
    """Check instrumented completed requests without changing historical evidence."""
    if "transport_evidence_version" not in manifest:
        require(not require_marker, "Current source requires transport evidence.")
        return
    marker = manifest["transport_evidence_version"]
    require(type(marker) is int and marker == 1, "Unknown transport evidence version.")
    active = None
    attempt = None
    expected = 1
    count = retries = errors = 0
    limits = manifest["limits"]

    def bounded(value, maximum):
        return type(value) in (int, float) and 0 <= value <= maximum

    for event in events:
        kind = event["kind"]
        if kind == "model_request":
            require(active is None, "Previous model request has no successful result.")
            require(
                type(event["max_attempts"]) is int
                and event["max_attempts"] == limits["max_model_retries"] + 1
                and event["request_timeout_seconds"] == limits["model_request_seconds"]
                and bounded(event["effective_timeout_seconds"], limits["model_request_seconds"]),
                "Invalid logical request budget.",
            )
            active = event
            attempt = None
            expected = 1
        elif kind in ("model_attempt", "model_result"):
            require(active is not None, "Transport event has no active logical request.")
            require(
                all(event[key] == active[key] for key in ("number", "author", "round_number")),
                "Transport event does not match the logical request.",
            )
            if kind == "model_attempt":
                require(
                    attempt is None
                    and type(event["attempt"]) is int
                    and event["attempt"] == expected
                    and expected <= limits["max_model_retries"] + 1
                    and type(event["max_attempts"]) is int
                    and event["max_attempts"] == active["max_attempts"],
                    "Invalid transport attempt sequence.",
                )
                require(
                    bounded(event["remaining_seconds"], active["effective_timeout_seconds"])
                    and bounded(
                        event["attempt_timeout_seconds"],
                        min(event["remaining_seconds"], limits["model_attempt_seconds"]),
                    ),
                    "Invalid transport attempt deadline.",
                )
                attempt = event
                count += 1
                retries += expected > 1
            else:
                require(
                    attempt is not None
                    and type(event["attempt"]) is int
                    and event["attempt"] == attempt["attempt"],
                    "Transport result has no matching attempt.",
                )
                require(
                    type(event["elapsed_seconds"]) in (int, float)
                    and 0 <= event["elapsed_seconds"] < float("inf"),
                    "Invalid transport duration.",
                )
                if event["outcome"] == "error":
                    errors += 1
                    require(
                        event["retrying"] is True
                        and event["retry_decision"] == "retry_scheduled"
                        and expected < active["max_attempts"]
                        and bounded(event["retry_delay_seconds"], attempt["remaining_seconds"])
                        and event["retry_delay_seconds"]
                        >= limits["model_retry_backoff_seconds"] * 2 ** (expected - 1),
                        "Completed run contains an unrecovered transport error.",
                    )
                    expected += 1
                    attempt = None
                else:
                    require(
                        event["outcome"] == "response_received" and event["retrying"] is False,
                        "Invalid successful transport result.",
                    )
                    active = attempt = None
        elif kind in ("tool_call", "tool_result", "snapshot", "review", "turn_end"):
            require(active is None, "Native execution occurred before transport success.")
    require(active is None, "Incomplete transport request.")
    require(
        count == manifest["provider_attempts"] <= limits["max_llm_calls"]
        and retries == manifest["provider_retries"]
        and errors == manifest["provider_errors"],
        "Transport counters disagree with evidence.",
    )


def _verify_run(path, manifest, pending_completion, require_current_source, require_assignment):
    if manifest is None:
        manifest = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    require(manifest["status"] == "completed", "Run is not completed.")
    recorded_source = manifest.get("provenance", {}).get("source_sha256")
    current = provenance("", "")
    source_matches_current = recorded_source == current["source_sha256"]
    assignment_matches = assignment_configuration_matches(manifest, current)
    require(
        not require_assignment or assignment_matches,
        "Recorded assignment configuration is missing or mismatched (model, endpoint, lock, "
        "Python or package versions).",
    )
    require(
        not require_current_source or source_matches_current,
        "Run source fingerprint does not match the current checkout.",
    )
    rounds = manifest["rounds"]
    count = manifest["rounds_completed"]
    require(type(count) is int and 1 <= count <= MAX_ROUNDS, "Invalid completed round count.")
    require(isinstance(rounds, list) and len(rounds) == count, "Round count mismatch.")
    require(
        manifest["active_round"] == count and manifest["active_stage"] == "ready",
        "Final workflow stage is inconsistent.",
    )
    reason = manifest["stop_reason"]
    require(reason in ("critic_approved", "max_rounds"), "Invalid successful stop reason.")
    require(
        reason != "max_rounds" or count == MAX_ROUNDS,
        "Round cap completion requires exactly 30 rounds.",
    )
    events = _read_events(path / "events.jsonl")
    require(
        [event["sequence"] for event in events] == list(range(1, len(events) + 1)),
        "Event sequence is incomplete or out of order.",
    )
    terminal = [event for event in events if event["kind"] == "run_end"]
    if pending_completion:
        require(not terminal, "Unexpected terminal event before completion.")
    else:
        require(
            len(terminal) == 1
            and terminal[0] == events[-1]
            and terminal[0]["status"] == "completed"
            and terminal[0]["reason"] == reason
            and terminal[0]["round_number"] == count,
            "Terminal event disagrees with summary.",
        )
        require(not (path / "partial.png").exists(), "Completed run retains a partial image.")
    conversation = _read_events(path / "conversation.log")
    require(
        conversation == [event for event in events if event["kind"] in CONVERSATION_KINDS],
        "Conversation does not match the visible event trace.",
    )
    # Bind the reported task to the original visible request, not just the reviews.
    user_messages = [
        event for event in events if event["kind"] == "message" and event["author"] == "user"
    ]
    require(
        len(user_messages) == 1
        and user_messages[0] == events[0]
        and user_messages[0]["round_number"] == 0
        and user_messages[0]["subject"] == manifest["subject"]
        and user_messages[0]["style"] == manifest["style"],
        "Original user task disagrees with summary.",
    )
    starts = [event for event in events if event["kind"] == "turn_start"]
    require(
        [(event["round_number"], event["author"]) for event in starts]
        == [(n, author) for n in range(1, count + 1) for author in ("painter", "critic")],
        "Unexpected native turn order.",
    )
    requests = [event for event in events if event["kind"] == "model_request"]
    require(
        [event["number"] for event in requests] == list(range(1, len(requests) + 1))
        and len(requests) == manifest["model_requests_prepared"],
        "Prepared model request count/order mismatch.",
    )
    verify_transport(events, manifest, require_marker=source_matches_current)
    snapshots = [event for event in events if event["kind"] == "snapshot"]
    reviews = [event for event in events if event["kind"] == "review"]
    require(len(snapshots) == len(reviews) == count, "Snapshot/review count mismatch.")
    require(
        {file.name for file in path.glob("round_*.png")}
        == {f"round_{n:03d}.png" for n in range(1, count + 1)}
        and {file.name for file in path.glob("review_*.json")}
        == {f"review_{n:03d}.json" for n in range(1, count + 1)},
        "Numbered artifact set does not match completed rounds.",
    )
    previous_hash = None
    last_review_sequence = 0
    counted_requests = 0
    for n, item in enumerate(rounds, start=1):
        png_name = f"round_{n:03d}.png"
        review_name = f"review_{n:03d}.json"
        require(
            item["round_number"] == n
            and item["image"] == png_name
            and item["review"] == review_name,
            f"Round {n}: invalid numbered artifact references.",
        )
        png = (path / png_name).read_bytes()
        png_part(png)
        digest = snapshot_sha256(png)
        review = json.loads((path / review_name).read_text(encoding="utf-8"))
        try:
            require(isinstance(review, dict), f"Round {n}: review must be an object.")
            validate_review(
                {key: value for key, value in review.items() if key != "image_sha256"}, n
            )
        except ReviewValidationError as exc:
            raise EvidenceError(f"Round {n}: saved review violates the review schema.") from exc
        snapshot_event, review_event = snapshots[n - 1], reviews[n - 1]
        painter_start, critic_start = starts[(n - 1) * 2 : n * 2]
        require(
            snapshot_event["round_number"] == review_event["round_number"] == n
            and snapshot_event["author"] == "painter"
            and review_event["author"] == "critic"
            and last_review_sequence
            < painter_start["sequence"]
            < snapshot_event["sequence"]
            < critic_start["sequence"]
            < review_event["sequence"],
            f"Round {n}: snapshot/review order mismatch.",
        )
        require(
            digest
            == item["image_sha256"]
            == review["image_sha256"]
            == snapshot_event["image_sha256"]
            and review["round_number"] == n
            and review == review_event["review"]
            and review["score"] == item["score"]
            and review["decision"] == item["decision"],
            f"Round {n}: saved image or review disagrees with recorded evidence.",
        )
        expected_decision = "STOP" if n == count and reason == "critic_approved" else "CONTINUE"
        require(item["decision"] == expected_decision, f"Round {n}: inconsistent decision.")
        painter_requests = [
            event
            for event in requests
            if event["round_number"] == n and event["author"] == "painter"
        ]
        critic_requests = [
            event
            for event in requests
            if event["round_number"] == n and event["author"] == "critic"
        ]
        counted_requests += len(painter_requests) + len(critic_requests)
        expected_previous_hash = (
            previous_hash if manifest.get("critic_previous_image_comparison", True) else None
        )
        require(
            len(painter_requests) == item["painter"]["model_requests"] > 0
            and len(critic_requests) == item["critic_model_requests"] > 0,
            f"Round {n}: model request counts do not match.",
        )
        if previous_hash is not None:
            require(
                painter_requests[0]["image_sha256"] == previous_hash,
                f"Round {n}: Painter did not start from the previous reviewed image.",
            )
        require(
            all(
                painter_start["sequence"] < event["sequence"] < snapshot_event["sequence"]
                for event in painter_requests
            )
            and all(
                critic_start["sequence"] < event["sequence"] < review_event["sequence"]
                and event["image_sha256"] == digest
                and (
                    ("previous_image_sha256" not in event and not manifest.get("evidence_version"))
                    or event.get("previous_image_sha256") == expected_previous_hash
                )
                for event in critic_requests
            ),
            f"Round {n}: request ordering or image identity mismatch.",
        )
        require(
            [event["turn_request"] for event in painter_requests]
            == list(range(1, len(painter_requests) + 1))
            and [event["turn_request"] for event in critic_requests]
            == list(range(1, len(critic_requests) + 1)),
            f"Round {n}: turn request sequence mismatch.",
        )
        previous_hash = digest
        last_review_sequence = review_event["sequence"]
    require(counted_requests == len(requests), "Unexpected model request outside a reviewed turn.")
    return {
        "rounds": count,
        "model_requests": len(requests),
        "stop_reason": reason,
        "final_image_sha256": previous_hash,
        "source_matches_current": source_matches_current,
        "assignment_configuration_matches": assignment_matches,
    }
