import datetime as dt
import shutil
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from tracker_crawl import rows  # noqa: E402
from tracker_crawl.names import Names, key, slug_name, split_setting  # noqa: E402
from tracker_crawl.workbook import Book  # noqa: E402

BOOK = HERE.parent / "AI_Model_Tracker.xlsx"
conf = lambda n: yaml.safe_load((HERE / "config" / f"{n}.yaml").read_text())  # noqa: E731


@pytest.fixture(scope="module")
def setup():
    feeds, schema = conf("feeds"), rows.Schema(conf("schema"))
    book = Book(BOOK, schema, feeds)
    return feeds, schema, book, Names(book.tracked, conf("aliases")), rows.Makers(conf("makers"))


def score(feed, name, value, **m):
    return {"kind": "ai_score", "url": "https://example.org/", "meta": {"feed": feed, "name": name, "score": value, "setting": "",
                                                                          "read": "2026-12-28", "maker": "openai", "access": "Closed", **m}}


def release(name, **m):
    return {"kind": "ai_release", "url": "https://example.org/", "meta": {"name": name, "maker": "OpenAI", "released": "2026-12-20",
                                                                            "access": "Closed", "date_basis": "Epoch AI", **m}}


def test_names():
    assert split_setting("Claude Opus 5.6 (Max)") == ("Claude Opus 5.6", "Max")
    assert split_setting("Command A (03-2025)") == ("Command A (03-2025)", "")          # a date is part of the name
    assert slug_name("claude-fable-5-1_max") == ("claude-fable-5.1", "Max")
    assert slug_name("claude-opus-4-5-20251101")[0] == "claude-opus-4.5-20251101"
    assert key("Command A+") != key("Command A")
    with pytest.raises(ValueError):
        Names(["A 1", "B 2"], {"A 1": ["B 2"]})


def test_config_matches_workbook(setup):
    feeds, _, book, names, _ = setup                        # Book() already compared every heading and test name
    assert all(n in book.tracked for n in conf("aliases"))
    assert {f["source"] for f in feeds["feeds"].values()} <= set(feeds["sources"])


def test_update_unchanged_and_jump(setup):
    feeds, schema, book, names, makers = setup
    (task, model), old = next((k, v) for k, v in book.scores.items() if k[0] == feeds["feeds"]["arena_text"]["scenario"])
    run = lambda v: rows.build([score("arena_text", model, v)], book, feeds, schema, names, makers)  # noqa: E731
    assert run(old["Score"]).same == 1
    p = run(old["Score"] + 5)
    assert p.updates[0]["values"]["Score"] == round(old["Score"] + 5, 1) and p.updates[0]["row"] == old["row"]
    p = run(old["Score"] + 200)
    assert not p.updates and "check it by hand" in p.review[0]["Why it was not added"]


def test_new_models_need_two_tests_a_date_and_agreement(setup):
    feeds, schema, book, names, makers = setup
    both = [score("arena_text", "GPT-99 Test", 1500), score("aa_index", "GPT-99 Test", 70)]
    p = rows.build(both + [release("GPT-99 Test")], book, feeds, schema, names, makers)
    assert len(p.scores) == 2 and p.grid == ["GPT-99 Test"]
    assert all(not schema.problems("All Models data", r) for r in p.scores)
    assert p.scores[0]["Released"] == dt.datetime(2026, 12, 20)
    for recs, why in ((both, "no release date"), (both[:1] + [release("GPT-99 Test")], "only on 1"),
                      (both + [release("GPT-99 Test", maker="Nobody")], "not in makers.yaml"),
                      (both + [release("GPT-99 Test", access="Open")], "disagree")):
        p = rows.build(recs, book, feeds, schema, names, makers)
        assert not p.scores
        if why != "no release date" or p.review:
            assert why in p.review[0]["Why it was not added"]


def test_open_model_rows(setup):
    feeds, schema, book, names, makers = setup
    recs = [score("arena_text", "Qwen99-30B-A3B", 1400, access="Open", maker="qwen"), score("aa_index", "Qwen99-30B-A3B", 20, access="Open"),
            release("Qwen99-30B-A3B", maker="Qwen", access="Open", hf="Qwen/Qwen99-30B-A3B", context=262144, modalities=["text", "image"])]
    p = rows.build(recs, book, feeds, schema, names, makers, lambda r: {"repo": r, "licence": "apache-2.0", "gguf_4bit": 18.0})
    m, h = p.models[0], p.hardware[0]
    assert (m["Total params (B)"], m["Active params (B)"], m["Licence"], m["Context window"]) == (30.0, 3.0, "Apache 2.0", "256K")
    assert h["VRAM to run fully on GPU, 4-bit (GB)"] == 19 and h["Basis of 4-bit figure"] == "File size + 5%"
    assert not schema.problems("Models", m) and not schema.problems("Hardware", h)
    assert not rows.build(recs, book, feeds, schema, names, makers, lambda r: {}).scores          # no weights page, no row


