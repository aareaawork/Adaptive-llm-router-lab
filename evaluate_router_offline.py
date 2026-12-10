import argparse
import json
import os
import sys
from collections import defaultdict

from router import choose_model


def load_json(path):
    """Load JSON from a file with clear error handling."""
    if not os.path.exists(path):
        print(f"Error: File not found: {path}")
        sys.exit(1)

    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: Malformed JSON in {path}: {e}")
        sys.exit(1)


def avg(values):
    return round(sum(values) / len(values), 3) if values else 0.0


def summarize_group(records):
    """Compute average score and latency for each of the three strategies."""
    return {
        "count": len(records),
        "always_small": {
            "avg_score": avg([r["small_score"] for r in records]),
            "avg_latency": avg([r["small_latency"] for r in records]),
        },
        "always_big": {
            "avg_score": avg([r["big_score"] for r in records]),
            "avg_latency": avg([r["big_latency"] for r in records]),
        },
        "router": {
            "avg_score": avg([r["router_score"] for r in records]),
            "avg_latency": avg([r["router_latency"] for r in records]),
        },
    }


def evaluate(questions, results, scores):
    """Simulate the router offline using saved results and scores."""
    evaluated = []
    skipped = []

    for q in questions:
        qid = q.get("id")
        question_text = q.get("question")
        if qid is None or not question_text:
            skipped.append({"id": qid, "reason": "Missing question id or text"})
            continue

        small_key = f"{qid}_small"
        big_key = f"{qid}_big"

        small_res = results.get(small_key)
        big_res = results.get(big_key)
        small_score = scores.get(small_key)
        big_score = scores.get(big_key)

        missing_parts = []
        if not isinstance(small_res, dict) or small_res.get("latency") is None:
            missing_parts.append(f"{small_key} result/latency")
        if not isinstance(big_res, dict) or big_res.get("latency") is None:
            missing_parts.append(f"{big_key} result/latency")
        if small_score is None:
            missing_parts.append(f"{small_key} score")
        if big_score is None:
            missing_parts.append(f"{big_key} score")

        if missing_parts:
            skipped.append({"id": qid, "reason": f"Missing {', '.join(missing_parts)}"})
            continue

        routed_size, routed_model, routing_reason = choose_model(question_text)
        if routed_size == "small":
            router_score = small_score
            router_latency = small_res["latency"]
        else:
            router_score = big_score
            router_latency = big_res["latency"]

        if small_score == big_score:
            choice_outcome = "same_score"
        elif (routed_size == "small" and small_score > big_score) or (
            routed_size == "big" and big_score > small_score
        ):
            choice_outcome = "higher_scoring"
        else:
            choice_outcome = "lower_scoring"

        evaluated.append(
            {
                "id": qid,
                "difficulty": q.get("difficulty", "unknown"),
                "category": q.get("category", "unknown"),
                "routed_size": routed_size,
                "routed_model": routed_model,
                "routing_reason": routing_reason,
                "small_score": small_score,
                "big_score": big_score,
                "router_score": router_score,
                "small_latency": small_res["latency"],
                "big_latency": big_res["latency"],
                "router_latency": router_latency,
                "choice_outcome": choice_outcome,
            }
        )

    return evaluated, skipped


