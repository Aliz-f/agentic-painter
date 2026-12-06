"""Verify a completed original run directory without model access."""

import argparse
import json
import sys
from pathlib import Path

from app.infrastructure.agents.evidence import EvidenceError, verify_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument(
        "--require-current-source",
        action="store_true",
        help="fail unless the recorded source fingerprint matches this checkout",
    )
    parser.add_argument(
        "--require-assignment",
        action="store_true",
        help="require recorded course model, endpoint, lock and runtime versions",
    )
    args = parser.parse_args(argv)
    try:
        result = verify_run(
            args.run_directory,
            require_current_source=args.require_current_source,
            require_assignment=args.require_assignment,
        )
    except EvidenceError as exc:
        print(f"Evidence verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"verified": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
