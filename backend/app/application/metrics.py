"""Derive measured run counters from persisted, visible execution data."""


def run_metrics(run, rounds, events):
    summary = run["summary"]
    calls = [e for e in events if e["kind"] == "tool_call"]
    results = [e for e in events if e["kind"] == "tool_result"]
    requests = [e for e in events if e["kind"] == "model_request"]
    attempts = [e for e in events if e["kind"] == "model_attempt"]
    responses = [e for e in events if e["kind"] == "model_result"]
    # Old evidence predates attempt instrumentation. Do not invent historical counts.
    measured = bool(summary.get("transport_evidence_version")) or bool(attempts) or not requests
    usage = [e for e in events if e["kind"] == "usage"]
    painter_turns = [e for e in events if e["kind"] == "turn_end" and e.get("author") == "painter"]
    return {
        "run_id": run["id"],
        "status": run["status"],
        "elapsed_seconds": summary.get("elapsed_seconds"),
        "rounds_reviewed": sum(e["kind"] == "review" for e in events),
        "rounds_completed_events": sum(e["kind"] == "round_completed" for e in events),
        "model_requests_prepared": len(requests),
        "provider_attempts": len(attempts) if measured else None,
        "provider_retries": sum(e["attempt"] > 1 for e in attempts) if measured else None,
        "provider_errors": sum(e["outcome"] == "error" for e in responses) if measured else None,
        "painter_model_requests": sum(e.get("author") == "painter" for e in requests),
        "critic_model_requests": sum(e.get("author") == "critic" for e in requests),
        "tool_calls": len(calls),
        "tool_results": len(results),
        "tool_errors": sum(
            e.get("result", {}).get("status") == "error" or "error" in e.get("result", {})
            for e in results
        ),
        "reported_successful_primitives": (
            sum(e["successful_primitives"] for e in painter_turns)
            if painter_turns and all("successful_primitives" in e for e in painter_turns)
            else None
        ),
        # ADK usage reports can be cumulative or repeated; do not infer billing totals.
        "input_tokens": None,
        "output_tokens": None,
        "total_tokens": None,
        "usage_reports": [
            {
                "event_id": e["sequence"],
                "round_number": e["round_number"],
                "agent": e.get("author"),
                "usage": e["usage"],
            }
            for e in usage
        ],
        "rounds": [
            {
                "round_number": row["round_number"],
                "status": row["status"],
                "duration_ms": row["duration_ms"],
                "critic_score": row["critic_score"],
                "painter_metrics": row["painter_metrics"],
            }
            for row in rounds
        ],
        "artifact_integrity": summary.get("artifact_integrity"),
    }
