# evin-acnc-charitylens

Interactive static-HTML lens over the ACNC Register of Australian Charities (~66k rows).

Source dataset: [data.gov.au — ACNC Register](https://data.gov.au/data/dataset/acnc-register).

## Features

- **Overview**: state distribution, operating states, size, purposes, beneficiaries, PBI/HPC, overseas ops, responsible persons
- **Time series**: ACNC registrations per year (2012+), organisations established per year (1900+), stacked-by-state areas
- **Co-occurrence heatmaps** (log-scaled): purpose × purpose, operating-state × operating-state
- **Geographic dispersal**: Leaflet choropleth of state totals
- **Drill-down**: up to 3 categorical filters (state, size, purpose, beneficiary, operates-in state, town, postcode, PBI, HPC, operations scope) + two year-range filters (registered, established). Aggregates recomputed client-side.
- **Matching charities table**: sortable, paginated, searchable (name / town, or numeric → ABN / postcode prefix), CSV export, row click → detail modal with deep-link to ACNC register.

## Build

```sh
# fetch raw CSV (~15 MB)
curl -sL -o charities.csv \
  "https://data.gov.au/data/dataset/b050b242-4487-4306-abf5-07ca073e5594/resource/8fb32972-24e9-4c95-885e-7140be51be8a/download/datadotgov_main.csv"

# precompute aggregates + row-level data
python3 build.py
# → data.json       (~230 KB — aggregates, facets, cooc matrices, time series)
# → rows.json       (~6.8 MB — row-level, dict-encoded, bitmask-packed)
# → rows.json.gzdata (~2.8 MB — gzipped bytes served preferentially; decompressed client-side via DecompressionStream. Non-.gz extension to avoid hosts auto-setting Content-Encoding and double-decoding.)
```

## Serve

Any static file server. For local dev:

```sh
python3 -m http.server 8000
# open http://localhost:8000/
```

Browser needs `fetch` + `DecompressionStream` (Chrome/Edge 80+, Safari 16.4+, Firefox 113+). Falls back to raw `rows.json` if gzip stream unavailable.

## Files

- `build.py` — ETL. Parses ACNC CSV, emits `data.json` (summarised) and `rows.json(.gz)` (row-level for client filter).
- `index.html` — single-page dashboard. Chart.js + chartjs-chart-matrix + Leaflet (all via CDN).
- `concept.txt` — original brief.

## Notes

- 2012 appears as a bulk-registration spike (37,202 of 66,645) — ACNC commenced Dec 2012. Pre-2012 registration dates (4 rows) are noise; the filter default starts at 2012.
- `Date_Organisation_Established` is self-reported and pre-dates ACNC, extending back to 1900 — useful for pre-ACNC historical analysis.
- Row-level JSON is dict-encoded (towns, postcodes) and bitmask-packed (12 purposes, 29 beneficiary groups, 8 operating states, 4 flags) to keep the payload compact enough for client-side filtering.
