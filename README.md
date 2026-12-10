# Adaptive LLM Router Lab

An explainable, rule-based LLM routing system and evaluation workbench that routes user queries between **`openai/gpt-oss-20b` (Small)** and **`openai/gpt-oss-120b` (Big)** on the Groq API, with a Streamlit UI for live testing, benchmark inspection, and routing transparency.

## What an Adaptive LLM Router Does
Not every query needs a large model. An adaptive LLM router inspects incoming prompts and sends straightforward tasks (simple facts, basic coding, simple math) to a faster, smaller model while reserving the larger model for complex reasoning, debugging, or deep conceptual questions—aiming to balance answer quality, latency, and cost.

---

## Features
- **Live Router Playground (`app.py`):** Enter a prompt, preview the routing decision offline, run it against Groq (or manually override `Small` / `Big`), inspect latency, completion tokens, `finish_reason`, and token-limit truncation warnings.
- **Benchmark Dashboard:** Explore actual saved model measurements, LLM-as-judge scores, per-category breakdowns, and offline router simulations without fabricating missing metrics.
- **Routing Transparency:** Inspect exact V2 complexity scores, matched domain/reasoning keywords, and structural signals before any API call is made.
- **CLI & Evaluation Pipeline:** Modular scripts for running benchmarks (`run_all.py`), LLM-as-judge grading (`judge.py`), offline simulation (`evaluate_router_offline.py`), live evaluation with exponential backoff (`evaluate_router_v2.py`), and dataset validation (`validate_router_benchmark_v2.py`).

---

## Architecture & Project Structure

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
├── router_v2_live_results.json         # Router V2 test set live model responses
└── router_v2_live_scores.json          # Router V2 test set live judge scores
```

---

## Technologies Used
- **Python 3**
- **Groq Python SDK** (`groq`) — inference for `openai/gpt-oss-20b` and `openai/gpt-oss-120b`
- **Streamlit** (`streamlit`) — interactive dark-mode dashboard & playground
- **python-dotenv** (`python-dotenv`) — local `.env` secret management

---

## Available Routing Strategies
1. **Router V2 (`router_v2.py` — Default):** Uses a 2-point complexity threshold (`BIG_THRESHOLD = 2`).
   - Short straightforward lookups/tasks (`<= 140` chars, `<= 1` `?`, simple prefixes) fast-path to `small`.
   - Strong domain/systems phrases (e.g., `snapshot isolation`, `mvcc`, `consistent hashing`, `dynamic programming`) score `+2` and route to `big`.
   - Moderate reasoning/technical terms (`derive`, `time complexity`, `concurrency`, `trade-off`, etc.) and structural signals (`2+` `?`, length `> 350`, numbered lists) score `+1` each, requiring at least 2 signals to route to `big`.
2. **Router V1 (`router.py` — Legacy):** Routes to `big` on any single keyword group match, `2+` `?`, or length `> 250` chars.
3. **Manual Override (UI only):** Force `Small` or `Big` in the Playground for direct side-by-side comparison.

---

## Local Setup (Windows PowerShell)

1. **Create and activate a virtual environment** (or activate your existing `venv`):
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure your Groq API key securely:**
   Copy `.env.example` to `.env` and add your key (never commit `.env` to Git):
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env`:
   ```env
   GROQ_API_KEY=your_actual_groq_api_key
   ```

## Run the Streamlit App

With your virtual environment active:
```powershell
streamlit run app.py
```

## Run Offline Validation & Analysis (No API Calls)

```powershell
python validate_router_benchmark_v2.py
python evaluate_router_offline.py --no-save
python analyze_hard.py
python test_router_v2.py
```

---

## Benchmark Methodology & Existing Results

All model answers are graded on a **1–5** scale by `judge.py` (`openai/gpt-oss-120b`) against reference answers and `key_points` checklists.

| Dataset | Questions | Always Small (20B) | Always Big (120B) | Router | Notes |
|---|---:|---:|---:|---:|---|
| **Baseline (`questions.json`)** | 30 | `5.00` (1.11s) | `5.00` (1.59s) | — | Both models saturated at 5/5 |
| **Hard (`questions_hard.json`)** | 20 | `4.750` (3.478s) | `4.850` (3.713s) | V1 Offline Sim: `4.850` (4.079s) | 18 ties; Big > Small on Q19; Small > Big on Q6 |
| **Router V2 Test (`questions_router_test.json`)** | 20 | `4.800` (3.164s) | `4.800` (4.763s) | V2 Live Reuse: `4.800` (3.503s) | 19/20 tied at 5/5; Q11 underspecified (both 1/5) |
| **Benchmark V2 (`questions_router_benchmark_v2.json`)** | 50 | Not yet run | Not yet run | — | Audited & validated; designed to reduce ceiling effects |

---

## Honest Limitations & Future Improvements
- **Ceiling Effect on Existing 20-Question Sets:** Both `openai/gpt-oss-20b` and `openai/gpt-oss-120b` scored `5/5` on almost every question in the initial 20- and 30-question benchmarks, leaving very little headroom to separate model capabilities.
- **No Proven Accuracy Gain Yet:** Because of that ceiling effect, **the rule-based router has not conclusively demonstrated superiority over Always Small** on existing benchmarks (matching Always Small's `4.800` score on the V2 test set with slightly higher latency `+0.339s`, while saving `1.260s` vs Always Big).
- **Next Steps:**
  1. Run the audited 50-question `questions_router_benchmark_v2.json` to measure real `Small` vs `Big` divergence across categories.
  2. Refine routing rules (or evaluate a lightweight classifier only if data justifies it) based on observed per-category score deltas.
  3. Add unit tests for `judge.py` and `run_all.py` resume paths.
