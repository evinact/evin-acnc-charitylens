#!/usr/bin/env python3
"""Filter ACNC master register to QLD Homelessness charities.

Criteria:
  - State == QLD
  - Beneficiary 'People_at_risk_of_homelessness' flag set (Y)
  - Purpose 'Advancing_social_or_public_welfare' flag set (Y)

Writes:
  - charities.csv            : CSV subset with same header as the master.
  - theme_summary.json       : {theme, criteria, count, members: [{abn, name, website}]}
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
MASTER_CSV = ROOT / "charities.csv"
OUT_CSV = HERE / "charities.csv"
OUT_SUMMARY = HERE / "theme_summary.json"

THEME = "Homelessness"
CRITERIA = {
    "State": "QLD",
    "People_at_risk_of_homelessness": "Y",
    "Advancing_social_or_public_welfare": "Y",
    "Operations_Scope": "Australia only",  # no non-AUS country in Operating_Countries
}


def is_y(v):
    return v and v.strip().upper() in ("Y", "YES", "TRUE", "1")


def is_australia_only(row):
    oc = (row.get("Operating_Countries") or "").strip()
    if not oc:
        return True
    codes = {c.strip().upper() for c in oc.replace(";", ",").split(",") if c.strip()}
    codes.discard("AUS")
    return not codes


def matches(row):
    if (row.get("State") or "").strip().upper() != CRITERIA["State"]:
        return False
    if not is_australia_only(row):
        return False
    return (is_y(row.get("People_at_risk_of_homelessness")) and
            is_y(row.get("Advancing_social_or_public_welfare")))


def main():
    with open(MASTER_CSV, encoding="utf-8-sig", errors="replace") as f:
        r = csv.DictReader(f)
        header = r.fieldnames
        matched = [row for row in r if matches(row)]

    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        for row in matched:
            w.writerow(row)

    members = [{
        "abn": row.get("ABN", "").strip(),
        "name": row.get("Charity_Legal_Name", "").strip(),
        "website": row.get("Charity_Website", "").strip(),
        "town": row.get("Town_City", "").strip(),
        "postcode": row.get("Postcode", "").strip(),
        "size": row.get("Charity_Size", "").strip(),
    } for row in matched]

    OUT_SUMMARY.write_text(json.dumps({
        "theme": THEME,
        "criteria": CRITERIA,
        "criteria_description": "Queensland charities serving beneficiary group 'People at risk of homelessness' AND advancing social or public welfare",
        "count": len(matched),
        "members": sorted(members, key=lambda m: m["name"].lower()),
    }, indent=2, sort_keys=True))

    print(f"{THEME}: {len(matched)} charities")
    print(f"wrote {OUT_CSV}")
    print(f"wrote {OUT_SUMMARY}")


if __name__ == "__main__":
    main()
