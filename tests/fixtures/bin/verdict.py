#!/usr/bin/env python3
"""Read-only CLI fixture that returns a deterministic JSON verdict.

Invoked as: verdict.py --value <blue|green|unfavorable>

Exit code 0 always for valid slots. A negative domain verdict is a successful
run: the gateway distinguishes it from a process failure.
"""

from __future__ import annotations

import argparse
import json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--value", required=True)
    args = parser.parse_args()
    verdict = "unfavorable" if args.value == "unfavorable" else "favorable"
    print(json.dumps({"verdict": verdict, "value": args.value}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
