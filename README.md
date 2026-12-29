# AI Model Tracker

Rankings of open and closed AI models released between 28 December 2025 and 28 December 2026, matched to the computers that can run the open ones. A few older models are included for comparison and marked.

**[Download the workbook](AI_Model_Tracker.xlsx)** · **[Request a change or addition](https://github.com/ClockworkBlack/Model_Tracker/issues/new/choose)**

It covers language, coding, image, video, speech and embedding models.

## Use the workbook

Open `AI_Model_Tracker.xlsx` in Excel, LibreOffice or Google Sheets and start on **Find a Model**. The yellow cells are filters, and they work together:

- **Task:** 43 tasks
- **Show:** all models, open only or closed only
- **My computer:** 60 common computers, or your own
- **Open models:** any size, or only what your computer runs
- **Maker:** all, or one company

### Enter your own computer

1. Open the **My Rig** tab and fill in the yellow cells: GPU, RAM type, RAM speed, number of sticks, GB per stick, system and app. For a Mac or other unified memory, enter the total in GB per stick.
2. On **Find a Model**, set My computer to **My rig 1**.

The form comes filled in with an example (a Radeon R9700 with four 8 GB sticks of DDR4). Replace it with your own parts. To count models that also use system RAM, set cell B4 on My Rig to "4-bit or better".

### The tabs

| Tab | What it shows |
| --- | --- |
| Find a Model | The ranking for one task, with your filters |
| Compare Models | Ranks side by side for a group of tasks |
| My Rig | Enter your own parts and RAM. Shows the best model for each job on your computer, its limits, and what each upgrade would allow |
| Rigs | All the computers. Rows My rig 2 to 10 hold extra rigs of your own |
| Models | Every open language model, with size, licence and memory needs |
| Playbook | Apps, settings and free fixes by type of computer |
| About | How to read the numbers, known gaps, and what the hidden tabs hold |

## Best model for each task

The score is in brackets, followed by the model's rank among all models on that test.

<!-- rankings:start -->
| Task | Best closed model | Best open model |
| --- | --- | --- |
| Overall intelligence (composite) | Claude Opus 5.6 (65, no. 1) | Kimi K3.2 Flash (44, no. 14) |
| Professional work (finance, coding, legal, tax) | GPT-6.3 Astra (71.74, no. 1) | MiniMax M4 (61.9, no. 15) |
| Knowledge-work deliverables | Claude Sonnet 5.5 (1804, no. 1) | Mistral 5 Flash (preview) (1673, no. 11) |
| Business workflow automation | Claude Opus 5.6 (91.8, no. 1) | DeepSeek V4.1 Flash 1214 (75.8, no. 7) |
| Professional document reasoning | GPT-6.3 Astra (47.6, no. 2) | Kimi K3.1 Pro (50.6, no. 1) |
| Build an app from scratch | GPT-6.3 Astra (85.22, no. 1) | MiniMax M4 (76.43, no. 13) |
| Coding with an agent harness (aggregate) | Claude Opus 5.6 (95.7, no. 1) | Kimi K3.2 Flash (67.6, no. 10) |
| Fix real GitHub bugs (independent run) | Claude Opus 5 (97, no. 1) | DeepSeek V4 Pro 0813 (96.4, no. 2) |
| Agentic coding on hard private tasks | Claude Opus 5.6 (50.9, no. 1) | DeepSeek V4.1 Flash 1214 (28.4, no. 12) |
| Long software-engineering tasks | Claude Opus 5.5 (72.3, no. 1) | DeepSeek V4.1 Flash (71.7, no. 4) |
| Terminal and command-line agent | Claude Opus 5.6 (73.2, no. 1) | Kimi K3.1 Pro (68.2, no. 2) |
| Fix real GitHub bugs (maker-published) | No score found | Ornith-1.5-397B (86, no. 1) |
| Web development, human preference | GPT-6.3 Astra (1936.1, no. 1) | Kimi K3.2 Flash (1773.4, no. 6) |
| Agentic tasks, human preference | Claude Fable 5.2 (1440.9, no. 1) | Kimi K3.2 Flash (1224.5, no. 17) |
| General chat, human preference | GPT-6.3 Astra (1550.8, no. 1) | Kimi K3 (1487.6, no. 23) |
| Computer use (desktop control) | Claude Fable 5.2 (89.3, no. 1) | MiniMax M4 (80, no. 3) |
| Finance agent | Claude Fable 5.2 (69.47, no. 1) | Inkling 2 Small (67.54, no. 7) |
| Corporate tax research | Gemini 4 Neon (54.89, no. 1) | MiniMax M4 (44.51, no. 8) |
| Legal reasoning | GPT-6.3 Astra (89.12, no. 1) | Kimi K3 (86.21, no. 14) |
| Medical coding | Claude Opus 5 (63.57, no. 1) | Kimi K3 (49.36, no. 17) |
| Clinical note-taking | Claude Opus 5.5 (91.43, no. 1) | Inkling 2 Small (90.16, no. 5) |
| Hard reasoning and expert knowledge | Claude Fable 5.2 (80.2, no. 1) | Kimi K3.1 Pro (37.3, no. 12) |
| Factual recall without search | Claude Fable 5.2 (79, no. 1) | Kimi K3.1 Pro (48.93, no. 2) |
| Scientific research in a terminal | GPT-6.3 Astra (82.9, no. 1) | Kimi K3.1 Pro (34.3, no. 11) |
| Physics reasoning | GPT-6.3 Astra (35.2, no. 1) | Kimi K3.1 Pro (5, no. 12) |
| Formal maths proofs | Claude Fable 5.2 (100, no. 1) | Kimi K3.1 Pro (91, no. 11) |
| Research-level maths formalisation | GPT-6.3 Astra (91.07, no. 1) | Beam 1.0 (0, no. 10) |
| Cybersecurity | GPT-6 Sol (69, no. 1) | Mistral 5 Flash (preview) (65, no. 2) |
| Broad capability (Epoch) | GPT-Ada (177.7, no. 1) | Kimi K3.1 Pro (161.2, no. 24) |
| Time to finish a task (hosted) | Step 5 (6.3, no. 3) | Beam 1.0 (1.8, no. 1) |
| Cost per task (hosted) | Muse Ember 1.1 (0.0932, no. 2) | Tencent Hy4 Flash (0.0675, no. 1) |
| Output speed (hosted API) | Gemini Helium (256, no. 1) | DeepSeek V4.1 Flash 1214 (233, no. 2) |
| Wait for first answer token (hosted) | Muse Wonder (9.48, no. 3) | Beam 1.0 (5.4, no. 1) |
| Small local models (older index) | No score found | Qwen3.8 27B (52, no. 1) |
| Laptop-class capability (under 40B) | No score found | Muse Glimmer 1.5 (156.4, no. 1) |
| Local speed on a laptop | No score found | Qwen4-35B-A3B (157.4, no. 1) |
| Factual recall offline (laptop models) | No score found | Qwen4-35B-A3B (12.9, no. 1) |
| Image generation | GPT Image 2.6 Sunburst (max) (1265, no. 1) | Ming-Image-0.2-Design (1094, no. 20) |
| Video generation | Kling 4.5 Preview (1269, no. 1) | MiniMax H3 (768p) (1162, no. 9) |
| Text to speech | Qwen-Audio-3.1-TTS-Plus (1367, no. 1) | Fish Audio Drama 3 (1285, no. 13) |
| Speech to text | Seed ASR 2.5 (1.59, no. 1) | SOV-Transcribe-1 (2.17, no. 11) |
| Coding specialists (SWE-bench Pro) | Claude Opus 5.5 (89.9, no. 1) | Tencent Hy4 preview (65.7, no. 2) |
| Embeddings (search and RAG) | No score found | harrier-oss-v1-27b (74.31, no. 1) |
<!-- rankings:end -->

Scores use a different scale for each test, so don't compare them across rows. For time, cost, waiting and speech-to-text errors, lower is better.

## Request a change or addition

You need a free GitHub account, but no coding. [Choose a form](https://github.com/ClockworkBlack/Model_Tracker/issues/new/choose):

- **Add a model**
- **Correct something**
- **Add a computer or GPU**
- **Suggest an improvement**

To edit the data yourself, see [CONTRIBUTING.md](CONTRIBUTING.md).

## The data as plain files

These copies of the workbook's data can be read on GitHub:

| File | Contents |
| --- | --- |
| [language_model_scores.csv](data/language_model_scores.csv) | Every language model score, with rank, time, cost and source |
| [specialist_models.csv](data/specialist_models.csv) | Image, video, speech, coding and embedding models |
| [open_models.csv](data/open_models.csv) | Open language models: size, licence and memory needs |
| [computers.csv](data/computers.csv) | The computers in the tracker |
| [speeds.csv](data/speeds.csv) | Measured speeds |
| [test_methods.csv](data/test_methods.csv) | How each test is scored |
| [sources.csv](data/sources.csv) | Where the figures come from. Source codes such as S01 match this list |
| [new_releases.csv](data/new_releases.csv) | Every model release the crawler saw in the last 12 months, and whether it is in the tracker |
| [crawl_review.csv](data/crawl_review.csv) | What the crawler did not add, and why |

## Automatic updates

A [crawler](crawler/README.md) built on [OpenCrawl](https://github.com/ClockworkBlack/OpenCrawl) runs every Monday. It fills in nine of the tasks from public data, and it watches 32 makers' Hugging Face pages for new open models, which it lists with their size, licence and memory needs before anyone has tested them. Everything it writes is checked against the workbook's format first, and anything unclear goes to the review list.

Credits: [Epoch AI](https://epoch.ai/data) and the [Arena leaderboard dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset), both CC BY 4.0 (scores rounded and matched to the tracker's model names); [OpenRouter](https://openrouter.ai); and [Artificial Analysis](https://artificialanalysis.ai) index scores by way of OpenRouter.

## Limits

- Figures were collected on or before 28 December 2026. Leaderboards, prices and speeds change often.
- Some scores come from the makers rather than independent testers. The "Measured by" column says which.
- Many memory figures are estimates, and speeds on your computer are rough estimates.
- "Open" means the weights can be downloaded. Check the licence before commercial use.
