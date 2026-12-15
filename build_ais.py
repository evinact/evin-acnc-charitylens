#!/usr/bin/env python3
"""Build a per-year AIS aggregate JSON (ais_full_{YY}.json).

Can be invoked per-file:
    python3 build_ais.py --year 2024 --input ais_data/ais24.csv \
                         --output ais_full_24.json

or against the whole ais_data/ais{YY}.(csv|xlsx|xls) set:
    python3 build_ais.py --all
"""
import argparse, json, math, re, sys
from pathlib import Path
from collections import Counter, defaultdict

sys.path.insert(0, str(Path(__file__).parent))
from lib.ais_io import iter_rows, build_header_map, num, yn

REV_BUCKETS = [
    ('<$10k', 0, 1e4),
    ('$10k–$50k', 1e4, 5e4),
    ('$50k–$250k', 5e4, 2.5e5),
    ('$250k–$1M', 2.5e5, 1e6),
    ('$1M–$5M', 1e6, 5e6),
    ('$5M–$25M', 5e6, 2.5e7),
    ('$25M–$100M', 2.5e7, 1e8),
    ('$100M+', 1e8, math.inf),
]
def rev_bucket(v):
    for lbl, lo, hi in REV_BUCKETS:
        if lo <= v < hi: return lbl
    return None

PCT_BINS = [(0,10),(10,25),(25,50),(50,75),(75,100),(100,100.0001)]
def pct_bin(v):
    for lo, hi in PCT_BINS:
        if lo <= v < hi: return f'{lo}–{hi if hi<=100 else 100}%'
    return None

SIZE_ORDER = ['Small','Medium','Large','Extra Large','Unknown']
STATES = ['ACT','NSW','NT','QLD','SA','TAS','VIC','WA']

