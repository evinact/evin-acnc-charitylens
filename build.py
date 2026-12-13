#!/usr/bin/env python3
"""Precompute ACNC charity register analytics:
  - data.json         : aggregate stats + single-dim facets (for overview charts)
  - rows.json         : compact row-level data for client-side N-dim filtering
  - rows.json.gzdata  : gzipped copy for faster static hosting
  - history.json      : append-only time series of register snapshots
"""
import csv
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

CSV_PATH = "charities.csv"

PURPOSE_COLS = [
    "Preventing_or_relieving_suffering_of_animals",
    "Advancing_Culture",
    "Advancing_Education",
    "Advancing_Health",
    "Promote_or_oppose_a_change_to_law__government_poll_or_prac",
    "Advancing_natual_environment",
    "Promoting_or_protecting_human_rights",
    "Purposes_beneficial_to_ther_general_public_and_other_analogous",
    "Promoting_reconciliation__mutual_respect_and_tolerance",
    "Advancing_Religion",
    "Advancing_social_or_public_welfare",
    "Advancing_security_or_safety_of_Australia_or_Australian_public",
]

PURPOSE_LABELS = {
    "Preventing_or_relieving_suffering_of_animals": "Animal welfare",
    "Advancing_Culture": "Culture",
    "Advancing_Education": "Education",
    "Advancing_Health": "Health",
    "Promote_or_oppose_a_change_to_law__government_poll_or_prac": "Law/policy change",
    "Advancing_natual_environment": "Environment",
    "Promoting_or_protecting_human_rights": "Human rights",
    "Purposes_beneficial_to_ther_general_public_and_other_analogous": "Public benefit (other)",
    "Promoting_reconciliation__mutual_respect_and_tolerance": "Reconciliation",
    "Advancing_Religion": "Religion",
    "Advancing_social_or_public_welfare": "Social welfare",
    "Advancing_security_or_safety_of_Australia_or_Australian_public": "Security/safety",
}

BENEFICIARY_COLS = [
    "Aboriginal_or_TSI", "Adults", "Aged_Persons", "Children",
    "Communities_Overseas", "Early_Childhood", "Ethnic_Groups", "Families",
    "Females", "Financially_Disadvantaged", "LGBTIQA+",
    "General_Community_in_Australia", "Males",
    "Migrants_Refugees_or_Asylum_Seekers", "Other_Beneficiaries",
    "Other_Charities", "People_at_risk_of_homelessness",
    "People_with_Chronic_Illness", "People_with_Disabilities",
    "Pre_Post_Release_Offenders", "Rural_Regional_Remote_Communities",
    "Unemployed_Person", "Veterans_or_their_families", "Victims_of_crime",
    "Victims_of_Disasters", "Youth", "animals", "environment",
    "other_gender_identities",
]

BENEFICIARY_LABELS = {
    "Aboriginal_or_TSI": "Aboriginal/TSI",
    "Adults": "Adults",
    "Aged_Persons": "Aged persons",
    "Children": "Children",
    "Communities_Overseas": "Overseas communities",
    "Early_Childhood": "Early childhood",
    "Ethnic_Groups": "Ethnic groups",
    "Families": "Families",
    "Females": "Females",
    "Financially_Disadvantaged": "Financially disadvantaged",
    "LGBTIQA+": "LGBTIQA+",
    "General_Community_in_Australia": "General community (Aus)",
    "Males": "Males",
    "Migrants_Refugees_or_Asylum_Seekers": "Migrants/refugees",
    "Other_Beneficiaries": "Other beneficiaries",
    "Other_Charities": "Other charities",
    "People_at_risk_of_homelessness": "At risk of homelessness",
    "People_with_Chronic_Illness": "Chronic illness",
    "People_with_Disabilities": "Disabilities",
    "Pre_Post_Release_Offenders": "Pre/post-release offenders",
    "Rural_Regional_Remote_Communities": "Rural/regional/remote",
    "Unemployed_Person": "Unemployed",
    "Veterans_or_their_families": "Veterans/families",
    "Victims_of_crime": "Victims of crime",
    "Victims_of_Disasters": "Victims of disasters",
    "Youth": "Youth",
    "animals": "Animals",
    "environment": "Environment",
    "other_gender_identities": "Other gender identities",
}

