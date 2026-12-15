#!/usr/bin/env python3
"""Build per-year ais_programs_{YY}.json aggregates from
ais_data/ais{YY}_programs.{csv|xlsx} releases.

Also emits a compact per-program detail file ais_programs_detail_{YY}.json
(flag bits + classification index + beneficiary bitmask) so the ais-programs
page can filter client-side.
"""
import argparse, json, re, sys
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).parent))
from lib.ais_io import iter_rows, build_header_map, yn, _norm

BENEFICIARY_COLS = [
    'Children - aged 6 to under 15',
    'Environment',
    'Families',
    'General community in Australia',
    'Migrants, refugees or asylum seekers',
    'Overseas communities or charities',
    'Aboriginal and Torres Strait Islander people',
    'Adults - aged 65 and over',
    'Early childhood - aged under 6',
    'Females',
    'Gay, lesbian, bisexual, transgender or intersex persons',
    'Males',
    'People at risk of homelessness/ people experiencing homelessness',
    'People with disabilities',
    'Victims of crime (including family violence)',
    'Animals',
    'Financially disadvantaged people',
    'People in rural/regional/remote communities',
    'People with chronic illness (including terminal illness)',
    'Pre/post release offenders and/or their families',
    'Veterans and/or their families',
    'Youth - 15 to under 25',
    'Adults - aged 25 to under 65',
    'Other charities',
    'People from a culturally and linguistically diverse background',
    'Unemployed persons',
    'Victims of disaster',
    'Other',
]

def parse_latlng(s):
    if not s: return None
    try:
        parts = [p.strip() for p in str(s).split('|')]
        if len(parts) != 2: return None
        lat, lon = float(parts[0]), float(parts[1])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180): return None
        return (lat, lon)
    except (ValueError, IndexError):
        return None

