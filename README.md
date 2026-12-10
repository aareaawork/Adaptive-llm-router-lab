# Adaptive LLM Router Lab

[![Streamlit App](https://img.shields.io/badge/Streamlit-Live%20Demo-FF4B4B?logo=streamlit&logoColor=white)](https://adaptive-llm-router-lab-cbg2jebwgmojb4ea6vewua.streamlit.app/)
[![GitHub Repository](https://img.shields.io/badge/GitHub-Repository-181717?logo=github&logoColor=white)](https://github.com/aareaawork/Adaptive-llm-router-lab)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

An explainable, rule-based LLM routing system and evaluation workbench that routes user queries between **`openai/gpt-oss-20b` (Small)** and **`openai/gpt-oss-120b` (Big)** on the Groq API, with a Streamlit UI for live testing, benchmark inspection, and routing transparency.

- **Live Demo:** https://adaptive-llm-router-lab-cbg2jebwgmojb4ea6vewua.streamlit.app/
- **GitHub:** https://github.com/aareaawork/Adaptive-llm-router-lab

---

## Project Overview

Not every query needs a large language model. Sending simple factual lookups or basic coding tasks to a 120B-parameter model adds latency and compute cost without improving answer quality, while sending complex debugging, concurrency, or multi-step reasoning tasks to a smaller model can hurt accuracy.

**Adaptive LLM Router Lab** centers on **Auto Router V2 (`router_v2.py`)**, a transparent rule-based router that scores incoming prompt complexity before making an API call—allowing you to inspect routing decisions, compare quality and latency against `Always Small` and `Always Big` baselines, and evaluate trade-offs using reproducible benchmarks.

---

## Architecture Overview

```mermaid
flowchart LR
    Q["User Query"] --> M{"Mode"}
    M -->|"Primary: Auto Router V2"| R["Router V2 Complexity Analysis<br/>(router_v2.py)"]
    R -->|"Score < 2 or Simple Fast-Path"| S["Small Model<br/>openai/gpt-oss-20b"]
    R -->|"Score >= 2"| B["Big Model<br/>openai/gpt-oss-120b"]
    M -.->|"Optional Evaluation Override<br/>(Advanced Controls)"| O["Manual Small / Manual Big / Router V1"]
    O --> S
    O --> B
    S --> G["Groq API"]
    B --> G
    G --> OUT["Response, Latency, Token Usage & Truncation Check"]
```

---

## Features

- **Live Router Playground (`app.py`):**
  - **Auto Router V2 (Primary Experience):** Automatically analyzes each prompt and routes it to Small or Big, displaying an offline routing preview before submission.
  - **Advanced Evaluation & Model Controls:** Collapsible controls for **Manual Small** and **Manual Big** (baseline comparison/testing) and **Auto Router V1** (legacy implementation kept for comparison).
  - **Execution Telemetry:** Displays selected model, routing reason, response latency, completion tokens, `finish_reason`, and token-limit truncation warnings, while logging runs locally to `router_results.json`.
- **Benchmark Dashboard:** Inspects saved model measurements, LLM-as-judge scores, per-category comparisons, and offline router simulations while clearly distinguishing live measurements from offline simulations and unrun datasets.
- **Routing Transparency:** Interactive offline rule inspector showing exact V2 complexity scores (`score / 2`), fast-path status, matched domain/reasoning signals, and structural triggers with zero API calls.
- **CLI & Evaluation Pipeline:** Scripts for running benchmarks (`run_all.py`), LLM-as-judge grading (`judge.py`), offline V1 simulation (`evaluate_router_offline.py`), live V2 evaluation with exponential backoff (`evaluate_router_v2.py`), and 50-question benchmark validation (`validate_router_benchmark_v2.py`).
- ## Application Screenshots

### Live Router Playground
The primary interface where users submit queries and Auto Router V2 selects the appropriate model.

![Live Router Playground](screenshots/playground.png)

### Playground — Actual Model Response
An example of the router selecting a model and generating a response.

![Playground Result](screenshots/playgroundresult.png)

### Benchmark Dashboard
Explore model comparisons, benchmark scores, latency measurements, and evaluation results.

![Benchmark Dashboard](screenshots/benchmark-dashboard.png)

---

## Project Structure

### Key Components
- **Application:** `app.py` (3-tab Streamlit UI), `app_logic.py` (routing inspection, Groq wrapper, dataset loaders), `.streamlit/config.toml` (dark theme)
- **Routing Implementations:** `router_v2.py` (primary V2 selective router), `router.py` (legacy V1 router)
- **Evaluation & Validation Scripts:** `run_all.py`, `judge.py`, `summary.py`, `analyze_hard.py`, `evaluate_router_offline.py`, `evaluate_router_v2.py`, `test_router_v2.py`, `validate_router_benchmark_v2.py`
- **Benchmark Datasets:** `questions.json` (30 Qs), `questions_hard.json` (20 Qs), `questions_router_test.json` (20 Qs), `questions_router_benchmark_v2.json` (50 Qs, audited and ready)
- **Saved Results:** `results.json`, `scores.json`, `results_hard.json`, `scores_hard.json`, `router_evaluation.json`, `router_v2_dry_run.json`, `router_v2_live_results.json`, `router_v2_live_scores.json`
- **Configuration & Documentation:** `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `router_benchmark_v2_design.md`, `router_benchmark_v2_audit.md`, `router_v2_analysis.md`

<details>
<summary>Full Repository File Tree (click to expand)</summary>

```text
├── app.py                              # Streamlit UI (Playground, Benchmark Dashboard, Transparency)
├── app_logic.py                        # Shared routing inspection, Groq call wrapper, and dataset loaders
├── .streamlit/config.toml              # Dark UI theme configuration
├── router.py                           # Version 1 rule-based router (keyword + length triggers)
├── router_v2.py                        # Version 2 selective router (2-point complexity threshold)
├── run_all.py                          # Benchmark runner with resume support
├── judge.py                            # LLM-as-judge scorer (1-5 rubric with key_points)
├── summary.py                          # Difficulty-grouped benchmark summary
├── analyze_hard.py                     # Per-question & category analysis for hard benchmark
├── evaluate_router_offline.py          # Offline simulator for Router V1 on saved hard results
├── evaluate_router_v2.py               # Live evaluator for Router V2 with rate-limit backoff
├── test_router_v2.py                   # Offline dry-run harness on questions_router_test.json
├── validate_router_benchmark_v2.py     # Structural & uniqueness validator for the 50-Q V2 benchmark
├── questions.json                      # 30-question baseline benchmark (easy/medium/hard)
├── questions_hard.json                 # 20-question hard/very_hard benchmark
├── questions_router_test.json          # 20-question Router V2 test set
├── questions_router_benchmark_v2.json  # 50-question audited benchmark (ready, not yet run)
├── results.json / scores.json          # Baseline benchmark results & scores
├── results_hard.json / scores_hard.json# Hard benchmark results & scores
├── router_evaluation.json              # Saved offline V1 simulation report
├── router_v2_dry_run.json              # Saved V2 dry-run routing decisions
├── router_v2_live_results.json         # Router V2 test set live model responses
├── router_v2_live_scores.json          # Router V2 test set live judge scores
├── router_benchmark_v2_design.md       # Design doc for the 50-question V2 benchmark
├── router_benchmark_v2_audit.md        # Offline quality audit report for the 50-question benchmark
├── router_v2_analysis.md               # Analysis of the 20-question Router V2 live evaluation
├── compare.py / inspect_answers.py / judge_test.py / list_models.py / test_call.py  # Early exploration scripts
├── requirements.txt                    # Python dependencies
├── .env.example                        # Environment variable template
└── .gitignore                          # Excludes .env, venv/, __pycache__/, and router_results.json
```

</details>

---

## Technologies Used
- **Python 3**
- **Groq Python SDK (`groq`)** — inference for `openai/gpt-oss-20b` and `openai/gpt-oss-120b`
- **Streamlit (`streamlit`)** — interactive dark-mode UI and `AppTest` support
- **python-dotenv (`python-dotenv`)** — local `.env` environment loading

---

## Available Routing Strategies

1. **Auto Router V2 (`router_v2.py` — Primary):** Uses a 2-point complexity threshold (`BIG_THRESHOLD = 2`):
   - **Strong domain signals (`+2` points if matched):** Deep systems/architecture/algorithmic phrases (`STRONG_BIG_SIGNALS`, e.g., `snapshot isolation`, `write skew`, `mvcc`, `consistent hashing`, `dynamic programming`, `np-complete`, `kv cache`) route to `big`.
   - **Simple fast-path (`small`):** If no strong signal matched, length is `<= 140` chars, `?` count is `<= 1`, and the prompt starts with a lookup/basic prefix (`SIMPLE_PREFIXES`, e.g., `what is `, `define `, `how many `, `write a python function to `), it routes immediately to `small`.
   - **Moderate signals (`+1` each, capped at `3`):** Reasoning/technical keywords (`MODERATE_BIG_SIGNALS`, e.g., `derive`, `time complexity`, `concurrency`, `trade-off`, `conditional probability`, `edge case`).
   - **Structural signals (`+1` each):** Multi-part (`2+` `?`), long prompt (`> 350` chars), or numbered/bulleted list (`\n1.` or `\n- `).
   - Routes to `openai/gpt-oss-120b` (`big`) when `score >= 2`; otherwise routes to `openai/gpt-oss-20b` (`small`).
2. **Auto Router V1 (`router.py` — Legacy):** Routes to `big` on any single `BIG_MODEL_RULES` keyword match, `2+` `?`, or prompt length `> 250` chars; otherwise defaults to `small`.
3. **Manual Override (Playground Advanced Controls):** Forces `Small` or `Big` for baseline comparison and testing.

---

## Local Setup (Windows PowerShell)

1. **Clone the repository:**
   ```powershell
   git clone https://github.com/aareaawork/Adaptive-llm-router-lab.git
   cd Adaptive-llm-router-lab
   ```

2. **Create a virtual environment:**
   ```powershell
   python -m venv venv
   ```

3. **Activate the virtual environment:**
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

4. **Install requirements:**
   ```powershell
   pip install -r requirements.txt
   ```

5. **Copy `.env.example` to `.env`:**
   ```powershell
   Copy-Item .env.example .env
   ```

6. **Configure `GROQ_API_KEY` locally:**
   Open `.env` and set your key:
   ```env
   GROQ_API_KEY=your_actual_groq_api_key
   ```
   > **Security Warning:** Never commit `.env` to Git or share your API key publicly. `.gitignore` already excludes `.env`.

7. **Launch the Streamlit app:**
   ```powershell
   streamlit run app.py
   ```

### Offline Validation & Analysis Commands (No API Calls)

Validate the 50-question V2 benchmark dataset:
```powershell
python validate_router_benchmark_v2.py
```

Run the offline Router V1 simulation on saved hard benchmark results:
```powershell
python evaluate_router_offline.py --no-save
```

Inspect per-question and per-category hard benchmark results:
```powershell
python analyze_hard.py
```

Run the dry-run Router V2 test on `questions_router_test.json`:
```powershell
python test_router_v2.py
```

---

## Benchmark Methodology & Existing Results

All model answers are graded on a **1–5** scale by `judge.py` (`openai/gpt-oss-120b`) against reference answers and `key_points` checklists.

### Key Findings
- **Ceiling-effect limitations:** On the initial 30-question baseline and both 20-question evaluations, `openai/gpt-oss-20b` and `openai/gpt-oss-120b` tied at `5/5` on almost every question (`30/30` baseline, `18/20` hard, `19/20` V2 test).
- **Router V2 quality & latency:** On its 20-question test set (`questions_router_test.json`), Router V2 matched `Always Small`'s average score (`4.800`), was `0.339s` slower on average than `Always Small` (`3.503s` vs `3.164s`), and was `1.260s` faster than `Always Big` (`3.503s` vs `4.763s`).
- **Next benchmark pending:** The audited 50-question `questions_router_benchmark_v2.json` has **not yet been run** against live models.

### Detailed Results Table

| Dataset | Questions | Always Small (20B) | Always Big (120B) | Router | Notes |
|---|---:|---:|---:|---:|---|
| **Baseline (`questions.json`)** | 30 | `5.00` (1.11s) | `5.00` (1.59s) | — | Both models saturated at 5/5 |
| **Hard (`questions_hard.json`)** | 20 | `4.750` (3.478s) | `4.850` (3.713s) | V1 Offline Sim: `4.850` (4.079s) | 18 ties; Big > Small on Q19; Small > Big on Q6 |
| **Router V2 Test (`questions_router_test.json`)** | 20 | `4.800` (3.164s) | `4.800` (4.763s) | V2 Live Reuse: `4.800` (3.503s) | 19/20 tied at 5/5; Q11 underspecified (both 1/5) |
| **Benchmark V2 (`questions_router_benchmark_v2.json`)** | 50 | Not yet run | Not yet run | — | Audited & validated; designed to reduce ceiling effects |

---

## Honest Limitations & Future Improvements
- **No Proven Accuracy Gain Yet:** Because of the ceiling effect on the 20-question benchmarks, **the rule-based router has not conclusively demonstrated superiority over Always Small**.
- **Next Steps:**
  1. Run the audited 50-question `questions_router_benchmark_v2.json` to measure real `Small` vs `Big` score deltas across categories.
  2. Refine routing rules (or evaluate a lightweight classifier only if benchmark data justifies it) based on observed per-category performance.
  3. Add automated unit tests for `judge.py` and `run_all.py` resume paths.
