"""Executable local painting CLI and composition root."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from app.application.painting import paint
from app.config import ConfigurationError, load_settings
from app.domain.painting import DEFAULT_SUBJECT, RunRequest
from app.infrastructure.agents.workflow import AdkPaintingEngine

DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "runs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", default=DEFAULT_SUBJECT)
    parser.add_argument("--style", default="")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-llm-calls", type=int, default=900)
    parser.add_argument("--timeout", type=int, default=3600)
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
        )
        engine = AdkPaintingEngine(load_settings(), args.output_dir, progress=True)
        result = asyncio.run(paint(engine, request))
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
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
