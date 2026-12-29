"""OpenCrawl adapters for the tracker's sources.

Each yields OpenCrawl records of two kinds, with the facts in `meta`:
  ai_score    feed, name, setting, score, maker, access, read (date)
  ai_release  name, maker, released, access, hf (weights page), context, modalities...
All requests go through OpenCrawl's fetcher, so robots.txt, spacing and back-off apply."""
from __future__ import annotations

import csv
import datetime as dt
import io
import os
import re
import sys
import types
import zipfile
from pathlib import Path

import yaml
from opencrawl.adapters import register
from opencrawl.store import Record

from .names import HOSTING, key, slug_name, split_setting

ARENA = "https://huggingface.co/api/datasets/lmarena-ai/leaderboard-dataset/parquet/{}/latest/0.parquet"
ARENA_PAGE = "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset"


def today() -> str:
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def _open(fetcher, url: str):
    r = fetcher.get(url)
    if r.status != 200:
        raise RuntimeError(f"{url}: HTTP {r.status}")
    return r


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def score(source, url, feed, name, setting, value, **more) -> Record:
    meta = {"record_id": f"{feed}|{name}|{setting}", "feed": feed, "name": name, "setting": setting, "score": value,
            "read": today(), **more}
    return Record(source, "ai_score", url, title=f"{name}: {feed} {value}", channel="api", meta=meta)


def release(source, url, name, **more) -> Record:
    return Record(source, "ai_release", url, title=name, channel="api", published=more.get("released"),
                  meta={"record_id": f"release|{name}", "name": name, **more})


# ------------------------------------------------------------------ OpenRouter
def openrouter(fetcher, src, client, *_):
    url = src["url"]
    for m in _open(fetcher, url).json().get("data", []):
        maker, _, name = str(m.get("name", "")).partition(": ")
        if not name:
            maker, name = str(m.get("id", "")).split("/")[0], maker
        extra = re.search(r"\(([^()]{1,40})\)\s*$", name)
        if extra and extra[1].lower() in HOSTING:      # the same model on another service tier
            continue
        if ":" in str(m.get("id", "")) or not m.get("created"):
            continue
        name, setting = split_setting(name)
        arch, price = m.get("architecture") or {}, m.get("pricing") or {}
        access = {True: "Open", False: "Closed"}.get(m.get("is_open_weight"), "")
        released = dt.datetime.fromtimestamp(m["created"], dt.timezone.utc).date().isoformat()
        yield release("openrouter", url, name, maker=maker, released=released, access=access,
                      hf=m.get("hugging_face_id") or "", context=m.get("context_length"),
                      modalities=arch.get("input_modalities") or [],
                      price_in=_num(price.get("prompt")), price_out=_num(price.get("completion")), date_basis="listing")
        aa = (m.get("benchmarks") or {}).get("artificial_analysis") or {}
        if aa.get("intelligence_index") is not None:
            # The other indices are only from the current version when the main index is filled in.
            yield score("openrouter", url, "aa_index", name, setting, _num(aa["intelligence_index"]), maker=maker, access=access)
            if aa.get("cyber_index") is not None:
                yield score("openrouter", url, "aa_cyber", name, setting, _num(aa["cyber_index"]), maker=maker, access=access)


# ------------------------------------------------------------------ Epoch AI
OPEN = re.compile(r"^Open weights", re.I)


def _epoch_access(text: str) -> str:
    if OPEN.match(text or ""):
        return "Open"
    return "Closed" if (text or "").split(" (")[0] in ("API access", "Hosted access", "Limited access") else ""


