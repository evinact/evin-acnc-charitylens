"""Slice build library.

A slice is a directory containing:
  - slice.json          : manifest (kind='org' | 'theme', criteria/source config)
  - optionally for 'org': members.json  (external member list)
  - index.html, analysis.html, discover.html, extras.html (hand-authored)
  - built artifacts: charities.csv, data.json, rows.json*, history.json, etc.

Two slice kinds:
  'org'   — external member list matched against the ACNC master register by
            website domain (primary) then fuzzy legal-name token overlap.
  'theme' — direct criteria filter over the master register
            (state + optional beneficiaries + purposes + operations_scope).

Entry points:
  build_slice(slice_dir, master_csv, run_build=True)
  discover_slices(root)  -> list of slice dirs

Each run writes:
  <slice>/charities.csv            — row subset (source for build.py)
  <slice>/members_matched.json     — for org slices
  <slice>/theme_summary.json       — for theme slices
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse


# ---------------- manifest ----------------

@dataclass
class Manifest:
    id: str
    kind: str
    label: str
    brand: dict
    source: dict | None       # for kind=org
    criteria: dict | None     # for kind=theme
    raw: dict


def load_manifest(slice_dir: Path) -> Manifest:
    mf = slice_dir / "slice.json"
    if not mf.exists():
        raise FileNotFoundError(f"missing slice.json in {slice_dir}")
    data = json.loads(mf.read_text())
    kind = data.get("kind")
    if kind not in {"org", "theme"}:
        raise ValueError(f"{slice_dir}: slice.json 'kind' must be 'org' or 'theme'")
    return Manifest(
        id=data.get("id", slice_dir.name),
        kind=kind,
        label=data.get("label", slice_dir.name),
        brand=data.get("brand") or {},
        source=data.get("source"),
        criteria=data.get("criteria"),
        raw=data,
    )


def discover_slices(root: Path) -> list[Path]:
    """Return every direct-subdirectory of `root` that contains slice.json."""
    out = []
    for p in sorted(root.iterdir()):
        if p.is_dir() and (p / "slice.json").exists():
            out.append(p)
    return out


# ---------------- shared helpers ----------------

def is_y(v) -> bool:
    return bool(v) and str(v).strip().upper() in {"Y", "YES", "TRUE", "1"}


def domain_of(url: str) -> str:
    if not url:
        return ""
    u = url.strip().lower()
    if not u.startswith("http"):
        u = "http://" + u
    try:
        host = urlparse(u).netloc
    except Exception:
        return ""
    host = host.split(":")[0]
    return host[4:] if host.startswith("www.") else host


def is_australia_only(row: dict) -> bool:
    oc = (row.get("Operating_Countries") or "").strip()
    if not oc:
        return True
    codes = {c.strip().upper() for c in re.split(r"[;,]", oc) if c.strip()}
    codes.discard("AUS")
    return not codes


def iter_rows(master_csv: Path) -> Iterable[tuple[list[str], dict]]:
    with open(master_csv, encoding="utf-8-sig", errors="replace") as f:
        r = csv.DictReader(f)
        header = r.fieldnames
        for row in r:
            yield header, row


# ---------------- 'org' slice: match external member list ----------------

STOPWORDS = {
    "the", "and", "of", "pty", "ltd", "limited", "inc", "incorporated",
    "corporation", "association", "society", "foundation", "services",
    "service", "company", "group", "australia", "aust", "co", "qld",
    "queensland",
}


def _toks(name: str) -> set:
    s = name.lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return {p for p in s.split() if p and p not in STOPWORDS}


def _name_overlap(a: str, b: str) -> float:
    ta, tb = _toks(a), _toks(b)
    if not ta or not tb:
        return 0.0
    common = ta & tb
    if not common:
        return 0.0
    return len(common) / min(len(ta), len(tb))


def _run_match(slice_dir: Path, mf: Manifest, master_csv: Path) -> int:
    src = mf.source or {}
    members_file = slice_dir / src.get("members_file", "members.json")
    threshold = float((src.get("match") or {}).get("threshold", 0.65))
    members_raw = json.loads(members_file.read_text())["members"]

    members = []
    for m in members_raw:
        url = m.get("url", "") or ""
        if "facebook.com" in url:
            url = ""
        members.append({"name": m["name"], "url": url, "domain": domain_of(url)})

    by_domain = {m["domain"]: m for m in members if m["domain"]}
    unmatched = {m["name"] for m in members}
    matched = []
    matched_abns: set[str] = set()
    header_out = None

    # Pass 1: domain match.
    for header, row in iter_rows(master_csv):
        if header_out is None:
            header_out = header
        abn = (row.get("ABN") or "").strip()
        if abn in matched_abns:
            continue
        d = domain_of(row.get("Charity_Website", ""))
        if d and d in by_domain:
            m = by_domain[d]
            matched.append({"abn": abn, "charity_legal_name": row.get("Charity_Legal_Name", ""),
                            "member_name": m["name"], "member_url": m["url"],
                            "match": "domain", "domain": d, "row": row})
            matched_abns.add(abn)
            unmatched.discard(m["name"])

    # Pass 2: fuzzy name match for remaining members.
    remaining = [m for m in members if m["name"] in unmatched]
    if remaining:
        best = {m["name"]: (0.0, None) for m in remaining}
        for header, row in iter_rows(master_csv):
            abn = (row.get("ABN") or "").strip()
            if abn in matched_abns:
                continue
            legal = row.get("Charity_Legal_Name", "")
            others = row.get("Other_Organisation_Names", "")
            cands = [legal]
            if others:
                cands.extend(o.strip() for o in re.split(r"[;,]", others) if o.strip())
            for m in remaining:
                for c in cands:
                    s = _name_overlap(m["name"], c)
                    if s > best[m["name"]][0]:
                        best[m["name"]] = (s, (abn, row, c))
        for mname, (score, payload) in best.items():
            if payload is None or score < threshold:
                continue
            abn, row, matched_name = payload
            if abn in matched_abns:
                continue
            member = next(m for m in members if m["name"] == mname)
            matched.append({"abn": abn,
                            "charity_legal_name": row.get("Charity_Legal_Name", ""),
                            "member_name": mname, "member_url": member["url"],
                            "match": f"name({score:.2f}->{matched_name})",
                            "domain": member["domain"], "row": row})
            matched_abns.add(abn)
            unmatched.discard(mname)

    # Emit subset CSV
    out_csv = slice_dir / "charities.csv"
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header_out)
        w.writeheader()
        for m in matched:
            w.writerow(m["row"])

    matched_names = {m["member_name"] for m in matched}
    (slice_dir / "members_matched.json").write_text(json.dumps({
        "matched": [{k: v for k, v in m.items() if k != "row"} for m in matched],
        "unmatched_members": sorted(unmatched),
        "member_count": len(members),
        "matched_count": len(matched),
    }, indent=2, sort_keys=True))

    print(f"[{mf.id}] members={len(members)} "
          f"matched_members={len(matched_names)}/{len(members)} "
          f"charity_rows={len(matched)}")
    return len(matched)


# ---------------- 'theme' slice: criteria filter ----------------

def _haversine_km(lat1, lon1, lat2, lon2):
    from math import asin, cos, radians, sin, sqrt
    R = 6371.0088
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * R * asin(sqrt(a))


def _resolve_postcode_set(criteria: dict, centroids_path: Path) -> set | None:
    """Return a set of postcodes matching either `postcodes` list or
    `postcode_radius: {center: '4825', km: 200}`. None = no postcode filter."""
    pcs = criteria.get("postcodes")
    radius = criteria.get("postcode_radius")
    if not pcs and not radius:
        return None
    out = set(pcs or [])
    if radius:
        centroids = json.loads(centroids_path.read_text())
        center = str(radius.get("center", "")).strip()
        km = float(radius.get("km", 0))
        if center in centroids and km > 0:
            lat0, lon0 = centroids[center]
            for pc, (lat, lon) in centroids.items():
                if _haversine_km(lat0, lon0, lat, lon) <= km:
                    out.add(pc)
    return out


def _row_meets_theme(row: dict, criteria: dict, pc_set: set | None) -> bool:
    st = criteria.get("state")
    if st and (row.get("State") or "").strip().upper() != st.upper():
        return False
    for b in criteria.get("beneficiaries", []) or []:
        if not is_y(row.get(b)):
            return False
    for p in criteria.get("purposes", []) or []:
        if not is_y(row.get(p)):
            return False
    ops = (criteria.get("operations") or "").lower()
    if ops in {"australia_only", "au_only", "aus_only"}:
        if not is_australia_only(row):
            return False
    elif ops == "overseas":
        if is_australia_only(row):
            return False
    if pc_set is not None:
        pc = (row.get("Postcode") or "").strip()
        if pc not in pc_set:
            return False
    return True


def _run_theme(slice_dir: Path, mf: Manifest, master_csv: Path) -> int:
    criteria = mf.criteria or {}
    centroids_path = master_csv.parent / "postcode_centroids.json"
    pc_set = _resolve_postcode_set(criteria, centroids_path)
    rows = []
    header_out = None
    for header, row in iter_rows(master_csv):
        if header_out is None:
            header_out = header
        if _row_meets_theme(row, criteria, pc_set):
            rows.append(row)

    out_csv = slice_dir / "charities.csv"
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header_out)
        w.writeheader()
        for row in rows:
            w.writerow(row)

    members = [{
        "abn": (row.get("ABN") or "").strip(),
        "name": (row.get("Charity_Legal_Name") or "").strip(),
        "website": (row.get("Charity_Website") or "").strip(),
        "town": (row.get("Town_City") or "").strip(),
        "postcode": (row.get("Postcode") or "").strip(),
        "size": (row.get("Charity_Size") or "").strip(),
    } for row in rows]

    (slice_dir / "theme_summary.json").write_text(json.dumps({
        "theme": mf.label,
        "criteria": criteria,
        "count": len(rows),
        "members": sorted(members, key=lambda m: m["name"].lower()),
    }, indent=2, sort_keys=True))

    print(f"[{mf.id}] theme={mf.label} rows={len(rows)}")
    return len(rows)


# ---------------- orchestration ----------------

def build_slice(slice_dir: Path, master_csv: Path, run_build: bool = True) -> int:
    mf = load_manifest(slice_dir)
    if mf.kind == "org":
        n = _run_match(slice_dir, mf, master_csv)
    else:
        n = _run_theme(slice_dir, mf, master_csv)

    if run_build:
        build_py = slice_dir.parent / "build.py"
        res = subprocess.run([sys.executable, str(build_py)], cwd=slice_dir)
        if res.returncode != 0:
            raise RuntimeError(f"build.py failed for {mf.id}")
    return n


def validate_slice(slice_dir: Path) -> list[str]:
    """Light post-build sanity checks. Returns list of problems (empty = ok)."""
    problems = []
    for f in ("slice.json", "charities.csv", "data.json",
              "rows.json.gzdata", "history.json",
              "index.html", "analysis.html", "discover.html", "extras.html"):
        p = slice_dir / f
        if not p.exists() or p.stat().st_size == 0:
            problems.append(f"missing or empty: {f}")
    try:
        d = json.loads((slice_dir / "data.json").read_text())
        if d.get("total", 0) == 0:
            problems.append("data.json has total=0")
    except Exception as e:
        problems.append(f"data.json unreadable: {e}")
    return problems
