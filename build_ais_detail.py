#!/usr/bin/env python3
"""Build per-year ais_detail_{YY}.json: compact per-charity records for
client-side filtering on the AIS page.

Shape:
  {
    "year": 2024,
    "sizes": ["Small","Medium","Large","Unknown"],
    "fields": ["sz","fl","rev","exp","govt","don","goods","inv","oth",
               "emp","ast","lib","ft","pt","cas","vol","kmpN","kmpP",
               "name","abn"],
    "rows": [ [sz, fl, rev, ..., name, abn], ... ]
  }

Flag bits:
     1 = any international activity
     2 = report modified
     4 = KMP reported
     8 = related-party transactions
    16 = conducted activities
    32 = online fundraising
    64 = basic religious charity
   128 = incorporated association
   256 = operating overseas
   512 = transferring goods/services overseas
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib.ais_io import iter_rows, build_header_map, num, yn

SIZE_ORDER = ['Small','Medium','Large','Unknown']
FIELDS = ['sz','fl','rev','exp','govt','don','goods','inv','oth',
          'emp','ast','lib','ft','pt','cas','vol','kmpN','kmpP',
          'name','abn']

def _round(v):
    """Integer-round to keep the detail JSON compact; cents-level precision
    is never meaningful at sector-aggregate scales."""
    return int(round(v or 0.0))

def build_year(year, path, out_path):
    src = iter_rows(path)
    header = next(src)
    get = build_header_map(header)
    rows = []
    for row in src:
        raw_size = (get(row, 'charity size') or '').strip().title()
        if raw_size not in ('Small','Medium','Large'): raw_size = 'Unknown'
        sz = SIZE_ORDER.index(raw_size)

        intl_ops = yn(get(row, 'international activities undertaken - operating overseas including programs',
                               'operates overseas'))
        intl_tr = yn(get(row, 'international activities undertaken - transferring goods or services overseas'))
        intl_other = yn(get(row, 'other international activities', 'international activities'))
        intl = intl_ops or intl_tr or intl_other
        mod = yn(get(row, 'charity report has a modification'))
        kmp_raw = (get(row, 'Key Management Personnel') or '').strip().lower()
        kmp_flag = kmp_raw in ('yes','y')
        rp = yn(get(row, 'charity has reportable related party transactions'))
        cond = yn(get(row, 'conducted activities'))
        online = yn(get(row, 'fundraising - online'))
        basic_rel = yn(get(row, 'basic religious charity', 'brc'))
        inc_assoc = yn(get(row, 'incorporated association'))
        fl = ((1   if intl else 0) | (2   if mod else 0) |
              (4   if kmp_flag else 0) | (8   if rp else 0) |
              (16  if cond else 0) | (32  if online else 0) |
              (64  if basic_rel else 0) | (128 if inc_assoc else 0) |
              (256 if intl_ops else 0) | (512 if intl_tr else 0))

        rev = _round(num(get(row, 'total revenue', 'total gross income')))
        exp = _round(num(get(row, 'total expenses')))
        govt = _round(num(get(row, 'revenue from government', 'government grants')))
        don = _round(num(get(row, 'donations and bequests')))
        goods = _round(num(get(row, 'revenue from goods and services')))
        inv = _round(num(get(row, 'revenue from investments')))
        oth = _round(num(get(row, 'all other revenue', 'other revenue')))
        emp = _round(num(get(row, 'employee expenses')))
        ast = _round(num(get(row, 'total assets')))
        lib = _round(num(get(row, 'total liabilities')))
        ft = int(num(get(row, 'staff - full time')) or 0)
        pt = int(num(get(row, 'staff - part time')) or 0)
        cas = int(num(get(row, 'staff - casual')) or 0)
        vol = int(num(get(row, 'staff - volunteers')) or 0)
        kmpN = int(num(get(row, 'Number of Key Management Personnel')) or 0)
        kmpP = _round(num(get(row, 'Total paid to Key Management Personnel')))
        name = (get(row, 'charity name') or '').strip()
        abn = (get(row, 'abn') or '').strip()

        rows.append([sz, fl, rev, exp, govt, don, goods, inv, oth,
                     emp, ast, lib, ft, pt, cas, vol, kmpN, kmpP, name, abn])

    # Sort by revenue desc so top-N is just the prefix
    rows.sort(key=lambda r: -r[2])
    j = {'year': year, 'sizes': SIZE_ORDER, 'fields': FIELDS, 'rows': rows}
    with Path(out_path).open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'  wrote {out_path} — {len(rows):,} rows', file=sys.stderr)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--year', type=int)
    ap.add_argument('--input', type=Path)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()

    if args.all:
        FORMAT_PRIORITY = {'.csv': 0, '.xlsx': 1, '.xls': 2}
        candidates = {}
        for p in Path('ais_data').iterdir():
            m = re.match(r'ais(\d{2})\.(csv|xlsx|xls)$', p.name, re.IGNORECASE)
            if not m: continue
            yy = int(m.group(1))
            year = 2000 + yy if yy < 90 else 1900 + yy
            ext = '.' + m.group(2).lower()
            prev = candidates.get(year)
            if prev is None or FORMAT_PRIORITY[ext] < FORMAT_PRIORITY[prev[1]]:
                candidates[year] = (p, ext)
        for year in sorted(candidates):
            p, _ = candidates[year]
            yy = year % 100
            out_path = Path(f'ais_detail_{yy:02d}.json')
            print(f'[{year}] {p.name} -> {out_path}', file=sys.stderr)
            try:
                build_year(year, p, out_path)
            except Exception as e:
                print(f'  FAILED {year}: {e}', file=sys.stderr)
        return

    if not (args.year and args.input and args.output):
        ap.error('--year, --input, --output required unless --all is passed')
    build_year(args.year, args.input, args.output)

if __name__ == '__main__':
    main()
