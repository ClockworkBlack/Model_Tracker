"""python -m tracker_crawl [--check] : crawl, check, and write into the workbook. See crawler/README.md."""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parent
os.environ["OPENCRAWL_ROOT"] = str(HERE)

import yaml  # noqa: E402

from . import rows  # noqa: E402
from .names import Names  # noqa: E402
from .workbook import Book, refresh, verify  # noqa: E402


def conf(name: str) -> dict:
    return yaml.safe_load((HERE / "config" / f"{name}.yaml").read_text(encoding="utf-8"))


def crawl(cache_only: bool) -> tuple[list[dict], object]:
    from opencrawl import cli, config

    from . import adapters  # noqa: F401  (registers the adapters)

    cfg = config.load()
    db = cfg["data_dir"] / "crawl.db"
    if not cache_only:
        for f in cfg["data_dir"].glob("crawl.db*"):
            f.unlink()
        cli.main(["run", "--force", "--full"])
        status = json.loads((cfg["state_dir"] / "progress.json").read_text())
        failed = {s: p.get("status") for s, p in status.items() if not str(p.get("status", "")).startswith("ok")}
        if failed:
            raise SystemExit(f"A source could not be read, so nothing was written: {failed}")
    if not db.exists():
        raise SystemExit("There is no saved crawl yet. Run without --reuse first.")
    store = config.make_store(cfg)
    try:
        return store.query("kind IN ('ai_score','ai_release')"), config.make_fetcher(cfg)
    finally:
        store.close()


def table(path: Path, data: list[dict], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, header, lineterminator="\n")
        w.writeheader()
        for r in data:       # a leading = + - @ would run as a formula if the file is opened in a spreadsheet
            w.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in tuple("=+-@") else v) for k, v in r.items()})


def main() -> None:
    p = argparse.ArgumentParser(prog="tracker_crawl")
    p.add_argument("--check", action="store_true", help="show what would change without writing anything")
    p.add_argument("--reuse", action="store_true", help="use the last crawl instead of fetching again")
    p.add_argument("--workbook", type=Path, default=REPO / "AI_Model_Tracker.xlsx")
    p.add_argument("--plan", type=Path, help="also save the plan as JSON")
    p.add_argument("--max-new", type=int, help="allow this many new Hugging Face models in one run, after a person has looked")
    a = p.parse_args()

    feeds, schema = conf("feeds"), rows.Schema(conf("schema"))
    book = Book(a.workbook, schema, feeds)
    names = Names(book.tracked, conf("aliases"))
    records, fetcher = crawl(a.reuse)
    from .adapters import today, weights

    plan = rows.build(records, book, feeds, schema, names, rows.Makers(conf("makers")), lambda repo: weights(fetcher, repo),
                      watch={**conf("watch"), **({"max_new_per_run": a.max_new} if a.max_new else {})})
    rows.fit(plan, book, schema)
    lines = [f"Crawled {len(records)} records.",
             f"{len(plan.scores)} new scores, {len(plan.updates)} updated, {plan.same} unchanged.",
             f"{len(plan.models)} new open models: " + (", ".join(m['Model'] for m in plan.models) or "none"),
             f"{len(plan.review)} items need a person to look (data/crawl_review.csv)."]
    print("\n".join(lines))
    if a.plan:
        a.plan.write_text(json.dumps({"updates": plan.updates, "scores": plan.scores, "models": plan.models,
                                      "hardware": plan.hardware, "grid": plan.grid}, default=str, indent=1))
    if a.check:
        return
    book.apply(plan, feeds, rows.read_date(today()))
    tmp = a.workbook.with_name("." + a.workbook.name)
    book.save(tmp)
    refresh(tmp)
    problems = verify(tmp)
    if problems:
        tmp.unlink()
        raise SystemExit("The finished workbook failed its checks, so the old one was kept:\n  " + "\n  ".join(problems[:20]))
    tmp.replace(a.workbook)
    out = a.workbook.parent / "data"
    table(out / "crawl_review.csv", plan.review, ["What", "Model", "Value", "Why it was not added", "Source"])
    table(out / "new_releases.csv", plan.releases, ["Released", "Model", "Maker", "Open or closed", "Parameters (B)", "Weights",
                                                    "Tests found", "In the tracker?"])
    if a.workbook == REPO / "AI_Model_Tracker.xlsx":
        subprocess.run([sys.executable, str(REPO / "scripts" / "export_csv.py")], check=True, cwd=REPO)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n\n".join(lines))


if __name__ == "__main__":
    main()
