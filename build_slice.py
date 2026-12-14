#!/usr/bin/env python3
"""Build a single slice: `python3 build_slice.py <slice_id>`

Reads <slice_id>/slice.json, dispatches to lib/slice_build.py, runs build.py
inside the slice dir. Exits non-zero on failure.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.slice_build import build_slice, validate_slice

ROOT = Path(__file__).resolve().parent
MASTER_CSV = ROOT / "charities.csv"


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: build_slice.py <slice_id>", file=sys.stderr)
        return 2
    slice_dir = ROOT / sys.argv[1]
    if not slice_dir.is_dir():
        print(f"no such slice dir: {slice_dir}", file=sys.stderr)
        return 2
    build_slice(slice_dir, MASTER_CSV)
    problems = validate_slice(slice_dir)
    if problems:
        print(f"[{sys.argv[1]}] validation issues:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    print(f"[{sys.argv[1]}] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
