"""python -m tracker_crawl.sync LIVE.xlsx OUT_DIR : what to copy from this repository's workbook into a live copy of it.

LIVE.xlsx is a fresh export of the live copy. Writes OUT_DIR/zz_sync.xlsx (one "zz ..." tab per data tab that changed) and
OUT_DIR/batches.json (lists of copy steps, small enough to send one list at a time). Only rows the crawler owns are copied:
rows that cite S117 to S121, and rows that are new. A row that differs in any other way is reported and left alone, because
a person may have changed it. If the live copy's rows no longer line up with this workbook, nothing is copied for that tab."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as L

REPO = Path(__file__).resolve().parent.parent.parent
OWN = re.compile(r"\bS(117|118|119|120|121)\b")
# tab: first data row, columns that identify a row, column holding the source, blocks of columns to copy
TABS = {
    "All Models data": (2, (1, 2), 14, [(1, 4), (7, 18)]),
    "Models": (2, (1,), 22, [(1, 1), (3, 5), (8, 14), (19, 22)]),
    "Hardware": (8, (1,), None, [(1, 11)]),
    "Model Grid": (3, (1,), None, [(1, 1)]),
    "Sources": (2, (1,), 1, [(1, 5)]),
    "About": (2, (), None, [(1, 1)]),
}


def text(v):
    v = getattr(v, "text", v)
    if isinstance(v, str):
        v = v.replace("'", "").strip() if v.startswith("=") else v.strip()
    return round(v, 6) if isinstance(v, float) else (None if v == "" else v)


def compare(live, repo, force: int = 0):
    """-> {tab: [(first row, last row)]}, rows added per tab, notes for a person"""
    runs, added, notes = {}, {}, []
    for tab, (first, ids, src, blocks) in TABS.items():
        a, b = live[tab], repo[tab]
        cols = [c for lo, hi in blocks for c in range(lo, hi + 1)]
        if tab == "About":
            if text(a.cell(2, 1).value) != text(b.cell(2, 1).value):
                runs[tab] = [(2, 2)]
            continue

        def end(ws):
            return max((i for i in range(first, ws.max_row + 1) if text(ws.cell(i, 1).value) is not None), default=first - 1)
        la, lb = end(a), end(b)
        who = lambda ws, i: tuple(text(ws.cell(i, c).value) for c in ids)  # noqa: E731
        off = next((i for i in range(first, la + 1) if i > lb or who(a, i) != who(b, i)), None)
        if off:
            notes.append(f"{tab}: row {off} is {who(a, off)} in the live copy but {who(b, off) if off <= lb else 'missing'} here, so this tab was left alone.")
            continue
        change = list(range(la + 1, lb + 1))
        added[tab] = (la, lb)
        for i in range(first, la + 1):
            diff = [c for c in cols if text(a.cell(i, c).value) != text(b.cell(i, c).value)]
            if diff and src and OWN.search(str(b.cell(i, src).value)):
                change.append(i)
            elif diff:
                notes.append(f"{tab} row {i} {who(a, i)}: {[(a.cell(i, c).value, b.cell(i, c).value) for c in diff][:3]} differs and isn't the crawler's, so it was left alone.")
        change = sorted(set(change) | set(range(max(first, la - force + 1), la + 1)))
        for i in change:
            r = runs.setdefault(tab, [])
            if r and i == r[-1][1] + 1:
                r[-1] = (r[-1][0], i)
            else:
                r.append((i, i))
    return runs, added, notes


def steps(runs, added, cells: int = 4500, per: int = 60):
    batches, now, size = [], [], 0

    def put(edit, n):
        nonlocal now, size
        if now and (size + n > cells or len(now) >= per):
            batches.append(now)
            now, size = [], 0
        now.append(edit)
        size += n
    if "Models" in runs:                             # the calculated columns come from the live copy's own last row
        la, lb = added["Models"]
        for i in range(la + 1, lb + 1):
            put({"kind": "copyCells", "sheet": "Models", "range": f"A{la}:V{la}", "toSheet": "Models", "toTopLeft": f"A{i}"}, 22)
    for tab, rr in runs.items():
        for lo, hi in rr:
            for s in range(lo, hi + 1, 300):
                e = min(hi, s + 299)
                for c1, c2 in TABS[tab][3]:
                    put({"kind": "copyCells", "sheet": f"zz {tab}", "range": f"{L(c1)}{s}:{L(c2)}{e}", "toSheet": tab,
                         "toTopLeft": f"{L(c1)}{s}"}, (e - s + 1) * (c2 - c1 + 1))
    if now:
        batches.append(now)
    return batches


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--force-last=")), 0)
    live, out = load_workbook(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    repo = load_workbook(REPO / "AI_Model_Tracker.xlsx")
    runs, added, notes = compare(live, repo, force)
    batches = steps(runs, added)
    for tab in list(repo.sheetnames):
        if tab not in runs:
            del repo[tab]
    for ws in repo:
        keep = {c for lo, hi in TABS[ws.title][3] for c in range(lo, hi + 1)}
        for row in ws.iter_rows():
            for c in row:
                if c.column not in keep or (ws.title != "Hardware" and isinstance(c.value, str) and c.value.startswith("=")):
                    c.value = None
        ws.title, ws.sheet_state = f"zz {ws.title}", "visible"
        ws.conditional_formatting = type(ws.conditional_formatting)()
        ws.data_validations.dataValidation = []
    for n in list(repo.defined_names):
        del repo.defined_names[n]
    if runs:
        repo.save(out / "zz_sync.xlsx")
    (out / "batches.json").write_text("\n".join(json.dumps(b) for b in batches))
    print("rows to copy:", {t: sum(h - l + 1 for l, h in r) for t, r in runs.items()} or "none, the live copy is up to date")
    print("batches:", len(batches), "| temporary tabs:", [f"zz {t}" for t in runs])
    print("\n".join(["left alone:", *notes]) if notes else "nothing was left alone")


if __name__ == "__main__":
    main()
