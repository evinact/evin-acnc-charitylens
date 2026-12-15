# evin-acnc-charitylens

Interactive static-HTML lens over the
[ACNC Register of Australian Charities](https://data.gov.au/data/dataset/acnc-register)
(~66,000 charities). Deployed to GitHub Pages:
**https://evinact.github.io/evin-acnc-charitylens/**

Seven top-level pages across the full register plus six **scoped slices** that
apply the same views to a subset of charities (two organisation-member lists,
two thematic criteria filters, two regional postcode-radius filters).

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
  combined postcode-bubble map, register history time series.
- **[AIS](https://evinact.github.io/evin-acnc-charitylens/ais.html)**
  (`ais.html`) — Annual Information Statement analyses. Eleven-year Trends
  section (2014–2024) covers returns, revenue / expenses, assets /
  liabilities, surplus / deficit, revenue mix, 100%-stacked size
  composition, staffing totals, international activity and report
  modifications. Below Trends, the page shows full detail for the
  currently-selected year (default 2024): KPI tiles, revenue mix,
  revenue-size distribution, revenue × declared-size composition, government
  / donation / employee-expense share histograms, surplus donut, report-
  quality flags bar, staff mix, international activity, fundraising-
  registration bars, KMP count histogram, and top-20 tables for revenue /
  employee expenses / donations / government revenue. Year dropdown switches
  all detail sections; chip filters (Size / International / Report-modified
  / KMP) recompute them client-side from a compact per-charity detail
  payload.
- **[AIS Programs](https://evinact.github.io/evin-acnc-charitylens/ais-programs.html)**
  (`ais-programs.html`) — program-level analyses for 2021–2024. Year
  dropdown + chip filters (delivery mode: All / Online / Overseas /
  Domestic-only; location count: All / 0 / 1 / 2+ / 5+) and dropdowns
  (Classification, Beneficiary) recompute the whole page. KPI tiles,
  density map (0.5° grid of all declared operating lat/longs), top
  classifications, beneficiary bar, programs-per-charity histogram,
  location-count histogram, overseas-countries bar, top-20 charities by
  program count.
- **[AIS Reporting Groups](https://evinact.github.io/evin-acnc-charitylens/ais-groups.html)**
  (`ais-groups.html`) — ACNC-approved reporting groups for 2014 +
  2018–2024. Year dropdown + chip filters (Status: All / Active / Closed;
  Group size: 1 / 2–5 / 6–19 / 20+). KPI tiles, members-per-group
  distribution, start-year timeline, and an expandable top-25 groups
  table with their member lists.
- **[People](https://evinact.github.io/evin-acnc-charitylens/people.html)**
  (`people.html`) — board / responsible-persons interconnect view sourced
  from the undocumented public `acnc.gov.au/api/dynamics/*` JSON API
  (not in any ACNC open-data export). Register-wide responsible-person
  count distribution, per-sample KPIs, a D3 force-directed graph of
  persons (pink) linked to the charities (sky) they appear on with a
  min-degree slider and hover-highlight, and paginated / searchable
  tables of top-connected persons and sampled charities. First sample
  covers 125 charities (25 Large, 50 Medium, 25 Small + an original 25
  Medium seed). Deep-links on every charity and person to the ACNC
  register.

### Scoped slices (`/<slice>/`)

Each slice re-uses the three-page structure plus a landing index page.

| Slice                    | Kind      | Scope                                                           | Count |
| ------------------------ | --------- | --------------------------------------------------------------- | -----:|
| `peakcare/`              | org       | PeakCare member organisations (82 members matched by website domain + fuzzy name) | 93 entities |
| `qatsicpp/`              | org       | QATSICPP member organisations (41 members matched)              | 49 entities |
| `animal-protection/`     | theme     | QLD + beneficiary `animals` + purpose `Preventing or relieving suffering of animals` + Australia-only | 170 |
| `homelessness/`          | theme     | QLD + beneficiary `People at risk of homelessness` + purpose `Advancing social or public welfare` + Australia-only | 837 |
| `mt-isa-4825/`           | theme (regional) | Postcode within 200 km of 4825 (Mt Isa) via haversine over postcode centroids | 65 |
| `rockhampton-4700/`      | theme (regional) | Postcode within 200 km of 4700 (Rockhampton)                         | 369 |

Org-member slices show a co-branded header (org logo left + Evinact logo right)
and list matched members with their ACNC match status on the landing page.
Thematic + regional slices show only the Evinact brand and list all charities
meeting the criteria. All slices share the full Analysis / Discovery / Extras
page templates from the root, scoped to their subset.

### How a slice is defined

Every slice is driven by a single `slice.json` manifest in its directory.
Manifest kinds:

```jsonc
// kind: "org"
{
  "id": "peakcare",
  "kind": "org",
  "label": "PeakCare Members",
  "brand": { "logo": "peakcare-logo.svg", "home_url": "...", "list_url": "..." },
  "source": {
    "members_file": "members.json",
    "match": { "strategy": "domain_then_name", "threshold": 0.65 }
  }
}

// kind: "theme" (categorical criteria, regional, or both)
{
  "id": "homelessness",
  "kind": "theme",
  "label": "QLD Homelessness",
  "brand": {},
  "criteria": {
    "state": "QLD",
    "beneficiaries": ["People_at_risk_of_homelessness"],
    "purposes": ["Advancing_social_or_public_welfare"],
    "operations": "australia_only",
    // "postcodes": ["4825", "4824", ...],           // explicit list (optional)
    // "postcode_radius": { "center": "4825", "km": 200 }  // haversine (optional)
  }
}
```

All matching + filtering logic lives in `lib/slice_build.py`. Entry points:

- `python3 build_slice.py <id>` — build + validate one slice
- `python3 build_all_slices.py` — auto-discover every `*/slice.json` and build

Adding a new slice = `mkdir newslice`, write `slice.json`, drop a `members.json`
(if `org`) or set `criteria` (if `theme`), copy an existing slice's HTML pages
as a starting point. CI (`.github/workflows/refresh.yml`) picks it up with
no workflow edit.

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

# scoped slices (all kinds — discovered via slice.json manifests)
python3 build_all_slices.py            # all slices
# or one at a time:
python3 build_slice.py peakcare
python3 build_slice.py mt-isa-4825

# AIS (Annual Information Statement) data
# Raw releases live under ais_data/ (gitignored); see .gitignore for the
# naming convention: ais{YY}.(csv|xlsx), ais{YY}_programs.(csv|xlsx) and
# ais{YY}_group_members.(xlsx|xls). Pulled from data.gov.au ACNC packages.
python3 build_ais.py --all            # -> ais_full_{YY}.json  (per-year aggregates)
python3 build_ais_detail.py --all     # -> ais_detail_{YY}.json (per-charity compact
                                      #    records; drives client-side filter chips)
python3 build_ais_timeseries.py       # -> ais_timeseries.json  (headline per year)
python3 build_ais_programs.py --all   # -> ais_programs_{YY}.json + detail
python3 build_ais_groups.py --all     # -> ais_groups_{YY}.json

# Responsible-persons scrape (uses ACNC's public JSON API)
python3 scrape_acnc_people.py --sample people_sample_batch2.json --rate 2 --persons
# writes acnc_people/cache.jsonl (append-only, resumable)
python3 build_people.py               # -> people.json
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
4. If changed: rebuild the full register (`build.py`), then run
   `build_all_slices.py` which auto-discovers every `*/slice.json` and
   dispatches to the right pipeline (org match vs theme filter) via
   `lib/slice_build.py`.
5. Commit the artifacts (full + all four slices) and push. GitHub Pages
   serves from `main` so the site reflects the new snapshot within minutes.

## File layout

```
index.html              Full-register Analysis page
discover.html           Full-register Discovery page
extras.html             Full-register Extras page
ais.html                AIS 2014-2024 page (year dropdown + filter chips)
ais-programs.html       AIS Programs 2021-2024 page (year dropdown + chips)
ais-groups.html         AIS Reporting Groups 2014,2018-2024 page
people.html             Responsible-persons scrape + interconnect graph
build.py                ETL: CSV -> data.json + rows.json(.gzdata) + history.json
build_postcodes.py      Builds postcode_centroids.json (one-off)
build_countries.py      Builds country_centroids.json (one-off)
build_ais.py            Per-year AIS aggregates -> ais_full_{YY}.json
build_ais_detail.py     Compact per-charity AIS detail -> ais_detail_{YY}.json
build_ais_timeseries.py Multi-year headline series -> ais_timeseries.json
build_ais_programs.py   Per-year programs aggregate + detail
build_ais_groups.py     Per-year reporting-groups aggregate
scrape_acnc_people.py   Polite scraper for the ACNC JSON API (resumable cache)
build_people.py         Aggregates acnc_people/cache.jsonl -> people.json
evinact-logo-light.svg  Brand asset (reverse variant, used on all dark pages)
postcode_centroids.json AU postcode -> [lat, lon] lookup (3,171 entries, ~83 KB)
country_centroids.json  ISO3 -> {name, lat, lon} lookup (243 entries, ~12 KB)
concept.txt             Original brief
history.json            Snapshot time series

lib/slice_build.py      Shared slice-build library (match + filter + validate)
lib/ais_io.py           Shared CSV/XLSX/XLS iterators + header-map lookup for AIS
build_slice.py          CLI: build + validate a single slice by id
build_all_slices.py     Auto-discover + build every */slice.json

ais_data/               Raw AIS releases from data.gov.au (gitignored).
                        Naming: ais{YY}.(csv|xlsx), ais{YY}_programs.(csv|xlsx),
                        ais{YY}_group_members.(xlsx|xls).
acnc_people/            Scraped JSON API cache (cache.jsonl, resumable).
people_sample25.json    First people-scrape seed (top 25 Medium by 2024 revenue).
people_sample_batch2.json  Second seed (25 Large + 50 Medium + 25 Small).

peakcare/               PeakCare members slice (org, co-branded)
  slice.json            Manifest (kind=org, brand, source)
  members.json          Curated external list (name + url)
  members_matched.json  Match output
  index.html            Members Index landing
  analysis.html / discover.html / extras.html   Same templates, scoped
  charities.csv         Subset CSV (fed to build.py)
  data.json / rows.json / rows.json.gzdata / history.json
  peakcare-logo.svg     Member-org brand asset

qatsicpp/               Same shape as peakcare/
animal-protection/      Theme slice (kind=theme): slice.json + theme_summary.json
homelessness/           Same shape as animal-protection/
mt-isa-4825/            Regional theme slice: slice.json uses postcode_radius
rockhampton-4700/       Regional theme slice: postcode_radius 200 km of 4700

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
- AIS data: ACNC Annual Information Statement datasets 2014–2024 via data.gov.au (CC BY 3.0 AU).
- Responsible-persons data: scraped from the public `acnc.gov.au/api/dynamics/*` JSON endpoints (not available in open-data exports).
- Software: Chart.js + chartjs-chart-matrix, D3.js (force-directed graph on People), Leaflet + MapLibre GL via maplibre-gl-leaflet, OpenFreeMap vector tiles atop OpenStreetMap, openpyxl + xlrd for older-year XLSX/XLS ingestion.
- Brand: Evinact brand guidelines (Feb 2025).
