# Independent Audit Report: `questions_router_benchmark_v2.json`

> **Scope:** Offline audit of all 50 questions, reference answers, and `key_points` rubrics in `questions_router_benchmark_v2.json`. No live API calls were made and no existing files were modified.

---

## Executive Summary

Overall, `questions_router_benchmark_v2.json` is **high quality, well-balanced, and largely ready for live evaluation**, with **47 PASS**, **2 REVIEW** (minor difficulty-calibration notes), and **1 FAIL** (a factual error in Q4's failing-input example).

- **Ground truth:** 49/50 reference answers are mathematically, logically, and technically accurate. One reference (**Q4**) cites a counterexample (`nums = [1, 2], target = 5`) that actually passes on the buggy code; it should be replaced with `nums = [1, 2, 3], target = 5` (or `nums = [1], target = 5`).
- **Rubric fairness:** `key_points` consistently reward core correctness rather than verbosity or a single coding style, and intentionally underspecified questions (**Q20**, **Q41**) are properly justified without demanding unsupported assumptions.
- **Benchmark usefulness:** The mix of 10 `easy`, 13 `medium`, 13 `hard`, and 14 `very_hard` questions avoids the ceiling effect seen in the prior 20-question set while still testing whether a router keeps simple tasks on the small model.

---

## Critical Issues

1. **Q4 (`lower_bound` binary search debugging) — FAIL:**
   - **Issue:** The `reference` states: *"`nums = [1, 2], target = 5` returns `1` instead of `2`."* Running the buggy function on `[1, 2], target = 5` actually returns `2` because `mid = (0 + 1 + 1) // 2 = 1` executes `lo = mid + 1 = 2`, exiting the loop with `lo = 2`.
   - **Impact:** An LLM judge comparing against `reference` could penalize a model that correctly traces `[1, 2], target = 5` or gives a valid failing input like `[1, 2, 3], target = 5` (returns `2` instead of `3`) or `[1], target = 5` (returns `0` instead of `1`).
   - **Recommended fix:** Replace `nums = [1, 2], target = 5` in `reference` with `nums = [1, 2, 3], target = 5` (returns `2` instead of `3`) or `nums = [1], target = 5` (returns `0` instead of `1`).

---

## Manual Review List

- **Q4** *(Critical)*: Fix the `hi = len(nums) - 1` failing-input example in `reference`.
- **Q6** *(Review — calibration)*: Handshaking Lemma parity proof is 100% accurate, but is a standard textbook proof that both models may solve easily despite the `very_hard` label.
- **Q23** *(Review — calibration)*: Snail-in-a-30m-well is 100% accurate, but is a well-known riddle that may be memorized by both models despite the `very_hard` label.
- **Q20 & Q41** *(Verified PASS, optional spot-check)*: Both intentionally test insufficient-information detection. Verified that neither question has a hidden unique answer and that their `key_points` do not demand unsupported assumptions.

---

## Question-by-Question Audit

| ID | Verdict | Reference Correctness | Ambiguity / Assumptions | Key-Points Fairness | Recommended Correction |
|---:|:---:|---|---|---|---|
| 1 | PASS | Accurate (`O(n)`/`O(n)` vs `O(n log n)`/`O(1)` in-place) | Clear | Fair, allows Timsort/heapsort nuance | None |
| 2 | PASS | Accurate 3-node counterexample (`A->B:2, A->C:5, C->B:-4`) | Clear | Fair | None |
| 3 | PASS | Accurate (`{1,3,4}`, target `6`: 3 vs 2 coins) | Clear | Accepts any valid counterexample | None |
| 4 | **FAIL** | `mid` bug is accurate; `hi` example `[1,2], 5` is **wrong** (returns `2`) | Clear | `key_points` are fair | Fix `reference` example to `[1,2,3], 5` (returns `2` vs `3`) or `[1], 5` (returns `0` vs `1`) |
| 5 | PASS | Accurate (`O(n^2)` copies `n(n+1)/2`) | Explicitly excludes in-place optimization | Fair | None |
| 6 | REVIEW | Accurate Handshaking Lemma proof | Clear (`no self-loops` stated) | Fair | Optional: consider `hard` instead of `very_hard` |
| 7 | PASS | Accurate (fails on all-negative arrays, returns `0`) | Clear (`non-empty` stated) | Fair, accepts Kadane's fix | None |
| 8 | PASS | Accurate decision-tree lower bound & counting sort | Clear | Fair | None |
| 9 | PASS | Accurate `is_anagram` | Clear | Fair (`Counter` or `sorted`) | None |
| 10 | PASS | Accurate (`[5, 3, 1]`) | Clear | Fair | None |
| 11 | PASS | Accurate (`[[0,7,0], [0,7,0], [0,7,0]]`) | Clear | Fair | None |
| 12 | PASS | Accurate (`[4, 5]`) | Clear | Fair, allows multiple valid fixes | None |
| 13 | PASS | Accurate (`outer: 25`, `global: 10`) | Clear | Fair | None |
| 14 | PASS | Accurate (`[1, 4, 9, 16]`) | Clear | Fair | None |
| 15 | PASS | Accurate (all 3 bugs: `0` init, missing `elif`, `<2` distinct check) | Clear (`distinct` & `ValueError` stated) | Fair, 3 independent bugs + fix | None |
| 16 | PASS | Accurate (`['try','finally']`, `from_try`, `['try','except','finally']`, `from_except`) | Clear | Fair | None |
| 17 | PASS | Accurate (syllogism fallacy) | Clear | Fair | None |
| 18 | PASS | Accurate (`A, B, D, C`) | Clear | Fair | None |
| 19 | PASS | Accurate (`36` matches) | Clear | Fair | None |
| 20 | PASS | Accurate (insufficient info; `T` or `Q` can sit in seat 5) | Intentionally underspecified | Fair, no unsupported assumptions | None |
| 21 | PASS | Accurate (`X=Liar, Y=Truth-teller, Z=Liar`) | Clear | Fair | None |
| 22 | PASS | Accurate (`Cara` guilty) | Clear | Fair | None |
| 23 | REVIEW | Accurate (`Day 28`) | Clear | Fair | Optional: classic riddle may be memorized despite `very_hard` |
| 24 | PASS | Accurate (`C, D, F, E, A, B`), unique | Clear | Fair | None |
| 25 | PASS | Accurate (`$96`) | Clear | Fair | None |
| 26 | PASS | Accurate (`1/6`) | Clear | Fair | None |
| 27 | PASS | Accurate (`1/7`) | Clear | Fair | None |
| 28 | PASS | Accurate (`24`) | Clear | Fair | None |
| 29 | PASS | Accurate (`1/221`) | Clear | Fair | None |
| 30 | PASS | Accurate (`2/3`) | Clear | Fair | None |
| 31 | PASS | Accurate (`0.0`, 53-bit significand, ULP `2.0`) | Clear | Fair | None |
| 32 | PASS | Accurate (`6` flips) | Clear | Fair | None |
| 33 | PASS | Accurate (`WHERE` vs `HAVING`) | Clear | Fair | None |
| 34 | PASS | Accurate (lost update, `FOR UPDATE`, optimistic version) | Clear | Fair | None |
| 35 | PASS | Accurate (ABA problem & tagged pointers) | Clear | Fair | None |
| 36 | PASS | Accurate (in-memory session loss & Redis/JWT fixes) | Clear | Fair | None |
| 37 | PASS | Accurate (at-least-once redelivery & atomic DB idempotency key) | Clear | Fair | None |
| 38 | PASS | Accurate (2PC prepared-state blocking & Raft/Paxos failover) | Clear | Fair | None |
| 39 | PASS | Accurate (`ValueError`) | Clear | Fair | None |
| 40 | PASS | Accurate (binary64 representation, `isclose` vs `Decimal`) | Clear | Fair | None |
| 41 | PASS | Accurate (cannot isolate cause from timings alone) | Intentionally underspecified | Fair, reasonable diagnostics | None |
| 42 | PASS | Accurate (`OFFSET` drift, timestamp ties, `(created_at, id)` keyset) | Clear | Fair | None |
| 43 | PASS | Accurate (`1800, 1900, 2100, 2200`) | Clear (`inclusive` stated) | Fair | None |
| 44 | PASS | Accurate (read-miss vs write race) | Clear | Fair | None |
| 45 | PASS | Accurate (symmetric vs asymmetric & TLS) | Clear | Fair | None |
| 46 | PASS | Accurate (polling, webhooks, WebSockets) | Clear | Fair | None |
| 47 | PASS | Accurate (denormalization vs 3NF) | Clear | Fair | None |
| 48 | PASS | Accurate (write-through vs write-back) | Clear | Fair | None |
| 49 | PASS | Accurate (ROC-AUC vs PR-AUC on imbalanced data) | Clear | Fair | None |
| 50 | PASS | Accurate (Speculative Decoding vs Quantization) | Clear | Fair | None |

---

## Final Recommendation

**Ready after minor corrections** — fix the failing-input example in **Q4**'s `reference` (`nums = [1, 2], target = 5` $\rightarrow$ `nums = [1, 2, 3], target = 5` or `nums = [1], target = 5`), and optionally review whether **Q6** and **Q23** should remain `very_hard`. Once Q4 is corrected, the 50-question benchmark is ready for live evaluation.
