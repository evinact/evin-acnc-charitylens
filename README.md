# evin-acnc-charitylens

Interactive static-HTML lens over the
[ACNC Register of Australian Charities](https://data.gov.au/data/dataset/acnc-register)
(~66,000 charities). Deployed to GitHub Pages:
**https://evinact.github.io/evin-acnc-charitylens/**

Three top-level pages across the full register plus four **scoped slices** that
apply the same views to a subset of charities (two organisation-member lists,
two thematic criteria filters).

## Pages

### Full register
- **[Analysis](https://evinact.github.io/evin-acnc-charitylens/)** (`index.html`) —
  prebaked views only. Overview + KPIs, operating locations (state bars +
  state-cooc matrix + overseas world-bubble map + country-cooc matrix), types /
  purpose / beneficiaries (PBI + HPC endorsement breakdowns, purpose bar +
  purpose cooc, beneficiary bar + 29×29 beneficiary cooc bucketed heatmap),
  founding / registration timelines (stacked-by-state areas). Clicking any
  chart / matrix cell / map bubble jumps to Discovery with the filter
  preloaded via URL hash.
- **[Discovery](https://evinact.github.io/evin-acnc-charitylens/discover.html)**
  (`discover.html`) — filter engine + drill-down + matching-charities table.
  Up to **5 filters** (state, size, purpose, beneficiary, operates-in state,
  town, postcode, PBI endorsement, HPC endorsement, operations scope) plus
  two independent year-range filters (registered, established). Aggregates
  recompute client-side over the full row corpus. Row click opens a detail
  modal with deep-link to the ACNC register.
- **[Extras](https://evinact.github.io/evin-acnc-charitylens/extras.html)**
  (`extras.html`) — exploratory / in-progress slices. Charity age (histogram
  + median by state), endorsement combinations (none / PBI-only / HPC-only /
  both), 100%-stacked cross-cuts (size × state, purpose × state, beneficiary
  × state), size × purpose heatmap, per-state top-20 postcode tables + a
  combined postcode-bubble map, responsible-persons distribution, register
  history time series.

### Scoped slices (`/<slice>/`)

Each slice re-uses the three-page structure plus a landing index page.

| Slice                    | Scope                                                           | Pipeline                       |
| ------------------------ | --------------------------------------------------------------- | ------------------------------ |
| `peakcare/`              | PeakCare member organisations (82 members → 66 matched, 93 entities) | `match.py` (fuzzy + domain)     |
| `qatsicpp/`              | QATSICPP member organisations (41 members → 40 matched, 49 entities) | `match.py` (fuzzy + domain)     |
| `animal-protection/`     | QLD, beneficiary `animals`, purpose `Preventing or relieving suffering of animals`, Australia-only (170) | `filter.py` (direct criteria)   |
| `homelessness/`          | QLD, beneficiary `People at risk of homelessness`, purpose `Advancing social or public welfare`, Australia-only (837) | `filter.py` (direct criteria)   |

Org-member slices show a co-branded header (org logo left + Evinact logo right)
and list matched members with their ACNC match status on the landing page.
Thematic slices show only the Evinact brand and list all charities meeting the
criteria. All four slices share the full Analysis / Discovery / Extras page
templates from the root, scoped to their subset.

## Build

```sh
# fetch raw CSV (~15 MB)
curl -sL -o charities.csv \
  "https://data.gov.au/data/dataset/b050b242-4487-4306-abf5-07ca073e5594/resource/8fb32972-24e9-4c95-885e-7140be51be8a/download/datadotgov_main.csv"

# full-register artifacts
python3 build.py
# → data.json         (~230 KB — aggregates, facets, cooc matrices, time series,
#                      plus postcode-by-size, overseas-country counts,
#                      country-cooc, age distribution, endorsement combos)
# → rows.json         (~6.8 MB — row-level, dict-encoded, bitmask-packed)
# → rows.json.gzdata  (~2.8 MB — gzipped bytes; client decompresses via
#                      DecompressionStream. Non-.gz extension so hosts don't
#                      auto-apply Content-Encoding and double-decode.)
# → history.json      (append-only snapshot; grows one entry per distinct
#                      source hash whenever the daily CI run finds an update)

# shared geographic lookups (one-off, rarely change)
python3 build_postcodes.py   # fetches matthewproctor/australianpostcodes
python3 build_countries.py   # fetches eesur/country-codes-lat-long

# scoped slices — organisation-member
(cd peakcare  && python3 match.py  && python3 ../build.py)
(cd qatsicpp  && python3 match.py  && python3 ../build.py)

# scoped slices — thematic
(cd animal-protection && python3 filter.py && python3 ../build.py)
(cd homelessness      && python3 filter.py && python3 ../build.py)
```

## Serve

Any static file server. For local dev:

```sh
python3 -m http.server 8000
# open http://localhost:8000/
```

Browser needs `fetch` + `DecompressionStream`
(Chrome/Edge 80+, Safari 16.4+, Firefox 113+). Falls back to raw `rows.json`
if the gzip stream API is unavailable.

## Automation

`.github/workflows/refresh.yml` runs daily (18:30 UTC) and on manual dispatch:

1. Fetch the ACNC CSV.
2. `sha256sum` the fetched file; compare against `.data_hash`.
3. If unchanged, no-op.
4. If changed: rebuild the full register (`build.py`), then loop over each
   scoped slice — organisation-member slices run `match.py` then `build.py`;
   thematic slices run `filter.py` then `build.py`.
5. Commit the artifacts (full + all four slices) and push. GitHub Pages
   serves from `main` so the site reflects the new snapshot within minutes.

## File layout

```
index.html              Full-register Analysis page
discover.html           Full-register Discovery page
extras.html             Full-register Extras page
build.py                ETL: CSV -> data.json + rows.json(.gzdata) + history.json
build_postcodes.py      Builds postcode_centroids.json (one-off)
build_countries.py      Builds country_centroids.json (one-off)
evinact-logo-light.svg  Brand asset (reverse variant, used on all dark pages)
postcode_centroids.json AU postcode -> [lat, lon] lookup (3,171 entries, ~83 KB)
country_centroids.json  ISO3 -> {name, lat, lon} lookup (243 entries, ~12 KB)
concept.txt             Original brief
history.json            Snapshot time series

peakcare/               PeakCare members slice (member logo + co-brand)
  index.html            Members Index landing
  analysis.html / discover.html / extras.html   Same templates, scoped
  members.json          Curated external list (name + url)
  match.py              Domain + fuzzy-name matcher against the master CSV
  members_matched.json  Match output
  charities.csv         Subset CSV (fed to build.py)
  data.json / rows.json / rows.json.gzdata / history.json
  peakcare-logo.svg     Member-org brand asset

qatsicpp/               Same pattern as peakcare/
animal-protection/      Theme slice: filter.py + theme_summary.json (no org logo)
homelessness/           Same as animal-protection/

.github/workflows/refresh.yml   Daily cron
.gitignore              Ignores raw charities.csv (ships derived subsets)
```

## Design notes

- **Brand**: palette, Aptos typography, "evidence into action." tagline and
  wordmark from the Evinact brand guidelines (Feb 2025).
- **State colours**: aligned to conventional Australian jersey/sports colours
  (NSW sky blue, VIC navy, QLD pink/maroon, WA lime/gold, SA brick red,
  TAS bottle green, ACT sky-dark, NT mid-grey).
- **2012**: bulk-registration spike (37,202 of 66,645) when ACNC commenced
  Dec 2012. Registration-year charts clip to ≥2012; `Date_Organisation_Established`
  extends back to 1900 for pre-ACNC historical context.
- **Row-level payload**: dict-encoded (towns, postcodes) and bitmask-packed
  (12 purposes, 29 beneficiary groups, 8 operating states, 4 flags) so the
  client-side filter fits in ~2.8 MB gzipped.
- **Basemap**: OpenFreeMap vector tiles via MapLibre GL (no key, no watermark).
- **Click-through**: Analysis → Discovery filter handoff encodes filters in
  the URL hash (e.g. `discover.html#f=state:NSW,purpose:Religion,regYear:2015-2020`),
  making filtered views bookmarkable and shareable.

## Attribution

- Data: ACNC Register (CC BY 3.0 AU), via data.gov.au.
- Postcode centroids: [matthewproctor/australianpostcodes](https://github.com/matthewproctor/australianpostcodes).
- Country centroids: [eesur/country-codes-lat-long](https://github.com/eesur/country-codes-lat-long) (MIT).
- State polygons: [rowanhogan/australian-states](https://github.com/rowanhogan/australian-states).
- Software: Chart.js + chartjs-chart-matrix, Leaflet + MapLibre GL via maplibre-gl-leaflet, OpenFreeMap vector tiles atop OpenStreetMap.
- Brand: Evinact brand guidelines (Feb 2025).
