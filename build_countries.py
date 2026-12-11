#!/usr/bin/env python3
"""Build country centroid lookup: ISO3 -> {name, lat, lon}.
Source: eesur/country-codes-lat-long (MIT)."""
import json
import urllib.request

URL = "https://raw.githubusercontent.com/eesur/country-codes-lat-long/master/country-codes-lat-long-alpha3.json"
OUT = "country_centroids.json"


def main():
    data = json.loads(urllib.request.urlopen(URL, timeout=30).read())
    out = {}
    for row in data["ref_country_codes"]:
        iso3 = row.get("alpha3")
        if not iso3:
            continue
        out[iso3] = {
            "name": row.get("country", iso3),
            "lat": round(float(row["latitude"]), 3),
            "lon": round(float(row["longitude"]), 3),
        }
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"), sort_keys=True)
    print(f"wrote {OUT} with {len(out)} countries")


if __name__ == "__main__":
    main()
