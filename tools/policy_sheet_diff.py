#!/usr/bin/env python3
"""Show what changed between two versions of the WIN dispatcher spreadsheet.

Usage:
    python3 tools/policy_sheet_diff.py OLD.xlsx NEW.xlsx

Prints, per "Area" sheet, the rows that were added/removed/changed (one row
per spreadsheet line, empty cells dropped). Use the output as the checklist of
edits to make in docs/data/policy.json. Read-only: never writes anything.

NOTE: the spreadsheets contain volunteer names and personal phone numbers.
Keep them OUT of the repo (see docs/POLICY_UPDATE_PROCESS.md).
"""
import difflib
import sys

import openpyxl


def rows(ws):
    out = []
    for r in ws.iter_rows(values_only=True):
        cells = [str(v).strip() for v in r if v is not None and str(v).strip()]
        if cells:
            out.append(" | ".join(cells))
    return out


def main(old_path, new_path):
    old = openpyxl.load_workbook(old_path, data_only=True)
    new = openpyxl.load_workbook(new_path, data_only=True)
    for name in sorted(set(old.sheetnames) - set(new.sheetnames)):
        print(f"===== {name}: SHEET REMOVED")
    for name in new.sheetnames:
        if name not in old.sheetnames:
            print(f"===== {name}: NEW SHEET")
            print("\n".join("+" + r for r in rows(new[name])))
            continue
        diff = [l for l in difflib.unified_diff(rows(old[name]), rows(new[name]), lineterm="", n=0)
                if not l.startswith(("---", "+++"))]
        if diff:
            print(f"===== {name}")
            print("\n".join(diff))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
