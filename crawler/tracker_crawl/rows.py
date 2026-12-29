"""Turns crawled records into rows in the workbook's exact format, and refuses anything that doesn't fit.

Nothing is guessed. A record that can't be matched, checked or fully filled in becomes a line in the review list with
the reason, and never reaches the workbook."""
from __future__ import annotations

import collections
import datetime as dt
import math
import re

from .names import key


def read_date(iso: str) -> str:
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b %Y}"


class Schema:
    def __init__(self, spec: dict):
        self.tabs = spec

    def check_headings(self, tab: str, found: list) -> None:
        want = [c["name"] for c in self.tabs[tab]["columns"]]
        if list(found[: len(want)]) != want or any(found[len(want):]):
            raise SystemExit(f"The {tab} tab's headings have changed, so nothing was written.\n  expected {want}\n  found    {list(found)}")

    def problems(self, tab: str, row: dict) -> list[str]:
        out, cols = [], {c["name"]: c for c in self.tabs[tab]["columns"]}
        for name in row:
            if name not in cols:
                out.append(f"{name} is not a column of {tab}")
            elif cols[name]["type"] == "formula":
                out.append(f"{name} is calculated and can't be written")
        for name, c in cols.items():
            v = row.get(name)
            if v is None or v == "":
                if c.get("required"):
                    out.append(f"{name} is missing")
                continue
            if c["type"] == "number":
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    out.append(f"{name} is not a number")
            elif c["type"] == "date":
                if not isinstance(v, dt.datetime):
                    out.append(f"{name} is not a date")
            elif c["type"] == "text":
                if not isinstance(v, str):
                    out.append(f"{name} is not text")
                elif v[0] in "=+-@" or re.search(r"[\x00-\x1f]", v):
                    out.append(f"{name} holds characters that aren't allowed")
                elif len(v) > c.get("max", 400):
                    out.append(f"{name} is too long")
                elif c.get("one_of") and v not in c["one_of"]:
                    out.append(f"{name} must be one of {c['one_of']}")
                elif c.get("pattern") and not re.fullmatch(c["pattern"], v):
                    out.append(f"{name} has the wrong form")
        return out


class Makers:
    def __init__(self, spec: dict):
        self.region = {name: m.get("region") for name, m in spec.items()}
        self.index = {key(o): name for name, m in spec.items() for o in [name, *m.get("also", [])]}

    def find(self, raw: str) -> str | None:
        return next((self.index[key(p)] for p in re.split(r"[,;/]", str(raw or "")) if key(p) in self.index), None)


def licence(tag: str, name: str) -> tuple[str, str]:
    known = {"apache-2.0": "Apache 2.0", "mit": "MIT"}
    if tag in known:
        return known[tag], "Permissive"
    if "openmdw-1.1" in (tag.lower(), (name or "").lower()):       # worded as the workbook already words it
        return "OpenMDW-1.1", "Allowed; rights end if you sue over patent or copyright claims about the model."
    label = re.sub(r"\s+", " ", (name or "").strip())[:80]
    if label and re.fullmatch(r"[\w .,()+-]+", label):
        return f"{label} (custom)", "Read the licence file before commercial use"
    return "Not verified", "Not verified"


def context(n) -> str | None:
    if not n:
        return None
    n = int(n)
    return f"{n / 1048576:.3g}M" if n % 1048576 == 0 else f"{round(n / 1e6, 1):g}M" if n >= 950_000 else f"{round(n / (1024 if n % 1024 == 0 else 1000))}K"


def where_it_runs(gb: float) -> str:
    return "Laptop or one GPU" if gb <= 32 else "Workstation" if gb <= 128 else "Server"


TAIL = re.compile(r"(?:\d+(?:\.\d+)?[bt](?:a\d+(?:\.\d+)?b)?|e\d+b|it|instruct|chat|preview)+")


def resembles(k: str, index: dict) -> str | None:
    """A listed model that this name looks like a version of: the same name with a size, a format or more added."""
    for t, name in index.items():
        if len(t) >= 6 and k != t:
            if len(t) >= 8 and k.startswith(t):
                return name                    # a listed name with something added
            if (k.startswith(t) and TAIL.fullmatch(k[len(t):])) or (t.startswith(k) and TAIL.fullmatch(t[len(k):])):
                return name
    return None


