# Applied AI Journey

## Project purpose

This repository is a home for a hands-on journey into applied artificial intelligence. Its purpose is to turn curiosity about AI into practical understanding: to explore how AI systems and tools work, try them on real tasks, and learn from the results. Instead of keeping experiments and insights scattered, this project brings them together so progress can be reviewed, improved, and built upon.

## Why I started this project

AI is becoming part of how people research, communicate, create, and solve problems. Understanding it requires more than knowing that the tools exist. I want to develop the judgment to choose appropriate tools, use them effectively, recognize their limitations, and evaluate the quality of their results.

The most useful way for me to develop that judgment is through practice. Small experiments and projects make abstract ideas concrete: they reveal what a tool can do, where it struggles, and what skills or knowledge I need to develop next. Recording that work also makes the learning cumulative: each new effort can benefit from the questions, decisions, and lessons captured in earlier ones.

## What I am working toward

- Build a practical foundation in applied AI concepts, methods, and tools.
- Explore AI-assisted workflows and identify situations where they provide genuine value.
- Learn by making experiments and projects, not just by collecting information.
- Improve my ability to assess outputs, notice errors and uncertainty, and decide when human review is needed.
- Consider privacy, safety, fairness, and other responsible-use questions as part of applying AI.
- Keep useful notes on goals, approaches, outcomes, challenges, and lessons learned.
- Develop a body of work that shows my progress and provides a foundation for future ideas.

## How I plan to use this repository

Each addition should serve the learning process: explain an idea, record an experiment, demonstrate an application, or reflect on a result. Where useful, I can describe the problem I was exploring, the approach and tools I tried, what happened, and what I would change next time. Unsuccessful or unexpected outcomes are worth recording when they clarify a limitation or suggest a better direction.

I will approach the work incrementally, choosing focused questions and building on what I learn rather than trying to cover all of AI at once. The project's topics and structure can change as my interests and skills develop. The goal is ongoing, thoughtful progress—not to imply that I have already mastered the field. Ultimately, I want this repository to help me become more capable and discerning in applying AI, while making the reasoning and learning behind that progress clear to my future self and to others.

## Project so far: contract offer tool

A small Python tool, built one lesson at a time (Days 14–18), that compares travel-contract offers. All offers, cities, rates and dates in this repo are **synthetic practice data**. They are not real contracts and contain no personal data.

### What it does

- Works out each offer's **weekly total**: `hourly_rate × hours + stipend`.
- **Ranks** the offers from best to worst by weekly total (or by hourly rate, if asked).
- Reads each offer's start and end **dates** and shows the contract length in days and weeks.
- Adds up a **grand total** of all weekly totals.

The ranking itself lives in one shared module, [`offer_ranking.py`](offer_ranking.py) (function `rank_offers`). [`day17.py`](day17.py) imports it and adds the dates.

### How to run it

Plain Python 3, nothing to install:

```bash
python3 day17.py
```

### Demo output

Copied from a real run on `main`:

```
ranked by weekly total, with contract length:
  1. Boston: weekly total $3,900.00 | 2027-01-04 to 2027-04-04 = 91 days (13 weeks 0 days)
  2. Burlington: weekly total $3,412.00 | 2027-02-01 to 2027-03-28 = 56 days (8 weeks 0 days)
  3. Cleveland: weekly total $3,123.08 | 2027-01-11 to 2027-04-07 = 87 days (12 weeks 3 days)
grand_total of all weekly totals: $10,435.08

skipped Denver: bad date (day is out of range for month)
```

These are the **Day 15 anchor totals** that every later version must reproduce exactly: Boston **$3,900.00**, Burlington **$3,412.00**, Cleveland **$3,123.08**, grand total **$10,435.08**. The working for each total is in [TEST_LOG.md](TEST_LOG.md).

### Edge cases handled

| Problem | What happens | Where |
|---|---|---|
| Empty list of offers | Returns an empty ranking; no crash | `offer_ranking.py` |
| Unknown ranking choice (e.g. `"city"`) | Prints a message, returns an empty ranking | `offer_ranking.py` |
| Missing file (`ranked_offers.txt` / `offers.csv`) | Friendly message, then uses the offers in memory | `day16.py` |
| A CSV value that isn't a number | That row is skipped and named; the good rows still total | `day16.py` |
| A CSV row with a missing or extra column, or a blank line | That row is skipped and named | `day16.py` |
| A date that doesn't exist (Feb 30) | That offer is skipped with a message | `day17.py` |