STATES_ALL = ["ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"]
REF_YEAR = datetime.now(timezone.utc).year
STATE_VALUES = STATES_ALL + ["Other/Unknown"]
OPERATES_COLS = {s: f"Operates_in_{s}" for s in STATES_ALL}
SIZE_ORDER = ["Small", "Medium", "Large", "Extra Large", "Unknown"]


def is_y(v):
    return v and v.strip().upper() in ("Y", "YES", "TRUE", "1")


def parse_year(datestr):
    if not datestr:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(datestr.strip(), fmt).year
        except ValueError:
            pass
    m = re.search(r"(19|20)\d{2}", datestr)
    return int(m.group(0)) if m else None


def new_facet():
    return {
        "count": 0,
        "size": Counter(),
        "state": Counter(),
        "purpose": Counter(),
        "beneficiary": Counter(),
        "town": Counter(),
        "postcode": Counter(),
        "operates": Counter(),
        "pbi": 0,
        "hpc": 0,
        "has_website": 0,
        "overseas": 0,
        "rp_sum": 0,
        "rp_n": 0,
    }


def record(facet, rd):
    facet["count"] += 1
    if rd["size"]:
        facet["size"][rd["size"]] += 1
    if rd["state"]:
        facet["state"][rd["state"]] += 1
    for p in rd["purposes"]:
        facet["purpose"][PURPOSE_LABELS[p]] += 1
    for b in rd["beneficiaries"]:
        facet["beneficiary"][BENEFICIARY_LABELS[b]] += 1
    if rd["town"]:
        facet["town"][rd["town"]] += 1
    if rd["postcode"]:
        facet["postcode"][rd["postcode"]] += 1
    for s in rd["operates"]:
        facet["operates"][s] += 1
    if rd["pbi"]: facet["pbi"] += 1
    if rd["hpc"]: facet["hpc"] += 1
    if rd["website"]: facet["has_website"] += 1
    if rd["overseas"]: facet["overseas"] += 1
    if rd["rp"] is not None:
        facet["rp_sum"] += rd["rp"]
        facet["rp_n"] += 1


def finalize(facet, top_n=20):
    return {
        "count": facet["count"],
        "size": dict(facet["size"]),
        "state": dict(facet["state"]),
        "purpose": dict(facet["purpose"]),
        "beneficiary": dict(facet["beneficiary"]),
        "top_towns": facet["town"].most_common(top_n),
        "top_postcodes": facet["postcode"].most_common(top_n),
        "operates": dict(facet["operates"]),
        "pbi": facet["pbi"],
        "hpc": facet["hpc"],
        "has_website": facet["has_website"],
        "overseas": facet["overseas"],
        "rp_mean": round(facet["rp_sum"] / facet["rp_n"], 2) if facet["rp_n"] else None,
    }


