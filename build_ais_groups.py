#!/usr/bin/env python3
"""Build ais_groups.json aggregates from datadotgov_ais24_group_members.xlsx."""
import json, sys
from pathlib import Path
from collections import Counter, defaultdict
import openpyxl

SRC = Path('ais_data/ais24_group_members.xlsx')
OUT = Path('ais_groups.json')

def main():
    wb = openpyxl.load_workbook(SRC, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    hdr = [str(h).strip() if h else '' for h in header]
    idx = {name: hdr.index(name) for name in
           ['ACNC Group', 'Group member ABN', 'Group member - Legal name',
            'Group Start Date', 'Group End Date'] if name in hdr}

    groups = defaultdict(list)  # group -> list of member records
    year_hist = Counter()  # group start year
    member_abns = set()
    active, closed = 0, 0
    total = 0
    for row in rows:
        if not row or all(v is None for v in row): continue
        total += 1
        group = row[idx['ACNC Group']]
        if group is None: continue
        group = str(group).strip()
        abn = row[idx['Group member ABN']]
        name = row[idx['Group member - Legal name']]
        start = row[idx['Group Start Date']]
        end = row[idx.get('Group End Date', -1)] if 'Group End Date' in idx else None
        abn_s = str(abn).strip() if abn is not None else ''
        name_s = str(name).strip() if name is not None else ''
        start_year = None
        if hasattr(start, 'year'):
            start_year = start.year
        if end is None:
            active += 1
        else:
            closed += 1
        if start_year:
            year_hist[start_year] += 1
        if abn_s:
            member_abns.add(abn_s)
        groups[group].append({'abn': abn_s, 'name': name_s,
                              'start_year': start_year, 'closed': end is not None})

    # members per group hist
    mpg_counter = Counter()
    for g, members in groups.items():
        n = len(members)
        bk = str(n) if n < 10 else ('10-19' if n < 20 else ('20-49' if n < 50 else '50+'))
        mpg_counter[bk] += 1

    # top groups
    top_groups = sorted(groups.items(), key=lambda kv: -len(kv[1]))[:25]

    j = {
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
            {'group': name,
             'member_count': len(members),
             'members': [{'abn': m['abn'], 'name': m['name'],
                          'start_year': m['start_year'], 'closed': m['closed']}
                         for m in sorted(members, key=lambda x: (x['closed'], x['name']))]}
            for name, members in top_groups],
    }
    with OUT.open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'wrote {OUT} — {len(groups):,} groups, '
          f'{total:,} membership rows, {len(member_abns):,} distinct members',
          file=sys.stderr)

if __name__ == '__main__':
    main()