When rows are skipped, the total says so (for example "2 of 3 rows used"), so a partial total can't be mistaken for a full one.

### Honest limits

- **Missing key → `KeyError`.** An offer without `hourly_rate`, `hours` or `stipend` crashes the ranking. Nothing checks for this yet.
- **Rate as text → `TypeError`.** A rate written as `"42"` instead of `42` crashes. (Gotcha: `"42" * 36` doesn't fail; it repeats the text 36 times. The crash comes one step later, at `+ stipend`.) Values read from a file must be converted with `float()` first.
- **Totals alone don't catch a sort bug.** On Day 18, flipping the sort to lowest-first left every total and the grand total unchanged, with only the order wrong. So the order (Boston → Burlington → Cleveland) is **checked separately** from the totals.
- **The ranking changes the offers you pass in.** It adds a `weekly_total` value to each one.
- **Contract length isn't used in pay math yet.** Total pay over a whole contract is not calculated.
- **No automated tests in the repo yet.** Checks are run by hand and recorded in [TEST_LOG.md](TEST_LOG.md).

### More detail

- [SPEC.md](SPEC.md): what `rank_offers` takes, returns, and promises.
- [TEST_LOG.md](TEST_LOG.md): every check that was run, with real results.
- [DECISIONS.md](DECISIONS.md): the choices made along the way, and what was rejected.

## The Q&A web API (Day 32)

`api.py` puts the document Q&A from Days 28–30 behind a small web API. It answers questions only from the 3 synthetic offer documents in `docs/`, cites the chunk each fact came from, and says "I don't know — not in the documents" when they don't hold the answer. Since Day 31 it finds the right chunk with a small **real embedding model** that runs on your machine (all-MiniLM-L6-v2: free, no key, downloaded once from Chroma's model host, ~80 MB, on the first start), shortlists 5 chunks and re-ranks them by word overlap with the question. With no `LLM_API_KEY` in `.env` (the default), the answer is the stub answer: a sentence quoted from the documents. There's no API key and no paid call, and no question or document text is sent anywhere.

### How to run it

**Which Python:** use **Python 3.13**, the version this was tested on. The libraries need **3.11 or newer**. 3.14 should work but hasn't been tested. **3.15 doesn't work yet:** `onnxruntime`, which `chromadb` needs, has no build for it, and `pip` stops with `No matching distribution found for onnxruntime`.

Check which version your `python3` is:

```bash
python3 --version
```

If it isn't 3.11–3.14, install Python 3.13 (macOS: the installer from python.org, or `brew install python@3.13`) and use it by name in the next step.

From the repo folder, make a private Python space for the project with that version, and switch it on:

```bash
python3.13 -m venv .venv
```

```bash
source .venv/bin/activate
```

Your prompt now starts with `(.venv)`. Do this `source` step again in every new terminal window.

Install the libraries once. `python3 -m pip` works even where a plain `pip` command doesn't exist, as on many Macs:

```bash
python3 -m pip install -r requirements.txt
```

Start the server from the repo folder:

```bash
python3 -m uvicorn api:app --port 8000
```

In a second terminal, check it's up:

```bash
curl -s localhost:8000/health
```

Ask a question:

```bash
curl -s -X POST localhost:8000/ask -H 'Content-Type: application/json' -d '{"question": "Which city pays $3,900.00?"}'
```

Expected answer:

```
{"answer":"From boston_offer.md: \"The weekly total is $3,900.00.\" [boston_offer.md, chunk 1]","citations":[{"source":"boston_offer.md","chunk":1}]}
```

Stop the server with Ctrl+C.

Good to know:

- **Startup rebuilds the search index in memory** from `docs/`. It never reads or writes `./chroma_db`, so an old or different index can't change the answers.
- **`/ask` only returns an answer that passed Day 29's checks:** every number must be in the chunk it cites, and every citation must be a retrieved chunk. Otherwise it answers HTTP 502 with the reasons.
- **A bad request gets HTTP 422:** a missing `question`, a non-text value, more than 1,000 characters, or a body that isn't JSON.
- **Known limits** (logged, not fixed; see `wired_eval.json` → `known_limits`): the eval scores 16/20.
  - Without an API key, the answerer quotes the sentence that shares the most words with the question. For "What is the hourly rate in Boston?", "How much is the weekly stipend in Burlington?" and "What kind of unit are the Burlington shifts in?" that is the summary sentence, not the fact. No wrong number is shown, but the answer is vague.
  - "What is the grand total of all three weekly totals?" isn't written in any document, but it still gets an answer (a Burlington summary sentence) instead of "I don't know".
  - A city that isn't in the documents gets "I don't know" when it is capitalized ("Denver") or comes right after in/at/near/from ("in denver"). "What is the denver weekly total?" (lowercase, no "in") still gets Cleveland's total.

