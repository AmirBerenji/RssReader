# New Publication Scout

An AI-assisted pipeline that **discovers newly launched online publications** (news sites, magazines, newsletters, newsrooms) from news headlines and turns them into **structured records**.

It runs fully locally with [Ollama](https://ollama.com) and is built around one idea: **use the LLM only for the step that needs language understanding, and plain code for everything else.**

```
Google News RSS ──► keyword pre-filter ──► skip already checked ──► LLM classification ──► SQLite ──► CSV
   (code)               (code)                  (code)              + extraction (LLM)      (code)    (code)
   ~550 headlines       ~50 headlines            only new ones        structured JSON
```

## What it does

1. **Discover** – searches Google News RSS with several queries ("launches news site", "nonprofit newsroom launches", …) for the last 30 days and removes duplicate stories reported by several sources.
2. **Pre-filter** – keeps only headlines that contain words like *magazine, newsletter, newsroom, outlet, publication*. This cheap step removes **~91%** of headlines (≈550 → ≈50) before the expensive LLM step, without losing any true launch in the evaluation set.
3. **Classify and extract (LLM)** – for each remaining headline the model returns validated JSON:

   | field | example |
   |---|---|
   | `launched_item` | `magazine`, `newsletter`, `book`, `report`, `app`, `redesign` |
   | `is_new_publication` | `true` |
   | `publication_name` | `REFRAMED` |
   | `publisher` | `Metamora Films` |
   | `topic` | `Independent film` |

4. **Store** – results go to SQLite. Headlines already checked with the current prompt version are skipped, so daily runs only pay for new headlines.
5. **Export** – new publications are written to `new_publications.csv`.

## Evaluation

The hardest part is not finding headlines but deciding **what counts as a new publication**. "Launches new publication" can mean a news outlet, a research paper, an art book or a company report.

I hand-labelled **42 real headlines** (`golden.csv`) using this definition:

> A new **public** outlet that publishes **news or editorial content**. New issues, redesigns, books, reports, apps and internal/corporate newsletters do not count.

Unclear cases were left out of the golden set on purpose. `eval.py` runs the current prompt on every labelled headline and reports precision, recall and speed.

| Prompt | Precision | Recall | Accuracy | Time / headline* |
|---|---|---|---|---|
| v1 – basic definition | 66% | **100%** | 76% | 18 s |
| v2 – stricter rules (no redesigns, apps, corporate newsletters) | **100%** | 84% | **93%** | 26 s |
| v3 – v2 + "company magazines for the public do count" | 82% | 95% | 88% | 30 s |

\* qwen2.5 7B on a laptop, mostly on CPU.

**What I learned from these runs**

- v1 was too generous: art books, a redesigned website and a newsletter *app* were counted as new publications.
- v2 removed all false positives but started rejecting real magazines published by companies (a hotel group's travel magazine). Rules like "no corporate newsletters" are easy for people and hard for a 7B model to apply with nuance.
- v3 fixed those cases but brought back some old mistakes. Adding more rules to a long prompt became whack-a-mole and made each call slower, so I stopped tuning the prompt and moved the next ideas to *Future work*.
- **Which version to use is a business decision.** If a person reviews the results, recall matters most (v3). If results go straight into a production database, precision matters most (v2).

## Design decisions

- **LLM only where needed.** Fetching feeds, de-duplication, keyword filtering, caching and storage are deterministic code: faster, free and testable.
- **Structured output.** The model must answer with a JSON schema generated from a Pydantic model (`format=...` in Ollama), with `temperature=0`.
- **Category before decision.** `launched_item` comes first in the schema, so the model names *what* is launched (book, report, magazine…) before deciding. This fixed a wrong answer that a free-text "reason" field did not.
- **Validate model output in code.** Small models sometimes return the string `"null"` instead of `null`; `clean()` fixes this, and all fields are cleared when the item is not a new publication.
- **Prompt versioning.** Every stored answer records the `PROMPT_VERSION` that produced it. Changing the prompt and the version makes the pipeline re-check old headlines automatically.
- **Resumable runs.** Each result is committed immediately, so a stopped run continues where it left off.

## Limitations, risks and cost

- **Headline-only input.** Google News RSS gives the headline and source but not the article text, so some cases are ambiguous even for a person.
- **Source terms.** Google News RSS is fine for a prototype; a production system should use a licensed news API or the company's own news data.
- **Prompt injection.** Headlines are untrusted text placed inside a prompt. The impact is limited here because the model can only return a fixed JSON schema and cannot call tools or run actions, but this matters if the agent gets tools later.
- **Cost and speed.** The local model costs nothing per call but is slow on a CPU (~20–30 s per headline). The keyword pre-filter and the "already checked" cache are what make daily runs practical. A hosted model would be much faster; each headline is roughly 500 tokens in and 60 out.
- **Small evaluation set.** 42 labelled headlines are enough to compare prompt versions, not to make strong claims about accuracy.

## Future work

- **Decide in code, not in the prompt:** let the model choose `launched_item` from a fixed list, and keep the business rules (which types count) in code.
- **Compare stronger models** with the same `eval.py`, including speed and cost per headline.
- **Verify the website:** open the publication's site, check that it is live, find its RSS feed and language, and de-duplicate by domain.
- **Schedule** daily runs (cron or Airflow) and add a small review screen for a person to approve results.

## How to run

Requirements: Python 3.12+, [Ollama](https://ollama.com) with the model pulled:

```bash
ollama pull qwen2.5
```

Set up the project:

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Run the pipeline and the evaluation:

```bash
python pipeline.py           # discover -> filter -> LLM -> SQLite -> new_publications.csv
python eval.py --cached      # score the answers already stored in the database (instant)
python eval.py               # run the current prompt on the golden set again (slow)
```

## Project structure

| file | purpose |
|---|---|
| `discover.py` | Google News RSS search, de-duplication, keyword pre-filter |
| `extract.py` | prompt, Pydantic schema, LLM call, output cleaning, `PROMPT_VERSION` |
| `pipeline.py` | runs all steps, SQLite storage, caching, CSV export |
| `eval.py` | precision / recall / accuracy on the golden set |
| `golden.csv` | 42 hand-labelled headlines with notes |