def print_report(evaluated, skipped):
    if not evaluated:
        print("No questions could be evaluated.")
        return None

    print("=== Per-Question Comparison ===")
    header = (
        f"{'ID':<4} {'Diff':<10} {'Category':<40} {'Routed':<7} "
        f"{'Small':<12} {'Big':<12} {'Router':<12} {'Outcome':<14}"
    )
    print(header)
    print("-" * len(header))

    for r in evaluated:
        small_str = f"{r['small_score']} ({r['small_latency']:.2f}s)"
        big_str = f"{r['big_score']} ({r['big_latency']:.2f}s)"
        router_str = f"{r['router_score']} ({r['router_latency']:.2f}s)"
        print(
            f"{r['id']:<4} {r['difficulty']:<10} {r['category']:<40} "
            f"{r['routed_size']:<7} {small_str:<12} {big_str:<12} "
            f"{router_str:<12} {r['choice_outcome']:<14}"
        )

    overall = summarize_group(evaluated)
    small_count = sum(1 for r in evaluated if r["routed_size"] == "small")
    big_count = sum(1 for r in evaluated if r["routed_size"] == "big")

    same_count = sum(1 for r in evaluated if r["choice_outcome"] == "same_score")
    higher_count = sum(1 for r in evaluated if r["choice_outcome"] == "higher_scoring")
    lower_count = sum(1 for r in evaluated if r["choice_outcome"] == "lower_scoring")

    diff_vs_small = round(overall["router"]["avg_score"] - overall["always_small"]["avg_score"], 3)
    diff_vs_big = round(overall["router"]["avg_score"] - overall["always_big"]["avg_score"], 3)

    print("\n=== Overall Strategy Comparison ===")
    print(f"Evaluated questions: {overall['count']} (Skipped: {len(skipped)})")
    print(f"{'Strategy':<16} {'Avg Score':<12} {'Avg Latency':<12}")
    print("-" * 40)
    for name, label in [
        ("always_small", "Always Small"),
        ("always_big", "Always Big"),
        ("router", "Rule Router"),
    ]:
        s = overall[name]
        print(f"{label:<16} {s['avg_score']:<12.3f} {s['avg_latency']:<12.3f}s")

    print(f"\nRouter score difference vs Always Small: {diff_vs_small:+.3f}")
    print(f"Router score difference vs Always Big  : {diff_vs_big:+.3f}")

    print("\n=== Routing Counts & Decision Quality ===")
    print(f"Routed to small model: {small_count}")
    print(f"Routed to big model  : {big_count}")
    print(f"Both models tied     : {same_count}")
    print(f"Chose higher-scoring : {higher_count}")
    print(f"Chose lower-scoring  : {lower_count}")

    by_diff = defaultdict(list)
    by_cat = defaultdict(list)
    for r in evaluated:
        by_diff[r["difficulty"]].append(r)
        by_cat[r["category"]].append(r)

    print("\n=== Difficulty-Wise Comparison ===")
    print(f"{'Difficulty':<12} {'N':<4} {'Small':<16} {'Big':<16} {'Router':<16}")
    print("-" * 64)
    difficulty_summary = {}
    for diff in sorted(by_diff.keys()):
        s = summarize_group(by_diff[diff])
        difficulty_summary[diff] = s
        sm = f"{s['always_small']['avg_score']:.2f} ({s['always_small']['avg_latency']:.2f}s)"
        bg = f"{s['always_big']['avg_score']:.2f} ({s['always_big']['avg_latency']:.2f}s)"
        rt = f"{s['router']['avg_score']:.2f} ({s['router']['avg_latency']:.2f}s)"
        print(f"{diff:<12} {s['count']:<4} {sm:<16} {bg:<16} {rt:<16}")

    print("\n=== Category-Wise Comparison ===")
    print(f"{'Category':<40} {'N':<4} {'Small':<16} {'Big':<16} {'Router':<16}")
    print("-" * 92)
    category_summary = {}
    for cat in sorted(by_cat.keys()):
        s = summarize_group(by_cat[cat])
        category_summary[cat] = s
        sm = f"{s['always_small']['avg_score']:.2f} ({s['always_small']['avg_latency']:.2f}s)"
        bg = f"{s['always_big']['avg_score']:.2f} ({s['always_big']['avg_latency']:.2f}s)"
        rt = f"{s['router']['avg_score']:.2f} ({s['router']['avg_latency']:.2f}s)"
        print(f"{cat:<40} {s['count']:<4} {sm:<16} {bg:<16} {rt:<16}")

    if skipped:
        print("\n=== Skipped Questions ===")
        for item in skipped:
            print(f"- Q{item['id']}: {item['reason']}")

    return {
        "overall": overall,
        "score_diff_vs_small": diff_vs_small,
        "score_diff_vs_big": diff_vs_big,
        "routing_counts": {"small": small_count, "big": big_count},
        "decision_quality": {
            "same_score": same_count,
            "chose_higher_scoring": higher_count,
            "chose_lower_scoring": lower_count,
        },
        "by_difficulty": difficulty_summary,
        "by_category": category_summary,
        "per_question": evaluated,
        "skipped": skipped,
    }


def main():
    parser = argparse.ArgumentParser(description="Offline evaluation of router.py on saved hard benchmark results.")
    parser.add_argument("--questions", default="questions_hard.json", help="Questions JSON file")
    parser.add_argument("--results", default="results_hard.json", help="Saved model results JSON file")
    parser.add_argument("--scores", default="scores_hard.json", help="Saved judge scores JSON file")
    parser.add_argument("--output", default="router_evaluation.json", help="Output JSON file for evaluation report")
    parser.add_argument("--no-save", action="store_true", help="Print report without saving router_evaluation.json")
    args = parser.parse_args()

    questions = load_json(args.questions)
    results = load_json(args.results)
    scores = load_json(args.scores)

    evaluated, skipped = evaluate(questions, results, scores)
    report = print_report(evaluated, skipped)

    if report and not args.no_save:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print(f"\nSaved evaluation report to {args.output}")


if __name__ == "__main__":
    main()
