#!/usr/bin/env python3
"""Cross-check a WIN dispatcher spreadsheet against the app's own data.

Usage:
    python3 tools/policy_sheet_audit.py SHEET.xlsx [--capacity PATH] [--md OUT.md]

Reports discrepancies only (read-only; never edits the policy):
  1. Volunteer counts per county: the sheet's C & T / W.C. / RVS C & T columns
     vs Monday's counts in docs/data/county_capacity.json ("total", all
     availability). The sheet's C & T column counts ALL C&T volunteers (RVS
     ones included) = Monday ct_no_rvs + ct_rvs; RVS C & T = ct_rvs;
     W.C. = courier. A county absent from county_capacity.json has zero
     volunteers in Monday. Monday is the system of record; a mismatch usually
     means the hand-kept sheet (or the local capacity file) is out of date.
  2. Counties marked "No Vol." (0) in the sheet that Monday says HAVE
     volunteers, and vice versa.
  3. Counties in the sheet but not in policy.json / county_capacity.json, and
     policy counties missing from the sheet.
  4. Facility phone numbers written in the sheet that differ from
     docs/data/facilities.json / rehabbers.json (website / Monday sourced,
     more reliable than the hand-entered sheet).

Volunteer names/phones are never printed: only facility-like entries are
phone-checked.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
COLS = [("C&T", ("ct_no_rvs", "ct_rvs")), ("W.C.", ("courier",)), ("RVS C&T", ("ct_rvs",))]
PHONE_RE = re.compile(r"\(?(\d{3})\)?[\s.-]*(\d{3})[\s.-]*(\d{4})")
ORG_WORDS = re.compile(r"wildlife|center|centre|rescue|rehab|pgc|game commission|acct|ridge|"
                       r"recovery|friends|cats|tri-state|samarit|creek|hands", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def num(v):
    if v is None or str(v).strip() == "":
        return 0
    try:
        return int(float(v))
    except ValueError:
        return None


def read_sheet(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    counties, lines = {}, []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            cells = list(row) + [None] * 6
            first = str(cells[0] or "").strip()
            text = " ".join(str(c).strip() for c in cells if c is not None and str(c).strip())
            if text:
                lines.append((ws.title, text))
            if not first or first.lower() == "county" or first.lower().startswith("area"):
                continue
            nums = [num(cells[i]) for i in range(1, 5)]
            if any(n is None for n in nums):
                continue  # an instruction row, not a county row
            counties[first] = {"area": ws.title, "no_vol": cells[1] is not None and num(cells[1]) == 0,
                               "C&T": nums[1], "W.C.": nums[2], "RVS C&T": nums[3]}
    return counties, lines


def facility_index():
    idx = {}
    for f in json.load(open(DATA / "facilities.json")):
        idx[norm(f["name"])] = (f["name"], re.sub(r"\D", "", str(f.get("phone") or "")))
    for alias, canon in json.load(open(DATA / "facility_name_map.json")).items():
        if norm(canon) in idx:
            idx.setdefault(norm(alias), idx[norm(canon)])
    for r in json.load(open(DATA / "rehabbers.json")):
        idx.setdefault(norm(r.get("rehab_name")), (r.get("rehab_name"), re.sub(r"\D", "", str(r.get("phone") or ""))))
    return idx


def match_facility(label, idx):
    n = norm(label)
    if not n:
        return None
    if n in idx:
        return idx[n]
    # Loose match: one name contains the other (e.g. "Raven Ridge" vs
    # "Raven Ridge Wildlife Center"). Require 6+ chars to avoid noise.
    hits = [v for k, v in idx.items() if len(k) >= 6 and (k in n or n in k)]
    return hits[0] if len(hits) == 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("--capacity", default=str(DATA / "county_capacity.json"))
    ap.add_argument("--md", help="also write the report to this Markdown file")
    a = ap.parse_args()

    sheet, lines = read_sheet(a.sheet)
    cap_doc = json.load(open(a.capacity))
    cap = cap_doc.get("counties", {})
    policy = json.load(open(DATA / "policy.json"))["counties"]
    out = [f"# Spreadsheet audit: {Path(a.sheet).name}",
           f"Monday counts from county_capacity.json generated_at {cap_doc.get('generated_at', '?')}", ""]

    # 1 + 2. counts
    rows = []
    def mon(m, keys):
        return sum((m.get(k) or {}).get("total", 0) for k in keys)

    for c in sorted(sheet):
        s, m = sheet[c], cap.get(c) or {}
        diffs = [(lab, s[lab], mon(m, keys)) for lab, keys in COLS if s[lab] != mon(m, keys)]
        mon_total = mon(m, ("ct_no_rvs", "ct_rvs", "courier"))
        sheet_total = s["C&T"] + s["W.C."]
        flag = ""
        if s["no_vol"] and mon_total:
            flag = "sheet says NO volunteers, Monday has some"
        elif sheet_total and not mon_total:
            flag = "Monday has NO volunteers in this county"
        if diffs or flag:
            rows.append((s["area"], c, ", ".join(f"{l}: sheet {sv} / Monday {mv}" for l, sv, mv in diffs), flag))
    out.append("## 1. Volunteer counts: sheet vs Monday")
    out.append("Sheet C&T = all C&T (Monday ct_no_rvs + ct_rvs); RVS C&T = ct_rvs; W.C. = courier. Monday totals include unavailable volunteers.")
    if rows:
        out += ["", "| Area | County | Differences | Note |", "|---|---|---|---|"]
        out += [f"| {r[0]} | {r[1]} | {r[2] or '-'} | {r[3]} |" for r in rows]
    else:
        out.append("\nNo differences.")

    # 3. county coverage
    out += ["", "## 2. County coverage"]
    miss = []
    for c in sorted(sheet):
        if c not in policy:
            miss.append(f"- **{c}** ({sheet[c]['area']}) is in the sheet but not in policy.json")
    for c in sorted(policy):
        if c not in sheet:
            miss.append(f"- **{c}** is in policy.json but has no row in the sheet")
    out += miss or ["No differences."]

    # 4. facility phones
    idx = facility_index()
    seen, ph = set(), []
    for area, text in lines:
        for m in PHONE_RE.finditer(text):
            before = text[:m.start()]
            label = re.split(r"[:;,|]|\bto\b|\bor\b|\(", before)[-1].strip(" -")
            if not ORG_WORDS.search(label):
                continue  # likely a volunteer: never report
            digits = "".join(m.groups())
            fac = match_facility(label, idx)
            if fac and fac[1] and fac[1] != digits and (label, digits) not in seen:
                seen.add((label, digits))
                ph.append(f"| {area} | {label} | {digits[:3]}-{digits[3:6]}-{digits[6:]} | "
                          f"{fac[1][:3]}-{fac[1][3:6]}-{fac[1][6:]} ({fac[0]}) |")
    out += ["", "## 3. Facility phones: sheet vs facilities/rehabbers data",
            "The app data comes from the PAWR website / Monday and is more reliable; the sheet is likely wrong."]
    out += (["", "| Area | Sheet label | Sheet phone | App phone (facility) |", "|---|---|---|---|"] + ph) if ph else ["\nNo differences."]

    report = "\n".join(out) + "\n"
    print(report)
    if a.md:
        Path(a.md).write_text(report)


if __name__ == "__main__":
    sys.exit(main())
