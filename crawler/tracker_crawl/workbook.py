"""Reads the workbook, writes a plan into it, and refreshes the saved results of its formulas."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import zipfile
from copy import copy
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter

from .names import key


class Book:
    def __init__(self, path: Path, schema, feeds: dict):
        self.path, self.schema = Path(path), schema
        self.wb = load_workbook(path)
        vals = load_workbook(path, data_only=True)
        for tab, t in schema.tabs.items():
            schema.check_headings(tab, [c.value for c in self.wb[tab][t["header_row"]]])
        cols = [c["name"] for c in schema.tabs["All Models data"]["columns"]]
        self.scores, self.models, labels = {}, {}, {}
        for i, r in enumerate(vals["All Models data"].iter_rows(min_row=2, max_col=len(cols), values_only=True), 2):
            if not r[0]:
                continue
            d = dict(zip(cols, r))
            writable = {c["name"]: d[c["name"]] for c in schema.tabs["All Models data"]["columns"] if c["type"] != "formula"}
            self.scores[(d["Scenario"], d["Model"])] = {"row": i, "Score": d["Score"], "values": writable}
            labels.setdefault(d["Scenario"], (d["Benchmark"], d["Better"], d["Unit"]))
            if hasattr(d["Released"], "year"):
                self.models.setdefault(d["Model"], {k: d[k] for k in ("Access", "Developer", "Released")})
        for f in feeds["feeds"].values():            # the same test, spelled the same way, or nothing is written
            if labels.get(f["scenario"]) != (f["benchmark"], f["better"], f["unit"]):
                raise SystemExit(f"{f['scenario']}: the workbook uses {labels.get(f['scenario'])}, not the test in feeds.yaml.")
        self.sizes = {}
        for r in vals["Models"].iter_rows(min_row=2, max_col=10, values_only=True):
            if r[0]:
                self.sizes[r[0]] = r[7]
                if hasattr(r[3], "year"):
                    self.models.setdefault(r[0], {"Access": "Open", "Developer": r[2], "Released": r[3]})
        self.grid = [r[0] for r in vals["Model Grid"].iter_rows(min_row=3, max_col=1, values_only=True) if r[0]]
        self.tracked = list(dict.fromkeys([*self.models, *self.sizes, *self.grid]))

    def _append(self, tab: str, rows: list[dict]) -> None:
        if not rows:
            return
        t, ws = self.schema.tabs[tab], self.wb[tab]
        last = max(i for i in range(t["header_row"], ws.max_row + 1) if ws.cell(i, 1).value not in (None, ""))
        if last + len(rows) > t["last_row"]:
            raise SystemExit(f"{tab} is full: {len(rows)} more rows would pass row {t['last_row']}.")
        for n, row in enumerate(rows, 1):
            for c, col in enumerate(t["columns"], 1):
                cell, model = ws.cell(last + n, c), ws.cell(last, c)
                if col["type"] == "formula" or (tab == "Hardware" and c == 2 and row.get(col["name"]) is None):
                    src = model.value if isinstance(model.value, str) and model.value.startswith("=") else None
                    if src is None and tab == "Hardware" and c == 2:
                        cell.value = f'=IF(H{last + n}="","",ROUND(H{last + n}*$B$4,0))'
                    elif src and cell.value is None:
                        at = f"{get_column_letter(c)}"
                        cell.value = Translator(src, f"{at}{last}").translate_formula(f"{at}{last + n}")
                    elif cell.value is None:
                        raise SystemExit(f"{tab}: no formula to copy for {col['name']}")
                else:
                    cell.value = row.get(col["name"])
                cell._style = copy(model._style)

    def apply(self, plan, feeds: dict, read_on: str) -> None:
        ws = self.wb["All Models data"]
        at = {c["name"]: i for i, c in enumerate(self.schema.tabs["All Models data"]["columns"], 1)}
        for u in plan.updates:
            for name, v in u["values"].items():
                ws.cell(u["row"], at[name]).value = v
        self._append("All Models data", plan.scores)
        self._append("Models", plan.models)
        self._append("Hardware", plan.hardware)
        grid = self.wb["Model Grid"]
        if len(self.grid) + len(plan.grid) > 200:
            raise SystemExit("Model Grid is full (200 models).")
        for n, name in enumerate(plan.grid):
            grid.cell(3 + len(self.grid) + n, 1).value = name
        self._about(read_on)
        src = self.wb["Sources"]
        rows = {src.cell(i, 1).value: i for i in range(2, src.max_row + 1) if src.cell(i, 1).value}
        free = max(rows.values()) + 1
        for code, (who, what, url) in feeds["sources"].items():
            i = rows.get(code)
            if i is None:
                i, free = free, free + 1
            for c, v in enumerate((code, who, what, url.split("/")[2], f"Read {read_on}"), 1):
                src.cell(i, c).value = v
                src.cell(i, c)._style = copy(src.cell(2, c)._style)
            src.cell(i, 4).hyperlink = url

    def _about(self, read_on: str) -> None:
        data = self.wb["All Models data"]
        closed = {r[1] for r in data.iter_rows(min_row=2, max_col=3, values_only=True) if r[0] and r[2] == "Closed"}
        opened = sum(1 for r in self.wb["Models"].iter_rows(min_row=2, max_col=1, values_only=True) if r[0])
        c = self.wb["About"]["A2"]
        text = str(getattr(c.value, "text", c.value))
        text = re.sub(r"^Compiled [^.]*\.", f"Last checked {read_on}.", text)
        text = re.sub(r"^Last checked [^.]*\.", f"Last checked {read_on}.", text)
        text = re.sub(r"Covers \d+ open", f"Covers {opened} open", text)
        text = re.sub(r"(between [^,]*? and )\d+ \w+ \d+", rf"\g<1>{read_on}", text)
        c.value = re.sub(r"and \d+ closed models from the same (12 months|period)", f"and {len(closed)} closed models from the same period", text)

    def save(self, path: Path) -> None:
        self.wb.save(path)


def refresh(path: Path) -> None:
    """Work out every formula with LibreOffice and store the results in the file, so previews and readers that don't
    calculate still show numbers. The workbook's own cells, looks and dropdowns are left exactly as they are."""
    from lxml import etree

    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{tmp}/profile", "--calc", "--convert-to",
                        "xlsx:Calc MS Excel 2007 XML", "--outdir", f"{tmp}/out", str(path)], check=True, capture_output=True, timeout=900)
        done = load_workbook(Path(tmp) / "out" / Path(path).name, data_only=True)
    new = Path(str(path) + ".new")
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as zo:
        rels = {r.get("Id"): r.get("Target") for r in etree.fromstring(zi.read("xl/_rels/workbook.xml.rels"))}
        rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        tabs = {"xl/" + rels[s.get(rid)].lstrip("/").removeprefix("xl/"): s.get("name")
                for s in etree.fromstring(zi.read("xl/workbook.xml")).iter(ns + "sheet")}
        for item in zi.infolist():
            data = zi.read(item.filename)
            if item.filename in tabs:
                ws, root = done[tabs[item.filename]], etree.fromstring(data)
                for c in root.iter(ns + "c"):
                    f = c.find(ns + "f")
                    if f is None:
                        continue
                    v = c.find(ns + "v")
                    if v is None:
                        v = etree.SubElement(c, ns + "v")
                    val = ws[c.get("r")].value
                    c.attrib.pop("t", None)
                    if isinstance(val, bool):
                        c.set("t", "b"); v.text = str(int(val))
                    elif isinstance(val, (int, float)):
                        v.text = repr(val)
                    elif hasattr(val, "year"):
                        from openpyxl.utils.datetime import to_excel
                        v.text = repr(to_excel(val))
                    else:
                        c.set("t", "e" if isinstance(val, str) and re.fullmatch(r"#[A-Z/0!?]+", val) else "str"); v.text = val or ""
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            zo.writestr(item, data)
    shutil.move(new, path)


def verify(path: Path) -> list[str]:
    """Problems in the finished workbook; an empty list means it is safe to publish."""
    wb, out = load_workbook(path, data_only=True), []
    for ws in wb:
        out += [f"{ws.title}!{c.coordinate} shows {c.value}" for r in ws.iter_rows() for c in r
                if isinstance(c.value, str) and re.fullmatch(r"#(REF!|NAME\?|VALUE!|N/A|DIV/0!|NUM!|ERROR!)", c.value)]
    seen, by_task = set(), {}
    for r in wb["All Models data"].iter_rows(min_row=2, max_col=17, values_only=True):
        if not r[0]:
            continue
        if (r[0], key(r[1])) in seen:
            out.append(f"{r[1]} is listed twice for {r[0]}")
        seen.add((r[0], key(r[1])))
        by_task.setdefault((r[0], r[16]), []).append((r[3], r[4], r[1]))
    for (task, better), rows in by_task.items():
        if len(rows) > 120:
            out.append(f"{task} has {len(rows)} models; the page shows 120")
        for s, rank, name in rows:
            want = 1 + sum((o > s) if better == "Higher" else (o < s) for o, _, _ in rows)
            if rank != want:
                out.append(f"{task}: {name} is ranked {rank}, expected {want}")
    return out
