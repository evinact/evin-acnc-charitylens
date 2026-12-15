#!/usr/bin/env python3
"""Build per-year ais_groups_{YY}.json from
ais_data/ais{YY}_group_members.(xlsx|xls|csv).

Column names drift across releases. Accepted header variants:
  Group name   : "ACNC Group" / "Group name" / "ACNC group name"
  Member ABN   : "Group member ABN" / "Member ABN" / "ABN"
  Member name  : "Group member - Legal name" / "Member legal name"
                 / "Member name" / "Legal name"
  Start date   : "Group Start Date" / "Start date" / "Start of group"
  End date     : "Group End Date" / "End date"
"""
import argparse, json, re, sys
from pathlib import Path
from collections import Counter, defaultdict

sys.path.insert(0, str(Path(__file__).parent))
from lib.ais_io import iter_rows, build_header_map

def to_year(v):
    if v is None or v == '': return None
    if hasattr(v, 'year'): return v.year
    s = str(v).strip()
    if not s: return None
    # ISO
    m = re.match(r'(\d{4})', s)
    if m: return int(m.group(1))
    # d/m/Y
    m = re.match(r'\d{1,2}[/-]\d{1,2}[/-](\d{2,4})', s)
    if m:
        y = int(m.group(1))
        return 2000 + y if y < 90 else (1900 + y if y < 100 else y)
    return None

def build_year(year, path, out_path):
    src = iter_rows(path)
    header = next(src)
    get = build_header_map(header)

    groups = defaultdict(list)
    year_hist = Counter()
    member_abns = set()
    active, closed, total = 0, 0, 0

    for row in src:
        if row is None: continue
        if all((v is None or v == '') for v in row.values()): continue
        total += 1
        group = get(row, 'ACNC Group', 'Group name', 'ACNC group name',
                         'Group Name', 'Group',
                         'Name of ACNC approved group')
        if group is None: continue
        group = str(group).strip()
        if not group: continue
        abn = get(row, 'Group member ABN', 'Member ABN', 'ABN', 'Member_ABN')
        name = get(row, 'Group member - Legal name', 'Member legal name',
                        'Member name', 'Legal name', 'Charity_Name', 'Member Name',
                        'Charity legal name', 'Charity Name')
        start = get(row, 'Group Start Date', 'Start date', 'Start of group',
                         'Date charity started reporting as a group')
        end = get(row, 'Group End Date', 'End date', 'Date left group',
                       'Date charity ended reporting as a group')

        abn_s = str(abn).strip() if abn is not None else ''
        name_s = str(name).strip() if name is not None else ''
        start_year = to_year(start)
        is_closed = end not in (None, '', 'N', 'n')
        if is_closed: closed += 1
        else: active += 1
        if start_year: year_hist[start_year] += 1
        if abn_s: member_abns.add(abn_s)
        groups[group].append({'abn': abn_s, 'name': name_s,
                              'start_year': start_year, 'closed': is_closed})

    mpg_counter = Counter()
    for members in groups.values():
        n = len(members)
        bk = (str(n) if n < 10 else
              ('10-19' if n < 20 else ('20-49' if n < 50 else '50+')))
        mpg_counter[bk] += 1

    top_groups = sorted(groups.items(), key=lambda kv: -len(kv[1]))[:25]

    j = {
        'year': year,
        'total_rows': total,
        'distinct_groups': len(groups),
        'distinct_member_abns': len(member_abns),
        'active_memberships': active,
        'closed_memberships': closed,
        'members_per_group_hist': {k: mpg_counter[k]
            for k in ['1','2','3','4','5','6','7','8','9','10-19','20-49','50+']
            if mpg_counter[k]},
        'group_start_year_hist': {str(y): year_hist[y] for y in sorted(year_hist)},
        'top_groups': [
            {'group': g_name,
             'member_count': len(members),
             'members': [{'abn': m['abn'], 'name': m['name'],
                          'start_year': m['start_year'], 'closed': m['closed']}
                         for m in sorted(members, key=lambda x: (x['closed'], x['name']))]}
            for g_name, members in top_groups],
    }
    with Path(out_path).open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'  wrote {out_path} — {len(groups):,} groups / {total:,} rows', file=sys.stderr)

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
            m = re.match(r'ais(\d{2})_group_members\.(csv|xlsx|xls)$', p.name, re.IGNORECASE)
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
            out = Path(f'ais_groups_{yy:02d}.json')
            print(f'[{year}] {p.name} -> {out.name}', file=sys.stderr)
            try:
                build_year(year, p, out)
            except Exception as e:
                print(f'  FAILED {year}: {e}', file=sys.stderr)
        return

    if not (args.year and args.input):
        ap.error('--year and --input required unless --all')
    yy = args.year % 100
    build_year(args.year, args.input, Path(f'ais_groups_{yy:02d}.json'))

if __name__ == '__main__':
    main()