def size_of(f: dict, w: dict) -> tuple[float | None, float | None]:
    """Total and active parameters in billions: from the name, then the release notes, then the weights page."""
    name = f["name"].replace("-", " ")
    named = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)(B|T)\b", name, re.I)
    total = (float(named[1]) * (1000 if named[2].upper() == "T" else 1) if named else None) \
        or (f["params"] / 1e9 if f.get("params") else None) or (w["params"] / 1e9 if w.get("params") else None)
    active = re.search(r"\bA(\d+(?:\.\d+)?)B\b", name)
    return (round(total, 1) if total else None,
            float(active[1]) if active else round(f["active"] / 1e9, 1) if f.get("active") else None)


class Plan:
    """What one crawl would change."""

    def __init__(self):
        self.updates: list[dict] = []      # {row, values, was, now}
        self.scores: list[dict] = []       # new rows for All Models data
        self.models: list[dict] = []       # new rows for Models
        self.hardware: list[dict] = []     # new rows for Hardware
        self.grid: list[str] = []          # new names for Model Grid
        self.same = 0
        self.review: list[dict] = []
        self.releases: list[dict] = []

    def refuse(self, what: str, model: str, value, reason: str, url: str = ""):
        self.review.append({"What": what, "Model": model, "Value": value, "Why it was not added": reason, "Source": url})