def test_schema_refuses(setup):
    feeds, schema, *_ = setup
    f = feeds["feeds"]["aa_index"]
    good = {"Scenario": f["scenario"], "Model": "X 1", "Access": "Open", "Score": 5, "Developer": "Y", "Released": dt.datetime(2026, 1, 1),
            "Measured by": f["measured_by"], "Date read": "1 Jan 2026", "Source": "S117", "Benchmark": f["benchmark"], "Better": "Higher", "Unit": f["unit"]}
    assert not schema.problems("All Models data", good)
    for bad in ({"Model": "=HYPERLINK(1)"}, {"Score": "5"}, {"Score": float("nan")}, {"Access": "open"}, {"Released": "2026-01-01"},
                {"Source": "web"}, {"Rank": 1}, {"Extra": 1}, {"Developer": ""}, {"Model": "a\nb"}):
        assert schema.problems("All Models data", {**good, **bad}), bad
    with pytest.raises(SystemExit):
        schema.check_headings("Hardware", ["Model", "Something else"])


def test_apply_writes_only_what_it_should(setup, tmp_path):
    from openpyxl import load_workbook
    feeds, schema, _, _, makers = setup
    f = tmp_path / "b.xlsx"
    shutil.copy(BOOK, f)
    book = Book(f, schema, feeds)
    recs = [score("arena_text", "GPT-99 Test", 1500), score("aa_index", "GPT-99 Test", 70), release("GPT-99 Test")]
    plan = rows.build(recs, book, feeds, schema, Names(book.tracked, conf("aliases")), makers)
    book.apply(plan, feeds, "28 Dec 2026")
    book.save(f)
    a, b = load_workbook(BOOK), load_workbook(f)
    tx = lambda v: getattr(v, "text", v)  # noqa: E731
    changed = {(s.title, c.row) for s in b for r in s.iter_rows() for c in r if tx(c.value) != tx(a[s.title][c.coordinate].value)}
    last = max(v["row"] for v in book.scores.values())
    assert {t for t, _ in changed} <= {"All Models data", "Model Grid", "Sources", "About"}
    assert {r for t, r in changed if t == "All Models data"} == {last + 1, last + 2}
    assert b["Find a Model"]["B1"].value == a["Find a Model"]["B1"].value
    assert len(b["Find a Model"].data_validations.dataValidation) == len(a["Find a Model"].data_validations.dataValidation)


def test_unclear_names_are_never_written(setup):
    feeds, schema, book, names, makers = setup
    p = rows.build([score("arena_text", "DeepSeek-V4-Flash", 1435)], book, feeds, schema, names, makers)
    assert not p.scores and not p.updates and "later version" in p.review[0]["Why it was not added"]


# ---------------------------------------------------------------- new pages on Hugging Face
WATCH = {"days": 45, "min_params_b": 2, "min_downloads": 1000, "max_new_per_run": 3, "auto": ["text-generation"],
         "skip_tags": ["robotics"], "skip_names": [r"(?i)(^|[-_.])(base|sft)($|[-_.])"], "names": {}, "tracked": {}}


def page(name, repo, **w):
    watch = {"pipeline": "text-generation", "downloads": 5000, "tags": [], "named": False, **w}
    return {"kind": "ai_release", "url": f"https://huggingface.co/{repo}",
            "meta": {"name": name, "maker": "NVIDIA", "released": "2026-12-20", "access": "Open", "hf": repo,
                     "date_basis": "Hugging Face", "watch": watch}}


def run(setup, recs, weights=lambda r: {"repo": r, "licence": "apache-2.0"}, **more):
    feeds, schema, book, names, makers = setup
    return rows.build(recs, book, feeds, schema, names, makers, weights, watch={**WATCH, **more}, today="2026-12-29")


def test_watch_adds_an_untested_open_model_in_the_exact_format(setup):
    _, schema, *_ = setup
    p = run(setup, [page("Testron-9-30B-A3B", "nvidia/Testron-9-30B-A3B")])
    m, h = p.models[0], p.hardware[0]
    assert (m["Model"], m["Developer"], m["Total params (B)"], m["Active params (B)"], m["Sources"]) == \
        ("Testron-9-30B-A3B", "NVIDIA", 30.0, 3.0, "S121")
    assert "No scores on the tracked tests yet" in m["Notes"] and h["Basis of 4-bit figure"] == "Estimated from size"
    assert not schema.problems("Models", m) and not schema.problems("Hardware", h)
    assert not p.scores and not p.grid                           # listed, but ranked nowhere until it is tested


