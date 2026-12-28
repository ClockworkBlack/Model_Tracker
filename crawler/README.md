# Crawler

Reads model releases, benchmark scores and weight details from the web and writes them into `AI_Model_Tracker.xlsx` in its exact format. It runs on [OpenCrawl](https://github.com/ClockworkBlack/OpenCrawl), which follows each site's robots.txt and spaces out its requests.

## Run it

**On GitHub:** open the Actions tab, choose **Update the tracker**, then **Run workflow**. It takes about five minutes and needs write access to this repository. It saves nothing if any check fails.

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

## What it leaves for you

- `data/crawl_review.csv`: what was not added, and why
- `data/new_releases.csv`: every release it saw in the window, and whether it is in the tracker

If a model is on the review list only because a site spells its name differently, add that spelling to `config/aliases.yaml` and run again.

## Files

| File | What it sets |
| --- | --- |
| `config/feeds.yaml` | Which score fills which task, with limits |
| `config/schema.yaml` | The workbook's exact format |
| `config/aliases.yaml` | Other spellings of model names |
| `config/makers.yaml` | Makers and their regions |
| `config/sources.yaml`, `config/settings.yaml` | What OpenCrawl fetches, and how politely |

Run the tests with `python -m pytest tests` from this folder.