def build(records: list[dict], book, feeds: dict, schema: Schema, names, makers: Makers, weights=None,
          watch: dict | None = None, today: str | None = None) -> Plan:
    plan, since, watch = Plan(), feeds["released_since"], watch or {}
    scores = [r for r in records if r["kind"] == "ai_score"]
    releases = [r for r in records if r["kind"] == "ai_release"]

    # ---- what is known about each release, by name
    facts: dict[str, dict] = {}
    order = {"Epoch AI": 0, "Hugging Face": 2}              # Epoch's dates first, a page's creation date last
    listed = {p.lower(): n for p, n in (watch.get("tracked") or {}).items()}
    by_page: dict[str, str] = {}
    for r in sorted(releases, key=lambda r: order.get(r["meta"].get("date_basis"), 1)):
        m = r["meta"]
        k, page = key(names.find(m["name"]) or m["name"]), str(m.get("hf") or "").lower()
        if m.get("watch"):                                   # the same page under another name is the same model
            k = key(listed[page]) if page in listed else by_page.get(page, k)
        elif page:
            by_page.setdefault(page, k)
        f = facts.setdefault(k, {"name": m["name"], "access": set(), "urls": []})
        if (m.get("watch") or {}).get("named"):
            f["name"] = m["name"]
        for field in ("maker", "released", "params", "active", "hf", "context", "modalities", "date_basis", "watch"):
            if m.get(field) and not f.get(field):
                f[field] = m[field]
        if m.get("access"):
            f["access"].add(m["access"])
        f["urls"].append(r["url"])

    # ---- best result per task and model
    best: dict[tuple, dict] = {}
    for r in scores:
        m, feed = r["meta"], feeds["feeds"][r["meta"]["feed"]]
        v, (lo, hi) = m.get("score"), feed["range"]
        if not isinstance(v, (int, float)) or not lo <= v <= hi:
            plan.refuse(feed["scenario"], m["name"], v, f"score is outside {lo} to {hi}", r["url"])
            continue
        why = next((w for n, w in (feed.get("skip") or {}).items() if key(n) == key(m["name"])), None)
        if why:
            plan.refuse(feed["scenario"], m["name"], v, why, r["url"])
            continue
        k = (m["feed"], key(names.find(m["name"]) or m["name"]))
        sign = 1 if feed["better"] == "Higher" else -1
        if k not in best or sign * v > sign * best[k]["meta"]["score"]:
            best[k] = r
    tests = collections.Counter(k for feed, k in best if not feeds["feeds"][feed].get("open_under_b"))

    # ---- models that aren't in the tracker yet
    new: dict[str, dict] = {}
    for k, n in sorted(tests.items()):
        if names.index.get(k):
            continue
        f = facts.get(k)
        shown = f["name"] if f else next(r["meta"]["name"] for (fd, kk), r in best.items() if kk == k)
        url = next(r["url"] for (fd, kk), r in best.items() if kk == k)
        no = lambda why: plan.refuse("New model", shown, f"{n} test{'s' if n != 1 else ''}", why, url)  # noqa: E731,B023
        if not f:
            stamp = re.search(r"20\d\d-?\d\d-?\d\d", shown)
            if n >= feeds["min_tests_for_new_model"] and not (stamp and stamp[0].replace("-", "") < since.replace("-", "")):
                no("no release date found under this exact name")
            continue
        if f["released"] < since:
            continue                                   # older than the tracker covers: nothing to review
        if f.get("watch") and n < feeds["min_tests_for_new_model"]:
            continue                                   # judged below, by the rules for new pages
        maker = makers.find(f.get("maker"))
        access = set(f["access"]) | {r["meta"]["access"] for (fd, kk), r in best.items() if kk == k and r["meta"].get("access")}
        if n < feeds["min_tests_for_new_model"]:
            no(f"only on {n} of the tracked tests")
        elif not maker:
            no(f"maker {f.get('maker')!r} is not in makers.yaml")
        elif len(access) != 1:
            no("sources disagree on whether it is open" if access else "open or closed is not stated")
        else:
            item = {"name": f["name"], "maker": maker, "released": dt.datetime.fromisoformat(f["released"]),
                    "access": access.pop(), "facts": f}
            if item["access"] == "Open":
                w = weights(f["hf"]) if weights and f.get("hf") else {}
                params, active = size_of(f, w)
                if not w:
                    no("open, but no page for its weights was found")
                    continue
                if not params:
                    no("open, but its size is not stated")
                    continue
                item["params"], item["active"], item["weights"] = params, active, w
            new[k] = item

    # ---- open models found on a watched maker's Hugging Face page, tested or not
    if watch:
        day = dt.date.fromisoformat(today) if today else dt.datetime.now(dt.timezone.utc).date()
        cutoff = max(since, (day - dt.timedelta(days=int(watch["days"]))).isoformat())
        found = []
        for k, f in sorted(facts.items()):
            wm = f.get("watch")
            if not wm or names.index.get(k) or k in new or tests.get(k, 0) >= feeds["min_tests_for_new_model"] \
                    or f["released"] < cutoff:
                continue
            page, picked = f["hf"], wm.get("named")

            def say(why, name=f["name"], page=page):
                plan.refuse("New on Hugging Face", name, page, why, f"https://huggingface.co/{page}")

            if not picked and (
                    wm.get("pipeline") not in watch["auto"]                      # other kinds wait for a person to name them
                    or wm.get("downloads", 0) < watch["min_downloads"]             # too new or too little used to tell yet
                    or set(wm.get("tags") or []) & set(watch.get("skip_tags") or [])
                    or any(re.search(p, page.split("/")[1]) for p in watch.get("skip_names") or [])):
                continue
            maker = makers.find(f.get("maker"))
            access = set(f["access"]) | {r["meta"]["access"] for (fd, kk), r in best.items() if kk == k and r["meta"].get("access")}
            twin = None if picked else resembles(k, names.index)
            if not maker:
                say(f"maker {f.get('maker')!r} is not in makers.yaml")
                continue
            if access != {"Open"}:
                say("sources disagree on whether it is open")
                continue
            if twin:
                say(f"looks like a version of {twin}, which is already listed; name its page in watch.yaml to add it, or put it under tracked")
                continue
            w = weights(page) if weights else {}
            params, active = size_of(f, w)
            if not w:
                say("its weights page could not be read")
            elif not params:
                say("its size is not stated; give total_b for its page in watch.yaml")
            elif not w.get("licence"):
                say("no licence is stated on its page")
            elif params >= watch["min_params_b"]:
                found.append((k, say, {"name": f["name"], "maker": maker, "released": dt.datetime.fromisoformat(f["released"]),
                                       "access": "Open", "facts": f, "params": params, "active": active, "weights": w,
                                       "untested": not tests.get(k)}))
        if len(found) > int(watch["max_new_per_run"]):
            for _k, say, _item in found:
                say(f"{len(found)} new models in one run is over the limit of {watch['max_new_per_run']}, so none were added")
        else:
            new.update({k: item for k, _say, item in found})

    # ---- rows for new open models
    for item in new.values():
        if item["access"] != "Open":
            continue
        w, f = item["weights"], item["facts"]
        gb = math.ceil(w["gguf_4bit"] * 1.05) if w.get("gguf_4bit") else None
        lic, use = licence(w.get("licence", ""), w.get("licence_name", ""))
        approx = gb or round(item["params"] * 0.65)
        kinds = [x for x in ("text", "image", "video", "audio") if x in (f.get("modalities") or [])]
        if not kinds and (f.get("watch") or {}).get("pipeline") == "text-generation":
            kinds = ["text"]
        basis = {"Epoch AI": "Date from Epoch AI.", "Hugging Face": "Date its weights page was created on Hugging Face."}
        seen_on = "S121, S117" if any("openrouter" in u for u in f["urls"]) or not f.get("watch") else "S121"
        note = "Added by the crawler from Hugging Face. No scores on the tracked tests yet." if item.get("untested") else "Added by the crawler."
        model = {"Model": item["name"], "Developer": item["maker"], "Released": item["released"], "Weights": "Downloadable",
                 "Total params (B)": item["params"], "Active params (B)": item["active"], "Licence": lic, "Commercial use": use,
                 "Context window": context(f.get("context")), "Modalities": ", ".join(kinds).capitalize() or None,
                 "Runs on": where_it_runs(approx), "Region": makers.region.get(item["maker"]),
                 "Date note": basis.get(f.get("date_basis"), "Date first listed on OpenRouter."),
                 "Notes": f"{note} Weights: huggingface.co/{w['repo']}", "Sources": seen_on}
        hard = {"Model": item["name"], "VRAM to run fully on GPU, 4-bit (GB)": gb, "Total params (B)": item["params"],
                "Basis of 4-bit figure": "File size + 5%" if gb else "Estimated from size",
                "Source": f"huggingface.co/{w.get('gguf_page', 'unsloth/x').split('/')[0]}" if gb else None}
        bad = schema.problems("Models", model) + schema.problems("Hardware", hard)
        if bad:
            plan.refuse("New model", item["name"], "", "; ".join(bad), f["urls"][0])
            item["refused"] = True
            continue
        plan.models.append(model)
        plan.hardware.append(hard)
    new = {k: v for k, v in new.items() if not v.get("refused")}

    # ---- scores
    sizes = {**book.sizes, **{v["name"]: v["params"] for v in new.values() if v["access"] == "Open"}}
    for (feed_id, k), r in sorted(best.items(), key=lambda t: (t[0][0], t[0][1])):
        feed, m = feeds["feeds"][feed_id], r["meta"]
        name = names.index.get(k)
        item = None if name else new.get(k)
        if not name and not item:
            continue                                   # already explained above, or older than the tracker covers
        shown = name or item["name"]
        info = book.models.get(shown) if name else {"Access": item["access"], "Developer": item["maker"], "Released": item["released"]}
        if not info and facts.get(k) and makers.find(facts[k].get("maker")) and len(facts[k]["access"]) == 1:
            info = {"Access": next(iter(facts[k]["access"])), "Developer": makers.find(facts[k]["maker"]),
                    "Released": dt.datetime.fromisoformat(facts[k]["released"])}
        if not info:
            plan.refuse(feed["scenario"], shown, m["score"], "the tracker has no maker and release date for this model", r["url"])
            continue
        limit = feed.get("open_under_b")
        if limit and (info["Access"] != "Open" or not sizes.get(shown) or sizes[shown] >= limit):
            continue
        value = round(m["score"], feed["decimals"])
        value = int(value) if feed["decimals"] == 0 else value
        old = book.scores.get((feed["scenario"], shown))
        put = {"Score": value, "Variant": m.get("setting") or None, "Measured by": feed["measured_by"],
               "Date read": read_date(m["read"]), "Source": feed["source"]}
        if old:
            if abs(old["Score"] - m["score"]) <= 0.5 * 10 ** -feed["decimals"] + 1e-9:
                plan.same += 1
                continue
            if abs(old["Score"] - m["score"]) > feed["max_change"]:
                plan.refuse(feed["scenario"], shown, value, f"moved a lot from {old['Score']}, so check it by hand", r["url"])
                continue
            if not put["Variant"]:
                del put["Variant"]                     # the source doesn't say, so keep what is there
            bad = [b for b in schema.problems("All Models data", {**old["values"], **put}) if not b.startswith("Released")]
            if bad:
                plan.refuse(feed["scenario"], shown, value, "; ".join(bad), r["url"])
                continue
            plan.updates.append({"row": old["row"], "values": put, "scenario": feed["scenario"], "model": shown,
                                 "was": old["Score"], "now": value})
            continue
        row = {"Scenario": feed["scenario"], "Model": shown, "Access": info["Access"], **put, "Developer": info["Developer"],
               "Released": info["Released"], "Benchmark": feed["benchmark"], "Better": feed["better"], "Unit": feed["unit"]}
        bad = schema.problems("All Models data", row)
        if bad:
            plan.refuse(feed["scenario"], shown, value, "; ".join(bad), r["url"])
        else:
            plan.scores.append(row)
    used = {r["Model"] for r in plan.scores}
    plan.grid = sorted(n for n in used if n not in book.grid)

    # ---- every release seen, whether or not it was added
    added = set(new)
    for k, f in facts.items():
        if f.get("released", "") >= since:
            state = "Already in the tracker" if names.index.get(k) else "Added" if k in added else "Not added"
            plan.releases.append({"Released": f["released"], "Model": names.index.get(k) or f["name"],
                                  "Maker": makers.find(f.get("maker")) or str(f.get("maker") or ""),
                                  "Open or closed": "/".join(sorted(f["access"])), "Parameters (B)": round(f["params"] / 1e9, 1) if f.get("params") else "",
                                  "Weights": f"https://huggingface.co/{f['hf']}" if f.get("hf") else "", "Tests found": tests.get(k, 0),
                                  "In the tracker?": state})
    plan.releases.sort(key=lambda r: (r["Released"], r["Model"]), reverse=True)
    plan.review.sort(key=lambda r: (r["What"], str(r["Model"])))
    return plan


