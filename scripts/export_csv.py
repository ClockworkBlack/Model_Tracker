"""Rebuild data/*.csv and the rankings table in README.md from AI_Model_Tracker.xlsx.

Run from the repository root after saving the workbook in Excel or LibreOffice:
    pip install openpyxl
    python scripts/export_csv.py
"""
import csv
import datetime
import re
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "AI_Model_Tracker.xlsx"

# file name: (tab, header row, columns to leave out because they are workings)
TABLES = {
    "language_model_scores": ("All Models data", 1, {"Sort value", "Order", "Pick key", "Lookup key"}),
    "specialist_models": ("Specialist data", 1, {"Sort value", "Order", "Pick key", "Local pick order"}),
    "open_models": ("Models", 1, {"On my computer", "System RAM with your GPU (GB)"}),
    "computers": ("Rigs", 5, None),
    "speeds": ("Speed", 1, set()),
    "test_methods": ("Methodology", 1, set()),
    "sources": ("Sources", 1, set()),
}
RIG_COLUMNS = ["Rig", "GPU or chip", "How many", "RAM, or unified memory (GB)", "RAM type", "System", "App", "Why it is listed"]


def clean(value):
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, float):
        return f"{value:.10g}"
    return str(value)


def read(book, tab, header_row, skip):
    # Use a cell's full link where it has one, so sources.csv holds real addresses.
    rows = ([c.hyperlink.target if c.hyperlink and c.hyperlink.target else c.value for c in row]
            for row in book[tab].iter_rows(min_row=header_row))
    header = [clean(h) for h in next(rows)]
    keep = [i for i, h in enumerate(header) if h and (h in RIG_COLUMNS if skip is None else h not in skip)]
    names = [header[i] for i in keep]
    out = []
    for row in rows:
        if row[0] in (None, ""):
            continue
        # Skip the "My rig" rows: they are each person's own computer, not part of the list.
        if skip is None and (str(row[0]).startswith("My rig") or not row[header.index("GPU or chip")]):
            continue
        out.append([clean(row[i]) for i in keep])
    return names, out


def best(rows, task_col, task, access):
    for row in sorted((r for r in rows if r[task_col] == task and r["Access"] == access and r["Rank"].isdigit()),
                      key=lambda r: int(r["Rank"])):
        return f'{row["Model"]} ({row["Score"]}, no. {row["Rank"]})'
    return "No score found"


def ranking_table(language, specialist):
    lines = ["| Task | Best closed model | Best open model |", "| --- | --- | --- |"]
    for rows, col in ((language, "Scenario"), (specialist, "Type")):
        for task in dict.fromkeys(r[col] for r in rows):
            name = "Coding specialists (SWE-bench Pro)" if col == "Type" and task == "Coding" else task
            lines.append(f"| {name} | {best(rows, col, task, 'Closed')} | {best(rows, col, task, 'Open')} |")
    return "\n".join(lines)


def main():
    book = load_workbook(BOOK, data_only=True)
    tables = {}
    for name, (tab, header_row, skip) in TABLES.items():
        header, rows = read(book, tab, header_row, skip)
        tables[name] = [dict(zip(header, r)) for r in rows]
        with open(ROOT / "data" / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows([header] + rows)
        print(f"data/{name}.csv: {len(rows)} rows")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    table = ranking_table(tables["language_model_scores"], tables["specialist_models"])
    text = re.sub(r"(<!-- rankings:start -->\n).*?(<!-- rankings:end -->)", lambda m: m[1] + table + "\n" + m[2], text, flags=re.S)
    readme.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
