"""Executable local painting CLI and composition root."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from app.application.painting import paint
from app.application.runs import ActiveRunError, RunService
from app.config import ConfigurationError, load_settings
from app.domain.painting import DEFAULT_SUBJECT, RunRequest
from app.infrastructure.agents.workflow import AdkPaintingEngine
from app.infrastructure.persistence.sqlite import SQLiteRunStore

DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "runs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", default=DEFAULT_SUBJECT)
    parser.add_argument("--style", default="")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-llm-calls", type=int, default=900)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--painter-calls", type=int, default=12)
    parser.add_argument("--refinement-calls", type=int, default=8)
    parser.add_argument("--critic-calls", type=int, default=5)
    parser.add_argument("--painter-seconds", type=int, default=300)
    parser.add_argument("--refinement-seconds", type=int, default=180)
    parser.add_argument("--critic-seconds", type=int, default=150)
    parser.add_argument("--model-request-seconds", type=int, default=150)
    parser.add_argument("--painter-tools", type=int, default=80)
    parser.add_argument("--painter-primitives", type=int, default=100)
    parser.add_argument("--refinement-primitives", type=int, default=50)
    parser.add_argument("--refinement-change", type=float, default=0.35)
    parser.add_argument("--no-batch", action="store_true")
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    try:
        request = RunRequest(
            subject=args.subject,
            style=args.style,
            max_llm_calls=args.max_llm_calls,
            timeout_seconds=args.timeout,
            enable_batch=not args.no_batch,
            max_painter_calls=args.painter_calls,
            max_refinement_calls=args.refinement_calls,
            max_critic_calls=args.critic_calls,
            painter_turn_seconds=args.painter_seconds,
            refinement_turn_seconds=args.refinement_seconds,
            critic_turn_seconds=args.critic_seconds,
            model_request_seconds=args.model_request_seconds,
            max_painter_tools=args.painter_tools,
            max_painter_primitives=args.painter_primitives,
            max_refinement_primitives=args.refinement_primitives,
            max_refinement_change=args.refinement_change,
        )
    except ValueError as exc:
        print(f"Invalid painting request: {exc}", file=sys.stderr)
        return 2
    try:
        try:
            settings = load_settings()
        except ConfigurationError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        engine = AdkPaintingEngine(settings, args.output_dir, progress=True)
        store = SQLiteRunStore(args.output_dir, settings.api_key, progress=True)
        result = asyncio.run(paint(RunService(engine, store), request))
    except ActiveRunError:
        print("Another run is active in this output store.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Painting interrupted; inspect the local run directory.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(
            f"Painting unsuccessful ({type(exc).__name__}); inspect local artifacts.",
            file=sys.stderr,
        )
        return 1
    print(f"Completed {result.rounds} round(s): {result.stop_reason}.")
    print(f"Artifacts: {result.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