def test_watch_leaves_out_what_it_cannot_be_sure_of(setup):
    quiet = [page("Testron-9-30B", "nvidia/Testron-9-30B", pipeline="image-text-to-text"),     # another kind of model
             page("Testron-9-30B", "nvidia/Testron-9-30B", downloads=12),                      # hardly used yet
             page("Testron-9-30B", "nvidia/Testron-9-30B", tags=["robotics"]),
             page("Testron-9-30B-SFT", "nvidia/Testron-9-30B-SFT"),                            # a training stage
             page("Testron-9-1B", "nvidia/Testron-9-1B")]                                      # too small
    for rec in quiet:
        p = run(setup, [rec])
        assert not p.models and not p.review, rec
    old = page("Testron-9-30B", "nvidia/Testron-9-30B")
    old["meta"]["released"] = "2026-10-01"
    assert not run(setup, [old]).models
    for rec, weights, why in ((page("Testron-9", "nvidia/Testron-9"), lambda r: {"repo": r, "licence": "mit"}, "size is not stated"),
                              (page("Testron-9-30B", "nvidia/Testron-9-30B"), lambda r: {"repo": r, "licence": ""}, "no licence"),
                              (page("Testron-9-30B", "nvidia/Testron-9-30B"), lambda r: {}, "could not be read")):
        p = run(setup, [rec], weights)
        assert not p.models and why in p.review[0]["Why it was not added"]


def test_watch_never_lists_a_model_twice(setup):
    _, _, book, *_ = setup
    listed = next(n for n in book.sizes if len(n) >= 10)
    assert not run(setup, [page(listed, "nvidia/x")]).models                                   # same name: already there
    p = run(setup, [page(listed + "-Turbo", "nvidia/x-turbo")])
    assert not p.models and "looks like a version of" in p.review[0]["Why it was not added"]
    assert not run(setup, [page("NemoChonk-9B", "nvidia/NemoChonk-9B")], tracked={"nvidia/NemoChonk-9B": listed}).models
    p = run(setup, [page("Nice Name 9B", "nvidia/NemoChonk-9B", named=True, pipeline="image-text-to-text")])
    assert p.models[0]["Model"] == "Nice Name 9B"                                              # a person named the page


def test_watch_stops_a_flood(setup):
    p = run(setup, [page(f"Testron-{i}-30B", f"nvidia/Testron-{i}-30B") for i in range(4)])
    assert not p.models and len(p.review) == 4 and "over the limit" in p.review[0]["Why it was not added"]


def test_page_names():
    from tracker_crawl.adapters import model_name
    assert model_name("Dory2.0-4B-NVFP4-GGUF") == ("Dory2.0-4B", True)
    assert model_name("Ergo-bf16") == ("Ergo", False)
    assert model_name("INTELLECT-4") == ("INTELLECT-4", False)
    assert rows.resembles("museglimmer1.530b", {"museglimmer1.5": "Muse Glimmer 1.5"}) == "Muse Glimmer 1.5"
    assert rows.resembles("kimik3.2flash", {"kimik3": "Kimi K3"}) is None


def test_a_full_task_holds_back_scores_instead_of_stopping(setup):
    import collections
    from types import SimpleNamespace
    feeds, schema, book, names, makers = setup
    p = rows.build([score("arena_text", "GPT-99 Test", 1500), score("aa_index", "GPT-99 Test", 70), release("GPT-99 Test")],
                   book, feeds, schema, names, makers)
    task = feeds["feeds"]["arena_text"]["scenario"]
    full = {(task, f"m{i}"): {"row": 5} for i in range(120)}
    rows.fit(p, SimpleNamespace(scores=full, sizes={}, grid=[]), schema)
    assert [r["Scenario"] for r in p.scores] == [feeds["feeds"]["aa_index"]["scenario"]]
    assert "as many models" in p.review[0]["Why it was not added"]


def test_sync_copies_only_the_crawlers_rows(tmp_path):
    from openpyxl import load_workbook
    from tracker_crawl import sync
    live, repo = load_workbook(BOOK), load_workbook(BOOK)
    w = live["All Models data"]
    own = next(i for i in range(2, 1000) if w.cell(i, 14).value == "S118")
    other = next(i for i in range(2, 1000) if w.cell(i, 14).value == "S01")
    w.cell(own, 4).value = 1
    w.cell(other, 4).value = 1
    live["Models"].delete_rows(live["Models"].max_row)
    runs, added, notes = sync.compare(live, repo)
    assert runs["All Models data"] == [(own, own)] and len(notes) == 1 and f"row {other}" in notes[0]
    assert added["Models"][1] - added["Models"][0] == 1
    assert sync.steps(runs, added)[0][0]["sheet"] == "Models"
    w.cell(own, 2).value = "Someone's own model"
    runs, _, notes = sync.compare(live, repo)
    assert "All Models data" not in runs and "left alone" in notes[0]
