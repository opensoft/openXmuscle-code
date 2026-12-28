"""Run an offline worker simulation with one explicit execution engine."""

import argparse
import json
import subprocess
import sys

from .evaluate import decode
from .execution import execute


def main(argv=None, *, load_foundry=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--engine", required=True, choices=("independent", "foundry"))
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--stdin", action="store_true", help="read a single worker request")
    args = parser.parse_args(argv)
    try:
        reader = None
        if args.engine == "foundry":
            if load_foundry is None:
                parser.error("use the recursive xMuscle assembly and code/run.py for Foundry")
            reader = load_foundry()
        request = None
        if args.stdin:
            request = decode(sys.stdin.buffer.read())
            if not isinstance(request, dict):
                raise ValueError("invalid worker request")
        report = execute(args.engine, args.scenario, request=request, foundry=reader)
    except (LookupError, TypeError, ValueError, RecursionError):
        print("Invalid simulation input or scenario", file=sys.stderr)
        return 2
    except (ImportError, OSError, RuntimeError, subprocess.SubprocessError):
        print("Execution or dependency verification failed", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