def _csv(data: bytes):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def epoch(fetcher, src, client, *_):
    url = "https://epoch.ai/data/eci_scores.csv"
    for r in _csv(_open(fetcher, url).content):
        name, setting = split_setting(r["Display name"])
        access = _epoch_access(r["Model accessibility"])
        yield release("epoch", url, name, maker=r["Organization"], released=r["date"][:10], access=access, date_basis="Epoch AI")
        for feed in ("epoch_eci", "epoch_eci_laptop"):
            yield score("epoch", url, feed, name, setting, _num(r["eci"]), maker=r["Organization"], access=access)
    url = "https://epoch.ai/data/all_ai_models.csv"
    since = src.get("since") or "2025-12-28"
    for r in _csv(_open(fetcher, url).content):
        if (r.get("Publication date") or "") < since or "Language" not in (r.get("Domain") or "") + (r.get("Task") or ""):
            continue
        name, _s = split_setting(r["Model"])
        yield release("epoch", url, name, maker=r["Organization"], released=r["Publication date"][:10],
                      access=_epoch_access(r["Model accessibility"]), params=_num(r["Parameters"]),
                      active=_num(r["Active parameters"]), licence_note=(r.get("Accessibility notes") or "")[:300],
                      date_basis="Epoch AI")
    url = "https://epoch.ai/data/benchmark_data.zip"
    with zipfile.ZipFile(io.BytesIO(_open(fetcher, url).content)) as z:
        for fname, col, feed in (("proofbench_external.csv", "Accuracy", "vals_proofbench"),
                                 ("simpleqa_verified.csv", "mean_score", "epoch_simpleqa_laptop")):
            if z.getinfo(fname).file_size > 50_000_000:
                raise ValueError(f"{fname} is unexpectedly large")
            for r in _csv(z.read(fname)):
                v = _num(r[col])
                if v is not None:
                    name, setting = slug_name(r["Model version"])
                    yield score("epoch", url, feed, name, setting, round(v * 100, 4), maker=r["Organization"], access="")


# ------------------------------------------------------------------ Arena
def arena(fetcher, src, client, *_):
    import pyarrow.parquet as pq

    for config, field, feed in (("text_style_control", "rating", "arena_text"), ("webdev", "rating", "arena_webdev"),
                                ("agent_capability", "index_score", "arena_agent")):
        table = pq.read_table(io.BytesIO(_open(fetcher, ARENA.format(config)).content))
        for r in table.to_pylist():
            if r["category"] != "overall":
                continue
            name, setting = split_setting(r["model_name"])
            yield score("arena", ARENA_PAGE, feed, name, setting, _num(r[field]), maker=r["organization"],
                        access="Closed" if r["license"] == "Proprietary" else "Open", read=str(r["leaderboard_publish_date"])[:10])


# ------------------------------------------------------------------ Hugging Face (asked for one model at a time)
def weights(fetcher, repo: str) -> dict:
    """Size, licence and 4-bit file size of one open model."""
    if not re.fullmatch(r"[\w.-]{1,96}/[\w.-]{1,96}", repo or ""):
        return {}
    api = "https://huggingface.co/api/models/"
    r = fetcher.get(api + repo)
    if r.status != 200:
        return {}
    d = r.json()
    tags, card = d.get("tags") or [], d.get("cardData") or {}
    st = d.get("safetensors") or {}
    kinds = st.get("parameters") or {}
    plain = sum(v for k, v in kinds.items() if k in ("BF16", "F16", "F32", "F64"))
    licence = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "")
    out = {"repo": d.get("id", repo), "created": (d.get("createdAt") or "")[:10], "licence": licence,
           "licence_name": card.get("license_name") or "", "pipeline": d.get("pipeline_tag") or "",
           # packed low-bit weights are counted several to a number, so a total is only trusted for plain formats
           "params": st.get("total") if st.get("total") and plain > 0.9 * st["total"] else None}
    for page in (f"unsloth/{repo.split('/')[1]}-GGUF", f"{repo}-GGUF"):
        g = fetcher.get(api + page, params={"blobs": "true"})
        if g.status != 200:
            continue
        builds: dict[str, float] = {}
        for f in g.json().get("siblings") or []:
            m = re.search(r"(?:^|/)(?!mtp-|dflash)[^/]*?((?:UD-)?Q4_K_(?:M|XL))(?:-\d{5}-of-\d{5})?\.gguf$", f.get("rfilename", ""))
            if m and "MTP/" not in f["rfilename"] and "mmproj" not in f["rfilename"]:
                builds[m[1]] = builds.get(m[1], 0) + (f.get("size") or 0) / 1e9
        size = builds.get("Q4_K_M") or builds.get("UD-Q4_K_M") or builds.get("UD-Q4_K_XL")
        if size and size > 0.2:
            out["gguf_4bit"], out["gguf_page"] = round(size, 1), page
            break
    return out


