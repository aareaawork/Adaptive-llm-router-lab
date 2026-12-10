# Router Benchmark V2 Design

## 1. Motivation & Evaluation Goals
Previous 20-question benchmarks (`questions_hard.json` and `questions_router_test.json`) suffered from a strong **ceiling effect**, where both `openai/gpt-oss-20b` (`small`) and `openai/gpt-oss-120b` (`big`) scored `5/5` on 18–19 out of 20 questions. That made it impossible to tell which tasks genuinely benefit from routing to `big` and which tasks `small` handles just as well.

`questions_router_benchmark_v2.json` is a 50-question, self-contained benchmark designed to:
- **Eliminate the ceiling effect** on hard/very-hard tasks by testing bug-hunting, boundary conditions, counterexamples, numerical precision, concurrency races, and formal proofs.
- **Keep easy & medium questions** so a router can still be evaluated on whether it avoids over-routing simple tasks to `big`.
- **Test honesty under insufficient information** (`Q20`, `Q41`) with explicit, fair rubrics—without introducing broken/contradictory puzzles.

---

## 2. Category Distribution (50 Questions)

| Category | Count | IDs | Focus |
|---|---:|---|---|
| DSA and algorithmic reasoning | 8 | 1–8 | Complexity trade-offs, Dijkstra/greedy counterexamples, binary search off-by-one bugs, Kadane boundary cases, proofs |
| Coding, debugging, and code tracing | 8 | 9–16 | Python implementation, shallow copy, list-mutation iteration, `nonlocal`, generator binding, multi-bug functions, `try/except/else/finally` |
| Multi-step logical reasoning | 8 | 17–24 | Syllogisms, ordering, tournament invariants, insufficient info (`Q20`), truth-tellers/liars, contradiction elimination, 6-seat constraint puzzle |
| Mathematical reasoning and probability | 8 | 25–32 | Percentages, dice/card probability, Legendre's formula, Bertrand's box, IEEE 754 ULP precision, Markov expected flips (`HH`) |
| Database, concurrency, and distributed systems | 6 | 33–38 | `WHERE` vs `HAVING`, lost updates, ABA problem, stateless session bug, idempotency keys, 2PC blocking |
| Edge cases and problem-solving | 6 | 39–44 | `int("3.14")`, float vs `Decimal`, insufficient perf diagnostics (`Q41`), keyset pagination, Gregorian leap years, cache-aside race |
| Technical concepts and trade-off analysis | 6 | 45–50 | Symmetric vs asymmetric crypto, polling/webhooks/WebSockets, denormalization, write-through vs write-back, PR-AUC vs ROC-AUC, speculative decoding vs quantization |

---

## 3. Difficulty Distribution

| Difficulty | Count | Purpose |
|---|---:|---|
| `easy` | 10 | Verify the router keeps straightforward tasks on `small` for lower latency/cost |
| `medium` | 13 | Test common pitfalls (greedy counterexamples, shallow copy, lost updates, float precision) |
| `hard` | 13 | Test multi-step debugging, conditional probability, ABA/pagination edge cases, trade-offs |
| `very_hard` | 14 | Test formal proofs, multi-bug functions, IEEE 754 ULP loss, 2PC blocking, cache races, speculative decoding |

---

## 4. Compatibility & Ground Truth Standards
- Uses the exact schema (`id`, `difficulty`, `category`, `question`, `reference`, `key_points`) compatible with `judge.py`.
- Every mathematical calculation, logic puzzle, and Python snippet was verified locally before finalizing the reference answers.
- Intentionally underspecified prompts (`Q20`, `Q41`) explicitly state what cannot be concluded and reward identifying missing information.
