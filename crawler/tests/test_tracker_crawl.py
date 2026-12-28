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
    assert {t for t, _ in changed} <= {"All Models data", "Model Grid", "Sources"}
    assert {r for t, r in changed if t == "All Models data"} == {last + 1, last + 2}
    assert b["Find a Model"]["B1"].value == a["Find a Model"]["B1"].value
    assert len(b["Find a Model"].data_validations.dataValidation) == len(a["Find a Model"].data_validations.dataValidation)


def test_unclear_names_are_never_written(setup):
    feeds, schema, book, names, makers = setup
    p = rows.build([score("arena_text", "DeepSeek-V4-Flash", 1435)], book, feeds, schema, names, makers)
    assert not p.scores and not p.updates and "later version" in p.review[0]["Why it was not added"]
