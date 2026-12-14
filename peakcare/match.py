#!/usr/bin/env python3
"""Match PeakCare member list against ACNC master charity register.

Matching strategy (in priority order per member):
  1. Domain match: compare normalised domain of the member's website URL
     against the Charity_Website column. Tolerates http/https and www.
  2. Fuzzy name match: normalise both sides (lowercase, drop punctuation, drop
     common suffixes like ltd/inc/pty/ltd/corporation), require token overlap.

Writes:
  - peakcare/members_matched.json  : {name, url, abn, charity_legal_name, match}
  - peakcare/charities.csv         : CSV subset with same header as the master,
                                     containing only matched rows.
"""
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
MASTER_CSV = ROOT / "charities.csv"
MEMBERS_JSON = Path(__file__).resolve().parent / "members.json"
OUT_MATCHED = Path(__file__).resolve().parent / "members_matched.json"
OUT_CSV = Path(__file__).resolve().parent / "charities.csv"


def domain(url: str) -> str:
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
    if host.startswith("www."):
        host = host[4:]
    return host


STOPWORDS = {
    "the", "and", "of", "pty", "ltd", "limited", "inc", "incorporated",
    "corporation", "association", "society", "foundation", "services",
    "service", "company", "group", "australia", "aust", "co", "qld",
    "queensland", "qld.",
}


def toks(name: str) -> set:
    s = name.lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    parts = [p for p in s.split() if p and p not in STOPWORDS]
    return set(parts)


def name_overlap(a: str, b: str) -> float:
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return 0.0
    common = ta & tb
    if not common:
        return 0.0
    return len(common) / min(len(ta), len(tb))


def load_members():
    data = json.loads(MEMBERS_JSON.read_text())
    out = []
    for m in data["members"]:
        name = m["name"]
        url = m.get("url", "") or ""
        # Facebook pages aren't charity sites — skip URL match for those.
        if "facebook.com" in url:
            url = ""
        out.append({"name": name, "url": url, "domain": domain(url)})
    return out


def iter_rows():
    with open(MASTER_CSV, encoding="utf-8-sig", errors="replace") as f:
        r = csv.DictReader(f)
        header = r.fieldnames
        for row in r:
            yield header, row


def main():
    members = load_members()
    by_domain = {m["domain"]: m for m in members if m["domain"]}
    unmatched_members = {m["name"] for m in members}

    matched = []
    matched_abns = set()
    header_out = None
    # Pass 1: domain match.
    for header, row in iter_rows():
        if header_out is None:
            header_out = header
        abn = row.get("ABN", "").strip()
        if abn in matched_abns:
            continue
        site = row.get("Charity_Website", "")
        d = domain(site)
        if d and d in by_domain:
            m = by_domain[d]
            matched.append({"abn": abn, "charity_legal_name": row.get("Charity_Legal_Name", ""),
                            "member_name": m["name"], "member_url": m["url"],
                            "match": "domain", "domain": d, "row": row})
            matched_abns.add(abn)
            unmatched_members.discard(m["name"])

    # Pass 2: name fuzzy match for remaining members.
    remaining_members = [m for m in members if m["name"] in unmatched_members]
    if remaining_members:
        best = {m["name"]: (0.0, None) for m in remaining_members}
        for header, row in iter_rows():
            abn = row.get("ABN", "").strip()
            if abn in matched_abns:
                continue
            legal = row.get("Charity_Legal_Name", "")
            others = row.get("Other_Organisation_Names", "")
            candidates = [legal]
            if others:
                for o in re.split(r"[;,]", others):
                    o = o.strip()
                    if o:
                        candidates.append(o)
            for m in remaining_members:
                for c in candidates:
                    score = name_overlap(m["name"], c)
                    if score > best[m["name"]][0]:
                        best[m["name"]] = (score, (abn, row, c))
        NAME_THRESHOLD = 0.65
        for mname, (score, payload) in best.items():
            if payload is None or score < NAME_THRESHOLD:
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
            unmatched_members.discard(mname)

    # Write matched CSV subset.
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header_out)
        w.writeheader()
        for m in matched:
            w.writerow(m["row"])

    # Write matched metadata (without full CSV row).
    OUT_MATCHED.write_text(json.dumps({
        "matched": [{k: v for k, v in m.items() if k != "row"} for m in matched],
        "unmatched_members": sorted(unmatched_members),
        "member_count": len(members),
        "matched_count": len(matched),
    }, indent=2, sort_keys=True))

    matched_member_names = {m["member_name"] for m in matched}
    print(f"members total: {len(members)}")
    print(f"matched members: {len(matched_member_names)} / {len(members)} "
          f"({len(matched_member_names)/len(members)*100:.1f}%)")
    print(f"matched charity rows: {len(matched)} (some members map to >1 ACNC entity)")
    print(f"unmatched members: {len(unmatched_members)}")
    for m in sorted(unmatched_members):
        print(f"  - {m}")
    print(f"wrote {OUT_CSV}")
    print(f"wrote {OUT_MATCHED}")


if __name__ == "__main__":
    sys.exit(main())
