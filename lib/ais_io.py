"""Shared AIS CSV/XLSX/XLS row-iteration and header-lookup utilities.

Normalises column headers so that the underscore_Case variants used in
early ACNC releases (2014-2018) are interchangeable with the canonical
`lower case with spaces` variants used from 2019 onward.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

def num(s):
    if s is None: return None
    if isinstance(s, (int, float)): return float(s)
    s = str(s).strip().replace(',', '').replace('$', '')
    if not s or s.lower() in ('na', 'n/a', 'null'): return None
    try: return float(s)
    except ValueError: return None

def yn(s):
    if s is None: return False
    return str(s).strip().lower().startswith('y')

def _norm(s):
    return re.sub(r'[\s_]+', ' ', (s or '').strip().lower())

def build_header_map(fieldnames):
    m = {}
    for h in fieldnames:
        if h is None: continue
        m[_norm(h)] = h
    def get(row, *candidates):
        for c in candidates:
            k = _norm(c)
            if k in m:
                return row.get(m[k])
        return None
    return get

def iter_rows_csv(path):
    with path.open(newline='', encoding='utf-8-sig', errors='replace') as f:
        r = csv.DictReader(f)
        yield r.fieldnames or []
        for row in r:
            yield row

def iter_rows_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = ws.iter_rows(values_only=True)
    header_raw = next(rows)
    header = [('' if h is None else str(h)) for h in header_raw]
    yield header
    for row in rows:
        if row is None: continue
        if all(v is None for v in row): continue
        rec = {}
        for h, v in zip(header, row):
            if v is None: rec[h] = ''
            elif isinstance(v, (int, float)): rec[h] = str(v)
            else: rec[h] = str(v)
        yield rec

def iter_rows_xls(path):
    import xlrd
    book = xlrd.open_workbook(path)
    sh = book.sheet_by_index(0)
    header = [str(sh.cell_value(0, c)) for c in range(sh.ncols)]
    yield header
    for r in range(1, sh.nrows):
        rec = {}
        for c, h in enumerate(header):
            v = sh.cell_value(r, c)
            if v == '': rec[h] = ''
            elif isinstance(v, float) and v.is_integer(): rec[h] = str(int(v))
            else: rec[h] = str(v)
        yield rec

def iter_rows(path: Path):
    ext = path.suffix.lower()
    if ext == '.csv':  return iter_rows_csv(path)
    if ext == '.xlsx': return iter_rows_xlsx(path)
    if ext == '.xls':  return iter_rows_xls(path)
    raise ValueError(f'unsupported extension: {ext}')