def build_year(year, path, out_path):
    out = {
        'year': year,
        'total_returns': 0,
        'by_size': Counter(),
        'conducted_activities': 0,
        'modifications': 0,
        'international_any': 0,
        'international_overseas_ops': 0,
        'international_transfers': 0,
        'related_party': 0,
        'online_fundraising': 0,
        'kmp_yes': 0,
        'kmp_count_total': 0,
        'kmp_pay_total': 0.0,
        'basic_religious': 0,
        'incorporated_assoc': 0,
        'fin_report_type': Counter(),
        'rev_total': 0.0,
        'exp_total': 0.0,
        'surplus_pos_count': 0,
        'surplus_neg_count': 0,
        'surplus_zero_count': 0,
        'rev_from_govt': 0.0,
        'rev_donations': 0.0,
        'rev_goods': 0.0,
        'rev_invest': 0.0,
        'rev_other': 0.0,
        'other_income': 0.0,
        'grants_au': 0.0,
        'grants_oseas': 0.0,
        'emp_expenses': 0.0,
        'interest_expenses': 0.0,
        'other_expenses': 0.0,
        'assets_total': 0.0,
        'liab_total': 0.0,
        'staff_ft': 0, 'staff_pt': 0, 'staff_cas': 0, 'staff_vol': 0,
        'fte_total': 0.0,
        'rev_bucket': Counter(),
        'rev_bucket_by_size': defaultdict(Counter),
        'govt_share_hist': Counter(),
        'donation_share_hist': Counter(),
        'emp_share_hist': Counter(),
        'fundraising_states_hist': Counter(),
        'fundraising_by_state': Counter(),
        'kmp_count_hist': Counter(),
        'top_revenue': [],
        'top_employees': [],
        'top_donations': [],
        'top_govt': [],
        'top_kmp_pay': [],
    }

    def push_top(bucket_key, entry, cap=25):
        bucket = out[bucket_key]
        bucket.append(entry)
        bucket.sort(key=lambda e: -e[0])
        del bucket[cap:]

    src = iter_rows(path)
    header = next(src)
    get = build_header_map(header)

    for row in src:
        out['total_returns'] += 1
        raw_size = (get(row, 'charity size') or '').strip()
        size = raw_size.title() if raw_size else 'Unknown'
        if size not in ('Small','Medium','Large','Extra Large'):
            size = 'Unknown'
        out['by_size'][size] += 1
        name = (get(row, 'charity name') or '').strip()
        abn = (get(row, 'abn') or '').strip()

        if yn(get(row, 'conducted activities')): out['conducted_activities'] += 1
        if yn(get(row, 'charity report has a modification')): out['modifications'] += 1
        if yn(get(row, 'charity has reportable related party transactions')): out['related_party'] += 1
        if yn(get(row, 'fundraising - online')): out['online_fundraising'] += 1
        if yn(get(row, 'basic religious charity', 'brc')): out['basic_religious'] += 1
        if yn(get(row, 'incorporated association')): out['incorporated_assoc'] += 1
        kmp_raw = (get(row, 'Key Management Personnel') or '').strip().lower()
        kmp_flag = kmp_raw == 'yes' or kmp_raw == 'y'
        if kmp_flag: out['kmp_yes'] += 1

        frt = (get(row, 'type of financial statement') or '').strip()
        if frt: out['fin_report_type'][frt] += 1

        intl_ops = yn(get(row, 'international activities undertaken - operating overseas including programs',
                               'operates overseas'))
        intl_tr = yn(get(row, 'international activities undertaken - transferring goods or services overseas'))
        intl_other = yn(get(row, 'other international activities', 'international activities'))
        if intl_ops: out['international_overseas_ops'] += 1
        if intl_tr: out['international_transfers'] += 1
        if intl_ops or intl_tr or intl_other: out['international_any'] += 1

        rev = num(get(row, 'total revenue', 'total gross income')) or 0.0
        exp = num(get(row, 'total expenses')) or 0.0
        surplus = num(get(row, 'net surplus/deficit', 'net surplus / deficit', 'net surplus deficit'))
        if surplus is None: surplus = rev - exp
        govt = num(get(row, 'revenue from government', 'government grants')) or 0.0
        donations = num(get(row, 'donations and bequests')) or 0.0
        goods = num(get(row, 'revenue from goods and services')) or 0.0
        invest = num(get(row, 'revenue from investments')) or 0.0
        other_rev = num(get(row, 'all other revenue', 'other revenue')) or 0.0
        other_inc = num(get(row, 'other income')) or 0.0
        emp = num(get(row, 'employee expenses')) or 0.0
        interest = num(get(row, 'interest expenses')) or 0.0
        grants_au = num(get(row, 'grants and donations made for use in Australia')) or 0.0
        grants_os = num(get(row, 'grants and donations made for use outside Australia')) or 0.0
        other_exp = num(get(row, 'all other expenses', 'other expenses')) or 0.0
        assets = num(get(row, 'total assets')) or 0.0
        liab = num(get(row, 'total liabilities')) or 0.0

        out['rev_total'] += rev
        out['exp_total'] += exp
        out['rev_from_govt'] += govt
        out['rev_donations'] += donations
        out['rev_goods'] += goods
        out['rev_invest'] += invest
        out['rev_other'] += other_rev
        out['other_income'] += other_inc
        out['grants_au'] += grants_au
        out['grants_oseas'] += grants_os
        out['emp_expenses'] += emp
        out['interest_expenses'] += interest
        out['other_expenses'] += other_exp
        out['assets_total'] += assets
        out['liab_total'] += liab

        if surplus > 0: out['surplus_pos_count'] += 1
        elif surplus < 0: out['surplus_neg_count'] += 1
        else: out['surplus_zero_count'] += 1

        if rev > 0:
            b = rev_bucket(rev)
            if b:
                out['rev_bucket'][b] += 1
                out['rev_bucket_by_size'][size][b] += 1

        if rev > 0:
            gs = pct_bin(100.0 * govt / rev) if govt >= 0 else None
            if gs: out['govt_share_hist'][gs] += 1
            ds = pct_bin(100.0 * donations / rev) if donations >= 0 else None
            if ds: out['donation_share_hist'][ds] += 1
        if rev > 0 and emp >= 0:
            es = pct_bin(min(100.0 * emp / rev, 100.0))
            if es: out['emp_share_hist'][es] += 1

        ft = int(num(get(row, 'staff - full time')) or 0)
        pt = int(num(get(row, 'staff - part time')) or 0)
        cas = int(num(get(row, 'staff - casual')) or 0)
        vol = int(num(get(row, 'staff - volunteers')) or 0)
        fte = num(get(row, 'total full time equivalent staff')) or 0.0
        out['staff_ft'] += ft; out['staff_pt'] += pt
        out['staff_cas'] += cas; out['staff_vol'] += vol
        out['fte_total'] += fte

        fund_states = 0
        for s in STATES:
            if yn(get(row, f'fundraising - {s.lower()}')):
                fund_states += 1
                out['fundraising_by_state'][s] += 1
        out['fundraising_states_hist'][fund_states] += 1

        kmp_n = int(num(get(row, 'Number of Key Management Personnel')) or 0)
        kmp_pay = num(get(row, 'Total paid to Key Management Personnel')) or 0.0
        if kmp_flag and kmp_n > 0:
            out['kmp_count_total'] += kmp_n
            out['kmp_pay_total'] += kmp_pay
            bkt = str(kmp_n) if kmp_n <= 20 else '20+'
            out['kmp_count_hist'][bkt] += 1
            if kmp_pay > 0:
                push_top('top_kmp_pay', (kmp_pay, name, abn, kmp_n, size))

        if rev > 0:
            push_top('top_revenue', (rev, name, abn, size))
        if emp > 0:
            push_top('top_employees', (emp, name, abn, size))
        if donations > 0:
            push_top('top_donations', (donations, name, abn, size))
        if govt > 0:
            push_top('top_govt', (govt, name, abn, size))

    def ord_counter(c, order=None):
        if order: return {k: c.get(k, 0) for k in order}
        return dict(c.most_common())

    j = {
        'year': out['year'],
        'total_returns': out['total_returns'],
        'by_size': ord_counter(out['by_size'], SIZE_ORDER),
        'conducted_activities': out['conducted_activities'],
        'modifications': out['modifications'],
        'international_any': out['international_any'],
        'international_overseas_ops': out['international_overseas_ops'],
        'international_transfers': out['international_transfers'],
        'related_party': out['related_party'],
        'online_fundraising': out['online_fundraising'],
        'kmp_yes': out['kmp_yes'],
        'kmp_count_total': out['kmp_count_total'],
        'kmp_pay_total': out['kmp_pay_total'],
        'basic_religious': out['basic_religious'],
        'incorporated_assoc': out['incorporated_assoc'],
        'fin_report_type': ord_counter(out['fin_report_type']),
        'rev_total': out['rev_total'],
        'exp_total': out['exp_total'],
        'surplus_pos_count': out['surplus_pos_count'],
        'surplus_neg_count': out['surplus_neg_count'],
        'surplus_zero_count': out['surplus_zero_count'],
        'rev_mix': {
            'Government': out['rev_from_govt'],
            'Donations & bequests': out['rev_donations'],
            'Goods & services': out['rev_goods'],
            'Investments': out['rev_invest'],
            'Other revenue': out['rev_other'],
        },
        'exp_mix': {
            'Employee expenses': out['emp_expenses'],
            'Interest': out['interest_expenses'],
            'Grants (AU)': out['grants_au'],
            'Grants (Overseas)': out['grants_oseas'],
            'Other expenses': out['other_expenses'],
        },
        'other_income': out['other_income'],
        'assets_total': out['assets_total'],
        'liab_total': out['liab_total'],
        'staff': {
            'full_time': out['staff_ft'],
            'part_time': out['staff_pt'],
            'casual': out['staff_cas'],
            'volunteers': out['staff_vol'],
            'fte_total': out['fte_total'],
        },
        'rev_bucket': ord_counter(out['rev_bucket'], [b[0] for b in REV_BUCKETS]),
        'rev_bucket_by_size': {
            sz: ord_counter(out['rev_bucket_by_size'].get(sz, Counter()),
                            [b[0] for b in REV_BUCKETS])
            for sz in SIZE_ORDER
        },
        'govt_share_hist': ord_counter(out['govt_share_hist'],
            [f'{lo}–{hi if hi<=100 else 100}%' for lo,hi in PCT_BINS]),
        'donation_share_hist': ord_counter(out['donation_share_hist'],
            [f'{lo}–{hi if hi<=100 else 100}%' for lo,hi in PCT_BINS]),
        'emp_share_hist': ord_counter(out['emp_share_hist'],
            [f'{lo}–{hi if hi<=100 else 100}%' for lo,hi in PCT_BINS]),
        'fundraising_states_hist': {str(k): out['fundraising_states_hist'][k]
            for k in sorted(out['fundraising_states_hist'])},
        'fundraising_by_state': ord_counter(out['fundraising_by_state'], STATES),
        'kmp_count_hist': ord_counter(out['kmp_count_hist'],
            [str(i) for i in range(1,21)] + ['20+']),
        'top_revenue': [
            {'rev': v, 'name': n, 'abn': a, 'size': s}
            for v,n,a,s in out['top_revenue'][:20]],
        'top_employees': [
            {'emp': v, 'name': n, 'abn': a, 'size': s}
            for v,n,a,s in out['top_employees'][:20]],
        'top_donations': [
            {'don': v, 'name': n, 'abn': a, 'size': s}
            for v,n,a,s in out['top_donations'][:20]],
        'top_govt': [
            {'govt': v, 'name': n, 'abn': a, 'size': s}
            for v,n,a,s in out['top_govt'][:20]],
        'top_kmp_pay': [
            {'pay': v, 'name': n, 'abn': a, 'kmp_n': k, 'size': s}
            for v,n,a,k,s in out['top_kmp_pay'][:20]],
    }

    with Path(out_path).open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'  wrote {out_path} — {out["total_returns"]:,} returns', file=sys.stderr)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--year', type=int)
    ap.add_argument('--input', type=Path)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--all', action='store_true',
                    help='Scan ais_data/ and build ais_full_YY.json for every year.')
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
            out_path = Path(f'ais_full_{yy:02d}.json')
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