def fit(plan: Plan, book, schema: Schema) -> None:
    """Hold back whatever a full tab has no room for, so one full tab never stops the updates. Best scores go in first."""
    room = schema.tabs["Models"]["last_row"] - 1 - len(book.sizes)
    if len(plan.models) > max(0, room):
        out = {m["Model"] for m in sorted(plan.models, key=lambda m: m["Released"], reverse=True)[max(0, room):]}
        for m in out:
            plan.refuse("New model", m, "", "the Models tab is full; make room for more rows")
        plan.models = [m for m in plan.models if m["Model"] not in out]
        plan.hardware = [m for m in plan.hardware if m["Model"] not in out]
        plan.scores = [r for r in plan.scores if r["Model"] not in out]
    counts = collections.Counter(task for task, _ in book.scores)
    left = schema.tabs["All Models data"]["last_row"] - max(v["row"] for v in book.scores.values())
    grid, kept = len(set(book.grid)), []
    names = set(book.grid)
    for r in sorted(plan.scores, key=lambda r: r["Score"] if r["Better"] == "Higher" else -r["Score"], reverse=True):
        if counts[r["Scenario"]] >= 120 or left <= 0 or (r["Model"] not in names and grid >= 200):
            plan.refuse(r["Scenario"], r["Model"], r["Score"], "this task already lists as many models as its page can show")
            continue
        counts[r["Scenario"]] += 1
        left -= 1
        grid += r["Model"] not in names
        names.add(r["Model"])
        kept.append(id(r))
    plan.scores = [r for r in plan.scores if id(r) in set(kept)]
    used = {r["Model"] for r in plan.scores}
    plan.grid = [n for n in plan.grid if n in used]
