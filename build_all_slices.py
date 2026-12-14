#!/usr/bin/env python3
"""Discover + build every slice in the repo.

Any direct subdir containing slice.json is treated as a slice. CI calls this
after the root build, so adding a slice = drop a dir with slice.json + a
members.json (org) or criteria (theme) — no workflow edit required.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.slice_build import build_slice, discover_slices, load_manifest, validate_slice

ROOT = Path(__file__).resolve().parent
MASTER_CSV = ROOT / "charities.csv"


def main() -> int:
    slices = discover_slices(ROOT)
    if not slices:
        print("no slices found (looked for */slice.json)")
        return 0
    print(f"discovered {len(slices)} slice(s): " + ", ".join(p.name for p in slices))
    failed = []
    for slice_dir in slices:
        try:
            mf = load_manifest(slice_dir)
            print(f"\n=== {mf.id} ({mf.kind}) — {mf.label} ===")
            build_slice(slice_dir, MASTER_CSV)
            problems = validate_slice(slice_dir)
            if problems:
                failed.append((mf.id, problems))
                print(f"[{mf.id}] VALIDATION FAILURES:")
                for p in problems: print(f"  - {p}")
            else:
                print(f"[{mf.id}] OK")
        except Exception as e:
            failed.append((slice_dir.name, [str(e)]))
            print(f"[{slice_dir.name}] BUILD FAILED: {e}", file=sys.stderr)
    if failed:
        print(f"\n{len(failed)} slice(s) failed", file=sys.stderr)
        return 1
    print(f"\nall {len(slices)} slice(s) built + validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