def build_year(year, path, out_path_agg, out_path_detail):
    src = iter_rows(path)
    header = next(src)
    get = build_header_map(header)

    # Resolve column mapping once (case-insensitive) for beneficiaries
    ben_lookup = {bc: _norm(bc) for bc in BENEFICIARY_COLS}

    out = {
        'total_programs': 0,
        'distinct_charities': set(),
        'operating_online': 0,
        'operating_overseas': 0,
        'beneficiary_counts': Counter(),
        'classification_counts': Counter(),
        'programs_per_charity': Counter(),
        'location_count_hist': Counter(),
        'country_counts': Counter(),
        'charity_names': {},
    }
    grid = Counter()
    # detail rows kept lean
    detail_rows = []
    classifications = []
    cls_index = {}
    def cls_idx(name):
        if name not in cls_index:
            cls_index[name] = len(classifications)
            classifications.append(name)
        return cls_index[name]

    for row in src:
        out['total_programs'] += 1
        abn = (get(row, 'ABN') or '').strip()
        name = (get(row, 'Charity Name', 'Charity_Name') or '').strip()
        if abn:
            out['distinct_charities'].add(abn)
            out['programs_per_charity'][abn] += 1
            if name and abn not in out['charity_names']:
                out['charity_names'][abn] = name

        online = yn(get(row, 'Operating online'))
        overseas = yn(get(row, 'Operating overseas'))
        if online: out['operating_online'] += 1
        if overseas: out['operating_overseas'] += 1

        # beneficiary bitmask
        ben_mask = 0
        for i, bc in enumerate(BENEFICIARY_COLS):
            if yn(get(row, bc)):
                out['beneficiary_counts'][bc] += 1
                ben_mask |= (1 << i)

        cls_name = (get(row, 'Classification') or '').strip()
        if cls_name:
            out['classification_counts'][cls_name] += 1
        cls_i = cls_idx(cls_name or '(unspecified)')

        countries = (get(row, 'overseas countries') or '').strip()
        if countries:
            for c in countries.replace(';', ',').split(','):
                c = c.strip()
                if c and len(c) < 60:
                    out['country_counts'][c] += 1

        loc_count = 0
        for i in range(1, 11):
            ll = parse_latlng(get(row, f'Operating Location {i} lat/long'))
            if ll:
                loc_count += 1
                lat, lon = ll
                bx = round(lon * 2) / 2
                by = round(lat * 2) / 2
                grid[(by, bx)] += 1
        out['location_count_hist'][loc_count] += 1

        fl = (1 if online else 0) | (2 if overseas else 0)
        prog_name = (get(row, 'Program name') or '').strip()
        detail_rows.append([fl, loc_count, cls_i, ben_mask, prog_name, name, abn])

    ppc_hist = Counter()
    for abn, n in out['programs_per_charity'].items():
        k = str(n) if n < 10 else '10+'
        ppc_hist[k] += 1

    top_by_programs = sorted(
        ((n, abn, out['charity_names'].get(abn, '')) for abn, n in out['programs_per_charity'].items()),
        key=lambda x: -x[0])[:20]

    grid_out = sorted(
        [[lat, lon, n] for (lat, lon), n in grid.items()],
        key=lambda r: -r[2])[:3000]

    agg = {
        'year': year,
        'total_programs': out['total_programs'],
        'distinct_charities': len(out['distinct_charities']),
        'operating_online': out['operating_online'],
        'operating_overseas': out['operating_overseas'],
        'beneficiary_counts': dict(out['beneficiary_counts'].most_common()),
        'classification_counts': dict(out['classification_counts'].most_common(40)),
        'classification_total_distinct': len(out['classification_counts']),
        'programs_per_charity_hist': {k: ppc_hist[k]
            for k in [str(i) for i in range(1,10)] + ['10+'] if ppc_hist[k]},
        'location_count_hist': {str(k): out['location_count_hist'][k]
            for k in sorted(out['location_count_hist'])},
        'country_counts': dict(out['country_counts'].most_common(40)),
        'country_total_distinct': len(out['country_counts']),
        'top_by_programs': [
            {'count': n, 'abn': a, 'name': nm}
            for n, a, nm in top_by_programs],
        'grid_cells': grid_out,
    }
    with Path(out_path_agg).open('w', encoding='utf-8') as f:
        json.dump(agg, f, separators=(',', ':'))
    print(f'  wrote {out_path_agg} — {out["total_programs"]:,} programs', file=sys.stderr)

    detail = {
        'year': year,
        'fields': ['fl','locN','clsI','benMask','progName','charityName','abn'],
        'classifications': classifications,
        'beneficiaries': BENEFICIARY_COLS,
        'rows': detail_rows,
    }
    with Path(out_path_detail).open('w', encoding='utf-8') as f:
        json.dump(detail, f, separators=(',', ':'))
    print(f'  wrote {out_path_detail} — {len(detail_rows):,} rows', file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--year', type=int)
    ap.add_argument('--input', type=Path)
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()

    if args.all:
        FORMAT_PRIORITY = {'.csv': 0, '.xlsx': 1, '.xls': 2}
        cands = {}
        for p in Path('ais_data').iterdir():
            m = re.match(r'ais(\d{2})_programs\.(csv|xlsx|xls)$', p.name, re.IGNORECASE)
            if not m: continue
            yy = int(m.group(1))
            year = 2000 + yy if yy < 90 else 1900 + yy
            ext = '.' + m.group(2).lower()
            prev = cands.get(year)
            if prev is None or FORMAT_PRIORITY[ext] < FORMAT_PRIORITY[prev[1]]:
                cands[year] = (p, ext)
        for year in sorted(cands):
            p, _ = cands[year]
            yy = year % 100
            agg_out = Path(f'ais_programs_{yy:02d}.json')
            det_out = Path(f'ais_programs_detail_{yy:02d}.json')
            print(f'[{year}] {p.name} -> {agg_out.name}, {det_out.name}', file=sys.stderr)
            try:
                build_year(year, p, agg_out, det_out)
            except Exception as e:
                print(f'  FAILED {year}: {e}', file=sys.stderr)
        return

    if not (args.year and args.input):
        ap.error('--year and --input required unless --all')
    yy = args.year % 100
    build_year(args.year, args.input,
               Path(f'ais_programs_{yy:02d}.json'),
               Path(f'ais_programs_detail_{yy:02d}.json'))

if __name__ == '__main__':
    main()
