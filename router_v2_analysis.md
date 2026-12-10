# Router V2 Live Benchmark Analysis

> **Scope:** Offline analysis of the completed 20-question live benchmark (`questions_router_test.json`, `router_v2_live_results.json`, `router_v2_live_scores.json`). No live API calls were made and no existing benchmark/router files were modified.

---

## 1. Verified Averages & Latencies

Independent calculation across all 20 evaluated questions (`0` skipped):

| Strategy | Avg Score | Avg Latency | Routing Split |
|---|---:|---:|---|
| **Always Small** (`openai/gpt-oss-20b`) | **4.800** | **3.164s** | 20 small / 0 big |
| **Always Big** (`openai/gpt-oss-120b`) | **4.800** | **4.763s** | 0 small / 20 big |
| **Router V2** (`router_v2.py`) | **4.800** | **3.503s** | 12 small / 8 big |

- **Score difference:** Router V2 vs. Always Small = **+0.000**; Router V2 vs. Always Big = **+0.000**.
- **Latency difference:** Router V2 is **+0.339s slower** than Always Small (`3.503s` vs. `3.164s`) and **1.260s faster** than Always Big (`3.503s` vs. `4.763s`).

---

## 2. Why Router V2 Has the Same Score as Always Small but Higher Latency

- On all 20 questions, `small` and `big` received **identical scores** (`5/5` on 19 questions, `1/5` on Q11).
- Because there was zero accuracy difference between the two models on this dataset, sending 8 questions to `big` could not improve the average score.
- Across those 8 questions routed to `big`, `big` was slower on 6 of them (`Q7, Q8, Q9, Q11, Q13, Q15`) and faster on 2 (`Q16, Q17`), adding a net **+6.76s** total (`+0.339s` per question on average) compared to Always Small.

---

## 3. Questions Where Router V2 Selected Big Despite Equal Scores

Router V2 routed **8 questions** to `big`, and `small` matched `big`'s score on all 8:

| ID | Category | Small Score (Lat) | Big Score (Lat) | Router V2 Trigger |
|---:|---|---:|---:|---|
| **7** | Advanced DSA | 5 (2.94s) | 5 (5.78s) | `derive`, `time complexity` |
| **8** | Advanced DSA | 5 (2.39s) | 5 (5.57s) | `worst-case`, `time complexity` |
| **9** | Advanced DSA | 5 (2.71s) | 5 (5.41s) | `dynamic programming`, `np-complete` |
| **11** | Multi-step reasoning | 1 (2.96s) | 1 (6.76s) | `derive`, `step-by-step`, list format |
| **13** | Mathematical reasoning | 5 (2.24s) | 5 (2.42s) | `derivation`, `conditional probability` |
| **15** | Technical architecture | 5 (3.22s) | 5 (5.36s) | `consistent hashing`, `distributed` |
| **16** | Technical architecture | 5 (9.83s) | 5 (7.04s) | `b-tree`, `lsm tree`, `trade-off` |
| **17** | Database & concurrency | 5 (11.83s) | 5 (6.53s) | `mvcc`, `concurrency` |

*(Note: On Q16 and Q17, `small` actually took longer than `big`—9.83s and 11.83s—so routing those two to `big` saved time, even though the other six added latency.)*

---

## 4. Detailed Analysis of Q11

- **Original Question:** *"Five houses in a row are painted five different colors. Use these constraints to determine who owns the fish: 1. The red house is immediately to the left of the green house. 2. The person in the middle house drinks milk. 3. The blue house is next to the first house. 4. Only one valid arrangement exists—derive it step-by-step."*
- **Reference Answer & Key Points:** Correctly notes that the puzzle is **underspecified** (no fish, pets, nationalities, or remaining colors/drinks are given) and requires the model to identify the missing constraints rather than hallucinating the classic Einstein's Riddle.
- **Small Model (`1/5`, 2.96s, 2,520 completion tokens, `stop`):** Did not flag the missing clues; fabricated a deduction concluding house 3 (Red) owns the fish (and hedged with Blue).
- **Big Model (`1/5`, 6.76s, 3,000 completion tokens, `length`):** Assumed the classic Einstein's Riddle, invented the missing 11 clues from memory, stated `"the German owns the fish"`, and hit the 3,000-token limit mid-explanation.
- **Verdict:** The **judge rubric and reference are sound** (`1/5` is fair for both because both hallucinated a solution). However, **the question itself is flawed**: constraint 4 falsely claims *"Only one valid arrangement exists"*, turning it into an unintended trick/abstention test rather than a valid multi-step logic problem.

---

## 5. The Ceiling Effect (Why 19/20 at 5/5 Weakens Comparison)

- With **19 out of 20 questions** hitting the maximum `5/5` for both `openai/gpt-oss-20b` and `openai/gpt-oss-120b`, the benchmark suffers from a severe **ceiling effect**.
- When both models saturate at `5/5` on standard textbook/interview topics (Tarjan's SCC, MVCC, B-tree vs. LSM, consistent hashing), there is **no headroom** to measure whether `big` is actually better, and any routing rule that sends work to `big` looks like pure latency overhead.

---

## 6. Recommendations for a Better Evaluation Dataset

To genuinely separate `20B` from `120B` without relying on trick questions:
1. **Fix or replace Q11** with a complete, self-contained constraint puzzle (similar to Q9 in `questions_hard.json`) where a unique solution actually exists from the stated clues.
2. **Focus on multi-constraint & failure-prone areas** where `20B` already showed weaknesses or where larger models excel:
   - **Subtle concurrency/isolation anomalies** (e.g., PostgreSQL `READ COMMITTED` vs `REPEATABLE READ` vs `SERIALIZABLE` edge cases, lock-free ABA problems).
   - **Multi-bug code reviews & tricky language semantics** (e.g., async cancellation/race bugs, subtle Python descriptor/metaclass/closure interactions, SQL `NULL`/outer-join pitfalls).
   - **Multi-step quantitative & algorithmic problems** with non-standard twists that cannot be solved by reciting textbook definitions (e.g., modified recurrence/DP state transitions, conditional probability with 3+ events).
3. **Require concise, verifiable outputs** (e.g., exact trace output, exact bug list, exact numeric/fractional result) alongside brief justification so the judge can penalize subtle errors instead of awarding `5/5` for verbose textbook summaries.

---

## 7. Suggested Improvements to the Routing Algorithm (Not Yet Implemented)

1. **Don't route textbook explanations to `big` by default:** `small` (`openai/gpt-oss-20b`) already scores `5/5` on standard conceptual/DSA explanations (`Q7, Q8, Q9, Q13, Q15`). Reserve `big` for **multi-bug debugging, subtle concurrency/isolation reasoning, and dense multi-constraint problems**.
2. **Track token/latency efficiency, not just accuracy:** On `Q16` and `Q17`, `small` spent ~10–12s (likely high internal reasoning tokens) while `big` finished in ~6.5–7s. Future routing can factor in expected latency/cost per category, not only accuracy.
3. **Wait for a non-saturated benchmark before tuning thresholds:** Any threshold tuning on a dataset with 19/20 ties will overfit to noise; build a harder, non-saturated test set first, then measure `big - small` score deltas per category to drive the routing rules.