# ------------------------------------------------------------------ Hugging Face (new pages of watched makers)
PLAIN = r"BF16|F16|FP16|FP32|hf|safetensors"
PACKED = r"GGUF|MLX(?:-\w+)?|AWQ|GPTQ|EXL\d|ONNX|OpenVINO|NVFP4|MXFP[48]|FP[48]|INT[48]|[48]bit|QAT|\d+GB|Local"
FORMAT = re.compile(rf"[-_.](?:{PLAIN}|{PACKED})$", re.I)


def model_name(page_name: str) -> tuple[str, bool]:
    """'Dory2.0-4B-NVFP4-GGUF' -> ('Dory2.0-4B', True): the name without its file format, and whether it is a packed copy."""
    name, packed = page_name, False
    while True:
        m = FORMAT.search(name)
        if not m:
            return name, packed
        packed = packed or not re.fullmatch(PLAIN, m[0][1:], re.I)
        name = name[: m.start()]


def hf_watch(fetcher, src, client, *_):
    spec = yaml.safe_load((Path(os.environ["OPENCRAWL_ROOT"]) / "config" / "watch.yaml").read_text(encoding="utf-8"))
    since = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=int(spec["days"]))).isoformat()
    named = {p.lower(): v for p, v in (spec.get("names") or {}).items()}
    for org, maker in spec["orgs"].items():
        r = fetcher.get("https://huggingface.co/api/models",
                        params={"author": org, "sort": "createdAt", "direction": "-1", "limit": "60", "full": "true"})
        if r.status != 200:
            raise RuntimeError(f"Hugging Face list for {org}: HTTP {r.status}")
        families: dict[str, list[dict]] = {}
        listing = [m for m in r.json() if isinstance(m, dict)]
        every = {model_name(str(m.get("id", "/")).split("/", 1)[-1])[0].lower() for m in listing}
        for m in listing:
            page = str(m.get("id", ""))
            if not re.fullmatch(r"[\w.-]{1,96}/[\w.-]{1,96}", page) or str(m.get("createdAt", ""))[:10] < since:
                continue
            tags = [str(t) for t in m.get("tags") or []]
            name, packed = model_name(page.split("/", 1)[1])
            stage = any(name.lower() != o and re.match(re.escape(o) + r"[-_.]", name.lower()) for o in every)   # "X-SFT" beside "X"
            copy = packed or stage or "gguf" in tags or any(t.startswith(("base_model:quantized:", "base_model:adapter:", "base_model:merge:")) for t in tags)
            families.setdefault(key(name), []).append({"page": page, "name": name, "copy": copy, "tags": tags, "m": m})
        for family in families.values():
            # the page with the plain weights speaks for the family; a page a person named in watch.yaml may stand in
            pick = [x for x in family if not x["copy"]] or [x for x in family if x["page"].lower() in named]
            if not pick:
                continue
            x = min(pick, key=lambda x: (x["page"].lower() not in named, len(x["page"])))
            m, how = x["m"], named.get(x["page"].lower())
            how = {"name": how} if isinstance(how, str) else (how or {})
            yield release("huggingface", f"https://huggingface.co/{x['page']}", str(how.get("name") or x["name"]), maker=maker,
                          released=min(str(y["m"]["createdAt"])[:10] for y in family), access="Open", hf=x["page"],
                          date_basis="Hugging Face", params=(_num(how.get("total_b")) or 0) * 1e9 or None,
                          active=(_num(how.get("active_b")) or 0) * 1e9 or None,
                          watch={"pipeline": m.get("pipeline_tag") or "", "named": bool(how),
                                 "downloads": sum(int(y["m"].get("downloads") or 0) for y in family),
                                 "tags": [t for t in x["tags"] if ":" not in t][:40]})


for _name, _fn in (("openrouter", openrouter), ("epoch", epoch), ("arena", arena), ("huggingface", hf_watch)):
    _mod = types.ModuleType(f"{__name__}.{_name}")
    _mod.NAME = _name
    _mod.detect = lambda s, home, hints: None
    _mod.probe = lambda f, s, c: 1
    _mod.crawl = _fn
    _mod.shard_key = lambda s: None
    sys.modules[_mod.__name__] = _mod
    register(_mod)