## The Q&A web page (Day 33)

`app.py` is a small web page in front of the Day 32 API: type a question, press **Ask**, and see the answer with the document chunk(s) it came from, one per line underneath. The page doesn't search the documents itself. Every answer comes from the API, so the API must be running first. Answers come only from the 3 synthetic offer documents in `docs/`.

### How to run it

Use Python 3.13, set up as described under the API's "How to run it" above (**3.15 doesn't work yet**). In each terminal, run `source .venv/bin/activate` first. Install the libraries once:

```bash
python3 -m pip install -r requirements.txt
```

**First**, start the API in one terminal, from the repo folder:

```bash
uvicorn api:app --reload
```

**Then**, in a second terminal (same folder), start the page:

```bash
streamlit run app.py
```

Your browser opens at `http://localhost:8501`. The first time, Streamlit may ask for an email in the terminal; just press Enter to skip it.

Try these two questions:

- `Which city pays $3,900.00?` → the Boston answer, with `boston_offer.md, chunk 1` under **Citations**.
- `What is the signing bonus in Miami?` → `I don't know — not in the documents`, with no citations. That's the right answer, not an error: the documents don't say.

Good to know:

- **If the API isn't running,** the page says so and shows the command to start it. Start the API, then press **Ask** again; there's no need to restart the page.
- **Usage statistics are off.** Streamlit sends them by default; `.streamlit/config.toml` turns that off, so nothing about your use is sent.
- **Stop each one with Ctrl+C** in its terminal.

## Deploy it (Day 36)

The API goes on **Render** (free web service), and the web page on **Streamlit Community Cloud** (free). Both deploy straight from this GitHub repo. No API key, `.env` or secret is needed. On every start the API rebuilds its search index **in memory** from `docs/`, so there's no `./chroma_db` to upload or keep.

### 1. The API on Render

1. Sign in at render.com with GitHub, then choose **New → Blueprint** and pick this repo. Render reads [`render.yaml`](render.yaml):
   - free plan;
   - build with `pip install -r requirements.txt`;
   - start with `uvicorn api:app --host 0.0.0.0 --port $PORT`;
   - health check `/health`.
2. Python **3.13** comes from [`.python-version`](.python-version). Render's own default is newer (3.14) and untested here; 3.15 doesn't work (see "Which Python" above).
3. When it's live, open `https://<your-service>.onrender.com/health`. It should say `{"status":"ok"}`. Copy that address.

**What to expect on the free plan** (from Render's docs):
- 0.1 CPU and 512 MB of memory. The API peaked at 311 MB in testing (while loading the embedding model) and settles around 170 MB.
- It **sleeps after 15 minutes** without traffic, and the next request wakes it in about a minute.
- It downloads the ~80 MB embedding model again after each sleep, because disk changes are lost on every restart.
- 750 free hours a month.

### 2. The web page on Streamlit Community Cloud

1. Sign in at share.streamlit.io with GitHub, then choose **Create app → Yup, I have an app**. Pick this repo, branch `main`, and main file `app.py`.
2. Open **Advanced settings**:
   - **Python version:** 3.13. Community Cloud defaults to 3.12, which also works; 3.13 matches what was tested.
   - **Secrets:** paste one line, with your Render address from step 1:

     ```toml
     API_URL = "https://<your-service>.onrender.com/ask"
     ```

3. Deploy. The page asks the Render API for every answer. If the API is asleep, the first question can take about a minute; the page says so and waits up to 90 seconds.

Good to know:
- **Community Cloud installs the whole `requirements.txt`,** including libraries only the API needs. That's slower to build but harmless.
- **Locally, nothing changes:** with no `API_URL` set, the page uses `http://127.0.0.1:8000/ask`.
- **Secrets stay out of the repo.** `.streamlit/secrets.toml`, for local secrets, is git-ignored.
- **The deployed app is public** and has no login. It only ever shows the synthetic documents.
