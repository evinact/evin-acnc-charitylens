#!/usr/bin/env python3
"""Build ais.json aggregates from datadotgov_ais24.csv."""
import csv, json, sys, math
from pathlib import Path
from collections import Counter, defaultdict

SRC = Path('ais_data/ais24.csv')
OUT = Path('ais.json')
YEAR = 2024

def num(s):
    if s is None: return None
    s = s.strip().replace(',', '').replace('$', '')
    if not s or s.lower() in ('na', 'n/a', 'null'): return None
    try: return float(s)
    except ValueError: return None

def yn(s):
    if not s: return None
    return s.strip().lower().startswith('y')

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

def main():
    out = {
        'year': YEAR,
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
        'kmp_pay_samples': [],  # (name, abn, pay, count) for top table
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
        'kmp_count_hist': Counter(),  # cap 20
        'top_revenue': [],  # (rev, name, abn, size)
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

    with SRC.open(newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        for row in r:
            out['total_returns'] += 1
            size = row.get('charity size') or 'Unknown'
            out['by_size'][size] += 1
            name = row.get('charity name','').strip()
            abn = row.get('abn','').strip()

            if yn(row.get('conducted activities')): out['conducted_activities'] += 1
            if yn(row.get('charity report has a modification')): out['modifications'] += 1
            if yn(row.get('charity has reportable related party transactions')): out['related_party'] += 1
            if yn(row.get('fundraising - online')): out['online_fundraising'] += 1
            if yn(row.get('basic religious charity')): out['basic_religious'] += 1
            if yn(row.get('incorporated association')): out['incorporated_assoc'] += 1
            kmp_flag = (row.get('Key Management Personnel') or '').strip().lower() == 'yes'
            if kmp_flag: out['kmp_yes'] += 1

            frt = row.get('type of financial statement','').strip()
            if frt: out['fin_report_type'][frt] += 1

            intl_ops = yn(row.get('international activities undertaken - operating overseas including programs'))
            intl_tr = yn(row.get('international activities undertaken - transferring goods or services overseas'))
            intl_other = yn(row.get('other international activities'))
            if intl_ops: out['international_overseas_ops'] += 1
            if intl_tr: out['international_transfers'] += 1
            if intl_ops or intl_tr or intl_other: out['international_any'] += 1

            # financials
            rev = num(row.get('total revenue')) or 0.0
            exp = num(row.get('total expenses')) or 0.0
            surplus = num(row.get('net surplus/deficit'))
            if surplus is None: surplus = rev - exp
            govt = num(row.get('revenue from government')) or 0.0
            donations = num(row.get('donations and bequests')) or 0.0
            goods = num(row.get('revenue from goods and services')) or 0.0
            invest = num(row.get('revenue from investments')) or 0.0
            other_rev = num(row.get('all other revenue')) or 0.0
            other_inc = num(row.get('other income')) or 0.0
            emp = num(row.get('employee expenses')) or 0.0
            interest = num(row.get('interest expenses')) or 0.0
            grants_au = num(row.get('grants and donations made for use in Australia')) or 0.0
            grants_os = num(row.get('grants and donations made for use outside Australia')) or 0.0
            other_exp = num(row.get('all other expenses')) or 0.0
            assets = num(row.get('total assets')) or 0.0
            liab = num(row.get('total liabilities')) or 0.0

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

            # revenue size bucket
            if rev > 0:
                b = rev_bucket(rev)
                if b:
                    out['rev_bucket'][b] += 1
                    out['rev_bucket_by_size'][size][b] += 1

            # shares (only when rev > 0)
            if rev > 0:
                gs = pct_bin(100.0 * govt / rev) if govt >= 0 else None
                if gs: out['govt_share_hist'][gs] += 1
                ds = pct_bin(100.0 * donations / rev) if donations >= 0 else None
                if ds: out['donation_share_hist'][ds] += 1
            if rev > 0 and emp >= 0:
                es = pct_bin(min(100.0 * emp / rev, 100.0))
                if es: out['emp_share_hist'][es] += 1

            # staff
            ft = int(num(row.get('staff - full time')) or 0)
            pt = int(num(row.get('staff - part time')) or 0)
            cas = int(num(row.get('staff - casual')) or 0)
            vol = int(num(row.get('staff - volunteers')) or 0)
            fte = num(row.get('total full time equivalent staff')) or 0.0
            out['staff_ft'] += ft; out['staff_pt'] += pt
            out['staff_cas'] += cas; out['staff_vol'] += vol
            out['fte_total'] += fte

            # fundraising state registrations
            fund_states = 0
            for s in STATES:
                key = f'fundraising - {s.lower()}'
                if yn(row.get(key)):
                    fund_states += 1
                    out['fundraising_by_state'][s] += 1
            out['fundraising_states_hist'][fund_states] += 1

            # KMP
            kmp_n = int(num(row.get('Number of Key Management Personnel')) or 0)
            kmp_pay = num(row.get('Total paid to Key Management Personnel')) or 0.0
            if kmp_flag and kmp_n > 0:
                out['kmp_count_total'] += kmp_n
                out['kmp_pay_total'] += kmp_pay
                bkt = str(kmp_n) if kmp_n <= 20 else '20+'
                out['kmp_count_hist'][bkt] += 1
                if kmp_pay > 0:
                    push_top('top_kmp_pay', (kmp_pay, name, abn, kmp_n, size))

            # top lists
            if rev > 0:
                push_top('top_revenue', (rev, name, abn, size))
            if emp > 0:
                push_top('top_employees', (emp, name, abn, size))
            if donations > 0:
                push_top('top_donations', (donations, name, abn, size))
            if govt > 0:
                push_top('top_govt', (govt, name, abn, size))

    # JSONify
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

    with OUT.open('w', encoding='utf-8') as f:
        json.dump(j, f, separators=(',', ':'))
    print(f'wrote {OUT} — {out["total_returns"]:,} returns', file=sys.stderr)

if __name__ == '__main__':
    main()
