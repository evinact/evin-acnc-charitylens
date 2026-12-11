#!/usr/bin/env python3
"""Build postcode → [lat, lon] lookup from matthewproctor/australianpostcodes.

Collapses multiple rows per postcode (ANU, PO-boxes, locality-level entries)
into a single centroid by averaging valid long/lat values. Writes postcode
_centroids.json keyed by 4-digit postcode.
"""
import csv
import json
from collections import defaultdict

SRC = "postcodes_raw.csv"
OUT = "postcode_centroids.json"


def main():
    buckets = defaultdict(list)
    with open(SRC, encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            pc = (row.get("postcode") or "").strip()
            if not pc.isdigit() or len(pc) != 4:
                continue
            try:
                lon = float(row.get("Long_precise") or row.get("long") or "")
                lat = float(row.get("Lat_precise") or row.get("lat") or "")
            except ValueError:
                continue
            if lat == 0 and lon == 0:
                continue
            if not (-45 <= lat <= -5 and 110 <= lon <= 160):
                continue  # drop obvious off-Australia noise
            buckets[pc].append((lat, lon))

    out = {}
    for pc, pts in buckets.items():
        lat = sum(p[0] for p in pts) / len(pts)
        lon = sum(p[1] for p in pts) / len(pts)
        out[pc] = [round(lat, 4), round(lon, 4)]

    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"), sort_keys=True)
    print(f"wrote {OUT} with {len(out)} postcodes")


if __name__ == "__main__":
    main()