def main():
    facets = {
        "state": defaultdict(new_facet),
        "size": defaultdict(new_facet),
        "purpose": defaultdict(new_facet),
        "beneficiary": defaultdict(new_facet),
        "town": defaultdict(new_facet),
        "postcode": defaultdict(new_facet),
    }

    reg_year = Counter()
    est_year = Counter()
    reg_year_state = defaultdict(lambda: Counter())
    est_year_state = defaultdict(lambda: Counter())
    pc_by_size = defaultdict(lambda: Counter())  # size label -> postcode -> count
    overseas_country_counts = Counter()  # ISO3 -> count (incl. AUS)
    country_cooc = defaultdict(lambda: Counter())  # ISO3 pair -> count
    purpose_cooc = defaultdict(lambda: Counter())
    operates_cooc = defaultdict(lambda: Counter())
    beneficiary_cooc = defaultdict(lambda: Counter())
    multistate_hist = Counter()
    responsible_persons_total = []
    rp_distribution = Counter()
    endorsement_combo = Counter()  # 'none' | 'pbi_only' | 'hpc_only' | 'both'
    endorsement_combo_by_state = defaultdict(lambda: Counter())
    age_distribution = Counter()   # years since establishment
    state_age_values = defaultdict(list)
    total = 0
    totals_facet = new_facet()

    # Row-level, dict-encoded output
    town_idx = {}
    pc_idx = {}
    rows = []

    def tid(t):
        if not t: return -1
        i = town_idx.get(t)
        if i is None:
            i = len(town_idx); town_idx[t] = i
        return i

    def pid(p):
        if not p: return -1
        i = pc_idx.get(p)
        if i is None:
            i = len(pc_idx); pc_idx[p] = i
        return i

    purpose_labels_ordered = [PURPOSE_LABELS[p] for p in PURPOSE_COLS]
    beneficiary_labels_ordered = [BENEFICIARY_LABELS[b] for b in BENEFICIARY_COLS]

    with open(CSV_PATH, encoding="utf-8-sig", errors="replace") as f:
        r = csv.DictReader(f)
        for row in r:
            total += 1
            raw_st = (row.get("State") or "").strip().upper()
            state = raw_st if raw_st in STATES_ALL else "Other/Unknown"
            size = (row.get("Charity_Size") or "").strip() or "Unknown"
            town = (row.get("Town_City") or "").strip().title()
            pc_raw = (row.get("Postcode") or "").strip()
            postcode = pc_raw if pc_raw.isdigit() else ""
            purposes = [p for p in PURPOSE_COLS if is_y(row.get(p))]
            beneficiaries = [b for b in BENEFICIARY_COLS if is_y(row.get(b))]
            operates = [s for s in STATES_ALL if is_y(row.get(OPERATES_COLS[s]))]
            pbi = is_y(row.get("PBI"))
            hpc = is_y(row.get("HPC"))
            website = (row.get("Charity_Website") or "").strip()
            op_countries_raw = (row.get("Operating_Countries") or "").strip()
            overseas = bool(op_countries_raw)
            if op_countries_raw:
                codes = []
                for code in op_countries_raw.replace(";", ",").split(","):
                    code = code.strip().upper()
                    if len(code) == 3 and code.isalpha():
                        overseas_country_counts[code] += 1
                        codes.append(code)
                codes = sorted(set(codes))
                for i, a in enumerate(codes):
                    for b in codes[i + 1:]:
                        country_cooc[a][b] += 1
            rp_raw = (row.get("Number_of_Responsible_Persons") or "").strip()
            rp = int(rp_raw) if rp_raw.isdigit() and 0 < int(rp_raw) < 500 else None
            name = (row.get("Charity_Legal_Name") or "").strip()
            abn = (row.get("ABN") or "").strip()

            rd = {
                "state": state, "size": size, "town": town, "postcode": postcode,
                "purposes": purposes, "beneficiaries": beneficiaries,
                "operates": operates, "pbi": pbi, "hpc": hpc,
                "website": bool(website), "overseas": overseas, "rp": rp,
            }

            record(totals_facet, rd)
            record(facets["state"][state], rd)
            record(facets["size"][size], rd)
            for p in purposes:
                record(facets["purpose"][PURPOSE_LABELS[p]], rd)
            for b in beneficiaries:
                record(facets["beneficiary"][BENEFICIARY_LABELS[b]], rd)
            if town:
                record(facets["town"][town], rd)
            if postcode:
                record(facets["postcode"][postcode], rd)
                pc_by_size[size][postcode] += 1

            y = parse_year(row.get("Registration_Date"))
            if y and 1990 <= y <= 2025:
                reg_year[y] += 1
                reg_year_state[y][state] += 1
            ye = parse_year(row.get("Date_Organisation_Established"))
            if ye and 1900 <= ye <= 2025:
                est_year[ye] += 1
                est_year_state[ye][state] += 1

            for i, p in enumerate(purposes):
                for q in purposes[i + 1:]:
                    a, b = sorted([PURPOSE_LABELS[p], PURPOSE_LABELS[q]])
                    purpose_cooc[a][b] += 1
            for i, s in enumerate(operates):
                for t in operates[i + 1:]:
                    a, b = sorted([s, t])
                    operates_cooc[a][b] += 1
            for i, b1 in enumerate(beneficiaries):
                for b2 in beneficiaries[i + 1:]:
                    a, b = sorted([BENEFICIARY_LABELS[b1], BENEFICIARY_LABELS[b2]])
                    beneficiary_cooc[a][b] += 1
            multistate_hist[len(operates)] += 1
            if rp is not None:
                responsible_persons_total.append(rp)
                rp_distribution[rp] += 1

            combo = ('both' if pbi and hpc else
                     'pbi_only' if pbi else
                     'hpc_only' if hpc else 'none')
            endorsement_combo[combo] += 1
            endorsement_combo_by_state[state][combo] += 1

            if ye and 1900 <= ye <= 2030:
                age = REF_YEAR - ye
                if 0 <= age <= 200:
                    age_distribution[age] += 1
                    state_age_values[state].append(age)

            # Row-level encode
            state_i = STATE_VALUES.index(state)
            size_i = SIZE_ORDER.index(size) if size in SIZE_ORDER else SIZE_ORDER.index("Unknown")
            purpose_mask = 0
            for i, p in enumerate(PURPOSE_COLS):
                if p in purposes: purpose_mask |= (1 << i)
            ben_mask = 0
            for i, b in enumerate(BENEFICIARY_COLS):
                if b in beneficiaries: ben_mask |= (1 << i)
            ops_mask = 0
            for i, s in enumerate(STATES_ALL):
                if s in operates: ops_mask |= (1 << i)
            flags = 0
            if pbi: flags |= 1
            if hpc: flags |= 2
            if website: flags |= 4
            if overseas: flags |= 8
            reg_y = parse_year(row.get("Registration_Date")) or 0
            est_y = parse_year(row.get("Date_Organisation_Established")) or 0
            if est_y and not (1800 <= est_y <= 2030):
                est_y = 0
            rows.append([
                abn, name, state_i, size_i, tid(town), pid(postcode),
                purpose_mask, ben_mask, ops_mask, flags, rp if rp is not None else 0,
                website or "", reg_y, est_y,
            ])

    # Top-N for facet rows
    town_counts = Counter({k: v["count"] for k, v in facets["town"].items()})
    postcode_counts = Counter({k: v["count"] for k, v in facets["postcode"].items()})
    top_towns_keys = [k for k, _ in town_counts.most_common(50)]
    top_pc_keys = [k for k, _ in postcode_counts.most_common(50)]

    purpose_keys_sorted = sorted(
        PURPOSE_COLS, key=lambda p: -facets["purpose"][PURPOSE_LABELS[p]]["count"]
    )
    purpose_labels_sorted = [PURPOSE_LABELS[p] for p in purpose_keys_sorted]
    purpose_matrix = []
    for a in purpose_labels_sorted:
        rowm = []
        for b in purpose_labels_sorted:
            if a == b:
                rowm.append(facets["purpose"][a]["count"])
            else:
                x, y = sorted([a, b])
                rowm.append(purpose_cooc[x][y])
        purpose_matrix.append(rowm)

    # Beneficiary co-occurrence matrix (sorted by total)
    ben_keys_sorted = sorted(
        BENEFICIARY_COLS,
        key=lambda b: -facets["beneficiary"][BENEFICIARY_LABELS[b]]["count"]
    )
    ben_labels_sorted = [BENEFICIARY_LABELS[b] for b in ben_keys_sorted]
    beneficiary_matrix = []
    for a in ben_labels_sorted:
        rowm = []
        for b in ben_labels_sorted:
            if a == b:
                rowm.append(facets["beneficiary"][a]["count"])
            else:
                x, y = sorted([a, b])
                rowm.append(beneficiary_cooc[x][y])
        beneficiary_matrix.append(rowm)

    operates_counts = {s: totals_facet["operates"][s] for s in STATES_ALL}
    op_states_sorted = sorted(STATES_ALL, key=lambda s: -operates_counts[s])
    operates_matrix = []
    for a in op_states_sorted:
        rowm = []
        for b in op_states_sorted:
            if a == b:
                rowm.append(operates_counts[a])
            else:
                x, y = sorted([a, b])
                rowm.append(operates_cooc[x][y])
        operates_matrix.append(rowm)

    def mean(xs): return sum(xs) / len(xs) if xs else 0
    def median(xs):
        if not xs: return 0
        s = sorted(xs); n = len(s)
        return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

    source_sha256 = ""
    if os.path.exists(CSV_PATH):
        h = hashlib.sha256()
        with open(CSV_PATH, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        source_sha256 = h.hexdigest()
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    data = {
        "meta": {
            "built_at": built_at,
            "source_sha256": source_sha256,
            "source_url": "https://data.gov.au/data/dataset/acnc-register",
        },
        "total": total,
        "overall": finalize(totals_facet),
        "registration_by_year": dict(sorted(reg_year.items())),
        "established_by_year": dict(sorted(est_year.items())),
        "registration_by_year_state": {
            str(y): dict(reg_year_state[y]) for y in sorted(reg_year_state)
        },
        "established_by_year_state": {
            str(y): dict(est_year_state[y]) for y in sorted(est_year_state)
        },
        "purpose_matrix": {"labels": purpose_labels_sorted, "matrix": purpose_matrix},
        "operates_matrix": {"labels": op_states_sorted, "matrix": operates_matrix},
        "beneficiary_matrix": {"labels": ben_labels_sorted, "matrix": beneficiary_matrix},
        "multistate_hist": dict(sorted(multistate_hist.items())),
        "postcode_by_size": {s: dict(pc_by_size[s]) for s in SIZE_ORDER if pc_by_size[s]},
        "overseas_country_counts": dict(overseas_country_counts),
        "country_cooc_matrix": (lambda: (
            lambda labels: {
                "labels": labels,
                "matrix": [
                    [
                        overseas_country_counts[labels[i]] if i == j else
                        (country_cooc[labels[i]][labels[j]] if labels[i] < labels[j]
                         else country_cooc[labels[j]][labels[i]])
                        for j in range(len(labels))
                    ]
                    for i in range(len(labels))
                ],
            }
        )([k for k, _ in sorted(
            [(k, v) for k, v in overseas_country_counts.items() if k != "AUS"],
            key=lambda x: -x[1])[:30]]))(),
        "responsible_persons": {
            "mean": round(mean(responsible_persons_total), 2),
            "median": median(responsible_persons_total),
        },
        "rp_distribution": dict(sorted(rp_distribution.items())),
        "endorsement_combo": dict(endorsement_combo),
        "endorsement_combo_by_state": {s: dict(c) for s, c in endorsement_combo_by_state.items()},
        "age_distribution": dict(sorted(age_distribution.items())),
        "age_median_by_state": {s: median(v) for s, v in state_age_values.items() if v},
        "age_ref_year": REF_YEAR,
        "facets": {
            "state": {k: finalize(v) for k, v in facets["state"].items()},
            "size": {k: finalize(v) for k, v in facets["size"].items()},
            "purpose": {k: finalize(v) for k, v in facets["purpose"].items()},
            "beneficiary": {k: finalize(v) for k, v in facets["beneficiary"].items()},
            "town": {k: finalize(facets["town"][k]) for k in top_towns_keys},
            "postcode": {k: finalize(facets["postcode"][k]) for k in top_pc_keys},
        },
        "size_order": SIZE_ORDER,
        "state_values": STATE_VALUES,
    }

    towns_list = [None] * len(town_idx)
    for k, i in town_idx.items(): towns_list[i] = k
    pc_list = [None] * len(pc_idx)
    for k, i in pc_idx.items(): pc_list[i] = k

    rows_out = {
        "schema": ["abn", "name", "state", "size", "town", "postcode",
                   "purposeMask", "benMask", "opsMask", "flags", "rp", "website",
                   "regYear", "estYear"],
        "states": STATE_VALUES,
        "sizes": SIZE_ORDER,
        "towns": towns_list,
        "postcodes": pc_list,
        "purposes": purpose_labels_ordered,
        "beneficiaries": beneficiary_labels_ordered,
        "operatingStates": STATES_ALL,
        "rows": rows,
    }

    # History: append-only snapshot. Only add entry if source_sha256 differs from
    # the most recent recorded hash (prevents cron duplicates when CSV unchanged).
    history_path = "history.json"
    history = {"entries": []}
    if os.path.exists(history_path):
        try:
            with open(history_path) as f:
                history = json.load(f)
        except (OSError, json.JSONDecodeError):
            history = {"entries": []}
    last = history["entries"][-1] if history["entries"] else None
    if not last or last.get("source_sha256") != source_sha256:
        o = data["overall"]
        history["entries"].append({
            "built_at": built_at,
            "source_sha256": source_sha256,
            "total": total,
            "state": o["state"],
            "size": o["size"],
            "pbi": o["pbi"],
            "hpc": o["hpc"],
            "has_website": o["has_website"],
            "overseas": o["overseas"],
            "purpose": o["purpose"],
        })
    with open(history_path, "w") as f:
        json.dump(history, f, indent=2, sort_keys=True)

    import gzip
    with open("data.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    rj = json.dumps(rows_out, separators=(",", ":"))
    with open("rows.json", "w") as f:
        f.write(rj)
    # Use .json.gzdata (non-.gz) so GitHub Pages / CDNs don't auto-set
    # Content-Encoding: gzip, which would cause double-decompression in the browser.
    with gzip.open("rows.json.gzdata", "wb", compresslevel=9) as f:
        f.write(rj.encode("utf-8"))
    print(f"wrote data.json ({total} rows summarised)")
    print(f"wrote rows.json ({len(rows)} rows, {len(towns_list)} towns, {len(pc_list)} postcodes)")


if __name__ == "__main__":
    main()
