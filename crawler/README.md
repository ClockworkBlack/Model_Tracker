# Crawler

Reads model releases, benchmark scores and weight details from the web and writes them into `AI_Model_Tracker.xlsx` in its exact format. It runs on [OpenCrawl](https://github.com/ClockworkBlack/OpenCrawl), which follows each site's robots.txt and spaces out its requests.

## Run it

**On GitHub:** it runs by itself every day at 9:23 UTC. To run it at another time, open the Actions tab, choose **Update the tracker**, then **Run workflow**. A run takes about 30 minutes and needs write access to this repository. It saves nothing if any check fails. To stop the daily run, delete the two `schedule` lines in `.github/workflows/crawl.yml`.

**On a computer** with Python 3.11 or later and LibreOffice:

```
pip install -r crawler/requirements.txt
cd crawler
python -m tracker_crawl --check    # show what would change
python -m tracker_crawl            # write the changes
```

## What it reads

| Source | What it takes | Terms |
| --- | --- | --- |
| [OpenRouter models API](https://openrouter.ai/api/v1/models) | Releases, context window, weights links, Artificial Analysis Intelligence and Cyber index scores | Public API, credited |
| [Epoch AI](https://epoch.ai/data) | Capabilities Index, ProofBench (from Vals AI), SimpleQA Verified, release dates, parameters | CC BY 4.0 |
| [Arena leaderboard dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) | Text, web development and agent scores | CC BY 4.0 |
| Hugging Face model pages | Size, licence and 4-bit file size of new open models | Public API |
| Hugging Face maker pages | The newest models of the 32 makers in `config/watch.yaml` | Public API |

It fills nine tasks. The rest, including most coding, finance, image, video and speech scores, are still added by hand. The Artificial Analysis website is not crawled because its terms don't allow it.

## The format rules

Nothing is written unless all of these hold:

- Every heading on the tabs it writes to matches `config/schema.yaml`.
- Each test's name, scale and direction match the workbook word for word.
- Each value has the right type and range, and text can't contain a formula.
- A new model has a release date in the tracker's window, a known maker, scores on at least two of these tests, and sources that agree on whether it is open. A new open model also needs a page for its weights and a stated size.
- A score that moved a lot is held back for a person to check.
- The finished workbook has no formula errors, no model listed twice for a task, and correct ranks.

Rows it adds or updates cite sources S117 to S121.

## New models nobody has tested yet

A new open model often has no scores for weeks. So the crawler also reads the newest pages of each maker listed in `config/watch.yaml`, and adds a model to the Models and Hardware tabs when all of these hold:

- It is a text-generation model with plain weights. Packed copies (GGUF, FP8 and so on), training stages and base models are skipped.
- Its page is under 45 days old and has at least 1,000 downloads.
- Its size and licence are stated, and it has at least 2 billion parameters.
- Its name isn't a version of a model already listed.
- No more than 12 models qualify in one run. If more do, none are added, and the review list says so. After checking them, run `python -m tracker_crawl --max-new 20` to let them in.

Such a model shows on the Models tab with its memory needs, and enters a ranking once a tracked test scores it.

A person decides the rest in `config/watch.yaml`:

- **names:** accept a page the rules leave out, such as a model that also reads images, and give it a readable name. Add `total_b` when the page doesn't state a size.
- **tracked:** say that a page belongs to a model the workbook already lists under another name.

## What it leaves for you

- `data/crawl_review.csv`: what was not added, and why
- `data/new_releases.csv`: every release it saw in the window, and whether it is in the tracker

The Models tab holds 109 models, and each task's page shows 120. When one is full, updates carry on and whatever doesn't fit goes to the review list.

## Updating another copy of the workbook

`python -m tracker_crawl.sync LIVE.xlsx OUT_DIR` compares an exported copy with this repository's workbook and writes the steps to bring it up to date. It copies only new rows and rows the crawler owns, and reports anything else that differs.

If a model is on the review list only because a site spells its name differently, add that spelling to `config/aliases.yaml` and run again.

## Files

| File | What it sets |
| --- | --- |
| `config/feeds.yaml` | Which score fills which task, with limits |
| `config/schema.yaml` | The workbook's exact format |
| `config/aliases.yaml` | Other spellings of model names |
| `config/watch.yaml` | Which makers to watch on Hugging Face, and the rules for adding their new models |
| `config/makers.yaml` | Makers and their regions |
| `config/sources.yaml`, `config/settings.yaml` | What OpenCrawl fetches, and how politely |

Run the tests with `python -m pytest tests` from this folder.
