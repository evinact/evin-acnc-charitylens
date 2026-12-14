#!/usr/bin/env python3
"""Build ais_programs.json aggregates from datadotgov_ais24_programs.csv."""
import csv, json, sys
from pathlib import Path
from collections import Counter, defaultdict

SRC = Path('ais_data/ais24_programs.csv')
OUT = Path('ais_programs.json')

BENEFICIARY_COLS = [
    'Children - aged 6 to under 15', 'Environment', 'Families',
    'General community in Australia', 'Migrants, refugees or asylum seekers',
    'Overseas communities or charities',
    'Aboriginal and Torres Strait Islander people',
    'Adults - aged 65 and over', 'Early childhood - aged under 6', 'Females',
    'Gay, lesbian, bisexual, transgender or intersex persons', 'Males',
    'People at risk of homelessness/ people experiencing homelessness',
    'People with disabilities', 'Victims of crime (including family violence)',
    'Animals', 'Financially disadvantaged people',
    'People in rural/regional/remote communities',
    'People with chronic illness (including terminal illness)',
    'Pre/post release offenders and/or their families',
    'Veterans and/or their families', 'Youth - 15 to under 25',
    'Adults - aged 25 to under 65', 'Other charities',
    'People from a culturally and linguistically diverse background',
    'Unemployed persons', 'Victims of disaster', 'Other',
]

def yn(s):
    return bool(s) and s.strip().lower().startswith('y')

def parse_latlng(s):
    if not s: return None
    try:
        parts = [p.strip() for p in s.split('|')]
        if len(parts) != 2: return None
        lat, lon = float(parts[0]), float(parts[1])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180): return None
        return (lat, lon)
    except (ValueError, IndexError):
        return None

def main():
    out = {
        'total_programs': 0,
        'distinct_charities': set(),
        'operating_online': 0,
        'operating_overseas': 0,
        'beneficiary_counts': Counter(),  # across all programs
        'classification_counts': Counter(),
        'programs_per_charity': Counter(),  # abn -> count
        'location_count_hist': Counter(),  # 0..10
        'country_counts': Counter(),
        'locations': [],  # sampled lat/lon points for map
        'charity_names': {},  # abn -> name
    }
    # Geographic grid cells (0.5 deg buckets over AU)
    grid = Counter()

    with SRC.open(newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        for row in r:
            out['total_programs'] += 1
            abn = (row.get('ABN') or '').strip()
            name = (row.get('Charity Name') or '').strip()
            if abn:
                out['distinct_charities'].add(abn)
                out['programs_per_charity'][abn] += 1
                if name and abn not in out['charity_names']:
                    out['charity_names'][abn] = name

            if yn(row.get('Operating online')):
                out['operating_online'] += 1
            if yn(row.get('Operating overseas')):
                out['operating_overseas'] += 1

            for bc in BENEFICIARY_COLS:
                if yn(row.get(bc)):
                    out['beneficiary_counts'][bc] += 1

            cls = (row.get('Classification') or '').strip()
            if cls:
                out['classification_counts'][cls] += 1

            countries = (row.get('overseas countries') or '').strip()
            if countries:
                # Comma- or semicolon-separated country list
                for c in countries.replace(';', ',').split(','):
                    c = c.strip()
                    if c and len(c) < 60:
                        out['country_counts'][c] += 1

            loc_count = 0
            for i in range(1, 11):
                ll = parse_latlng(row.get(f'Operating Location {i} lat/long'))
                if ll:
                    loc_count += 1
                    lat, lon = ll
                    # bucket to 0.5 degrees for heat grid
                    bx = round(lon * 2) / 2
                    by = round(lat * 2) / 2
                    grid[(by, bx)] += 1
            out['location_count_hist'][loc_count] += 1

    # programs per charity → histogram (cap 10+)
    ppc_hist = Counter()
    for abn, n in out['programs_per_charity'].items():
        k = str(n) if n < 10 else '10+'
        ppc_hist[k] += 1

    # top charities by program count
    top_by_programs = sorted(
        ((n, abn, out['charity_names'].get(abn, '')) for abn, n in out['programs_per_charity'].items()),
        key=lambda x: -x[0])[:20]

    # Grid cells sorted desc
    grid_out = [[lat, lon, n] for (lat, lon), n in grid.items()]
    grid_out.sort(key=lambda r: -r[2])

    j = {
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
            {'count': n, 'abn': abn, 'name': nm}
            for n, abn, nm in top_by_programs],
        'grid_cells': grid_out[:3000],  # cap for json size
    }
    with OUT.open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'wrote {OUT} — {out["total_programs"]:,} programs, '
          f'{len(out["distinct_charities"]):,} charities, '
          f'{len(grid)} grid cells', file=sys.stderr)

if __name__ == '__main__':
    main()
