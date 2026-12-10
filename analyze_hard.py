import json
import os
import sys
from collections import defaultdict

QUESTIONS_FILE = "questions_hard.json"
RESULTS_FILE = "results_hard.json"
SCORES_FILE = "scores_hard.json"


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


def fmt_val(val, is_float=False):
    if val is None:
        return "N/A"
    return f"{val:.2f}s" if is_float else str(val)


def main():
    questions = load_json(QUESTIONS_FILE)
    results = load_json(RESULTS_FILE)
    scores = load_json(SCORES_FILE)

    equal_ids = []
    big_higher_ids = []
    small_higher_ids = []
    big_fixed_small_ids = []
    missing_ids = []

    category_stats = defaultdict(
        lambda: {"small_scores": [], "big_scores": [], "small_lats": [], "big_lats": []}
    )

    print("=== Question-by-Question Comparison ===")
    header = (
        f"{'ID':<4} {'Difficulty':<10} {'Category':<38} "
        f"{'Small':<6} {'Big':<6} {'Small Lat':<10} {'Big Lat':<10}"
    )
    print(header)
    print("-" * len(header))

    for q in questions:
        qid = q.get("id")
        diff = q.get("difficulty", "unknown")
        cat = q.get("category", "unknown")

        small_key = f"{qid}_small"
        big_key = f"{qid}_big"

        small_score = scores.get(small_key)
        big_score = scores.get(big_key)
        small_lat = results.get(small_key, {}).get("latency")
        big_lat = results.get(big_key, {}).get("latency")

        print(
            f"{str(qid):<4} {diff:<10} {cat:<38} "
            f"{fmt_val(small_score):<6} {fmt_val(big_score):<6} "
            f"{fmt_val(small_lat, True):<10} {fmt_val(big_lat, True):<10}"
        )

        if small_score is None or big_score is None or small_lat is None or big_lat is None:
            missing_ids.append(qid)
            continue

        category_stats[cat]["small_scores"].append(small_score)
        category_stats[cat]["big_scores"].append(big_score)
        category_stats[cat]["small_lats"].append(small_lat)
        category_stats[cat]["big_lats"].append(big_lat)

        if small_score == big_score:
            equal_ids.append(qid)
        elif big_score > small_score:
            big_higher_ids.append(qid)
        else:
            small_higher_ids.append(qid)

        if small_score < 5 and big_score == 5:
            big_fixed_small_ids.append(qid)

    print("\n=== Score Comparison Summary ===")
    print(f"Both models scored equally ({len(equal_ids)}): {equal_ids}")
    print(f"Big model scored higher   ({len(big_higher_ids)}): {big_higher_ids}")
    print(f"Small model scored higher ({len(small_higher_ids)}): {small_higher_ids}")
    print(f"Small < 5 and Big == 5    ({len(big_fixed_small_ids)}): {big_fixed_small_ids}")
    if missing_ids:
        print(f"Questions with missing data ({len(missing_ids)}): {missing_ids}")

    print("\n=== Category Breakdown ===")
    cat_header = (
        f"{'Category':<38} {'N':<4} {'Small Avg':<10} {'Big Avg':<10} "
        f"{'Score Diff':<11} {'Lat Diff (Big-Small)':<20}"
    )
    print(cat_header)
    print("-" * len(cat_header))

    for cat, s in category_stats.items():
        n = len(s["small_scores"])
        small_avg = sum(s["small_scores"]) / n
        big_avg = sum(s["big_scores"]) / n
        score_diff = big_avg - small_avg
        small_lat_avg = sum(s["small_lats"]) / n
        big_lat_avg = sum(s["big_lats"]) / n
        lat_diff = big_lat_avg - small_lat_avg
        print(
            f"{cat:<38} {n:<4} {small_avg:<10.2f} {big_avg:<10.2f} "
            f"{score_diff:+10.2f} {lat_diff:+19.2f}s"
        )

    print("\n=== Conclusion ===")
    if not big_fixed_small_ids and not small_higher_ids:
        print("Both models performed identically across all completed questions.")
    else:
        print(
            f"Out of {len(questions) - len(missing_ids)} completed questions, the models tied on "
            f"{len(equal_ids)} questions. The big model fixed the small model's mistakes on "
            f"{len(big_fixed_small_ids)} question(s) (IDs: {big_fixed_small_ids}), "
            f"while the small model actually outscored the big model on "
            f"{len(small_higher_ids)} question(s) (IDs: {small_higher_ids}). "
            "Because routing to the big model only improved "
            f"{len(big_fixed_small_ids)} question(s) and regressed on {len(small_higher_ids)}, "
            "a simple difficulty-based router would not yield large accuracy gains on this set without "
            "targeting the specific topic areas where the small model actually struggles."
        )


if __name__ == "__main__":
    main()
