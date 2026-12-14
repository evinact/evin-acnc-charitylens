#!/usr/bin/env python3
"""Build ais_timeseries.json: headline aggregates per AIS year.

Scans ais_data/ais{YY}.csv for every year present and emits a
per-year dictionary of aggregates suitable for multi-year charting.
Only uses fields that are stable across the ACNC AIS releases.
"""
import csv, json, sys, re
from pathlib import Path
from collections import Counter

DATA_DIR = Path('ais_data')
OUT = Path('ais_timeseries.json')

def num(s):
    if s is None: return None
    s = s.strip().replace(',', '').replace('$', '')
    if not s or s.lower() in ('na','n/a','null'): return None
    try: return float(s)
    except ValueError: return None

def yn(s):
    if not s: return False
    return s.strip().lower().startswith('y')

def build_header_map(fieldnames):
    """Case-insensitive, whitespace-normalised header lookup."""
    m = {}
    for h in fieldnames:
        if h is None: continue
        key = re.sub(r'\s+', ' ', h.strip().lower())
        m[key] = h
    def get(row, *candidates):
        for c in candidates:
            k = re.sub(r'\s+', ' ', c.strip().lower())
            if k in m:
                return row.get(m[k])
        return None
    return get

def summarise(year, path):
    out = {
        'year': year,
        'returns': 0,
        'by_size': Counter(),
        'rev_total': 0.0,
        'exp_total': 0.0,
        'donations': 0.0,
        'govt': 0.0,
        'goods': 0.0,
        'invest': 0.0,
        'other_rev': 0.0,
        'emp_expenses': 0.0,
        'grants_au': 0.0,
        'grants_oseas': 0.0,
        'other_exp': 0.0,
        'assets': 0.0,
        'liabilities': 0.0,
        'staff_ft': 0, 'staff_pt': 0, 'staff_cas': 0, 'staff_vol': 0,
        'fte_total': 0.0,
        'surplus_pos': 0, 'surplus_neg': 0, 'surplus_zero': 0,
        'international_any': 0,
        'international_overseas_ops': 0,
        'modifications': 0,
        'conducted': 0,
        'related_party': 0,
        'online_fundraising': 0,
        'basic_religious': 0,
    }

    with path.open(newline='', encoding='utf-8-sig', errors='replace') as f:
        r = csv.DictReader(f)
        get = build_header_map(r.fieldnames or [])
        for row in r:
            out['returns'] += 1
            size = (get(row, 'charity size') or 'Unknown').strip() or 'Unknown'
            out['by_size'][size] += 1
            if yn(get(row, 'conducted activities')): out['conducted'] += 1
            if yn(get(row, 'charity report has a modification')): out['modifications'] += 1
            if yn(get(row, 'charity has reportable related party transactions')): out['related_party'] += 1
            if yn(get(row, 'fundraising - online')): out['online_fundraising'] += 1
            if yn(get(row, 'basic religious charity')): out['basic_religious'] += 1

            intl_ops = yn(get(row, 'international activities undertaken - operating overseas including programs',
                                   'operates overseas'))
            intl_tr  = yn(get(row, 'international activities undertaken - transferring goods or services overseas'))
            intl_other = yn(get(row, 'other international activities'))
            if intl_ops: out['international_overseas_ops'] += 1
            if intl_ops or intl_tr or intl_other: out['international_any'] += 1

            rev = num(get(row, 'total revenue', 'total gross income')) or 0.0
            exp = num(get(row, 'total expenses')) or 0.0
            surplus = num(get(row, 'net surplus/deficit', 'net surplus / deficit'))
            if surplus is None: surplus = rev - exp
            if surplus > 0: out['surplus_pos'] += 1
            elif surplus < 0: out['surplus_neg'] += 1
            else: out['surplus_zero'] += 1

            out['rev_total']    += rev
            out['exp_total']    += exp
            out['donations']    += num(get(row, 'donations and bequests')) or 0.0
            out['govt']         += num(get(row, 'revenue from government')) or 0.0
            out['goods']        += num(get(row, 'revenue from goods and services')) or 0.0
            out['invest']       += num(get(row, 'revenue from investments')) or 0.0
            out['other_rev']    += num(get(row, 'all other revenue', 'other revenue')) or 0.0
            out['emp_expenses'] += num(get(row, 'employee expenses')) or 0.0
            out['grants_au']    += num(get(row, 'grants and donations made for use in Australia')) or 0.0
            out['grants_oseas'] += num(get(row, 'grants and donations made for use outside Australia')) or 0.0
            out['other_exp']    += num(get(row, 'all other expenses', 'other expenses')) or 0.0
            out['assets']       += num(get(row, 'total assets')) or 0.0
            out['liabilities']  += num(get(row, 'total liabilities')) or 0.0

            out['staff_ft']  += int(num(get(row, 'staff - full time')) or 0)
            out['staff_pt']  += int(num(get(row, 'staff - part time')) or 0)
            out['staff_cas'] += int(num(get(row, 'staff - casual')) or 0)
            out['staff_vol'] += int(num(get(row, 'staff - volunteers')) or 0)
            out['fte_total'] += num(get(row, 'total full time equivalent staff')) or 0.0

    out['by_size'] = dict(out['by_size'])
    return out

def main():
    years = []
    for p in sorted(DATA_DIR.glob('ais*.csv')):
        m = re.match(r'ais(\d{2})\.csv$', p.name)
        if not m: continue
        yy = int(m.group(1))
        year = 2000 + yy if yy < 90 else 1900 + yy
        print(f'processing {year} ({p.name})...', file=sys.stderr)
        years.append(summarise(year, p))

    years.sort(key=lambda y: y['year'])
    j = {'years': years}
    with OUT.open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',',':'))
    print(f'wrote {OUT} — {len(years)} year(s): {[y["year"] for y in years]}',
          file=sys.stderr)

if __name__ == '__main__':
    main()
