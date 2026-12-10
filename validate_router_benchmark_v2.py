import json
import os
import re
import sys
from collections import Counter

BENCHMARK_FILE = "questions_router_benchmark_v2.json"

VALID_DIFFICULTIES = {"easy", "medium", "hard", "very_hard"}
EXPECTED_CATEGORIES = {
    "DSA and algorithmic reasoning": 8,
    "Coding, debugging, and code tracing": 8,
    "Multi-step logical reasoning": 8,
    "Mathematical reasoning and probability": 8,
    "Database, concurrency, and distributed systems": 6,
    "Edge cases and problem-solving": 6,
    "Technical concepts and trade-off analysis": 6,
}
REQUIRED_FIELDS = {"id", "difficulty", "category", "question", "reference", "key_points"}


def tokenize(text):
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def jaccard_similarity(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main():
    if not os.path.exists(BENCHMARK_FILE):
        print(f"Error: {BENCHMARK_FILE} not found.")
        sys.exit(1)

    try:
        with open(BENCHMARK_FILE, encoding="utf-8") as f:
            questions = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: Malformed JSON in {BENCHMARK_FILE}: {e}")
        sys.exit(1)

    errors = []
    warnings = []

    if not isinstance(questions, list):
        print("Error: Root JSON must be a list.")
        sys.exit(1)

    if len(questions) != 50:
        errors.append(f"Expected 50 questions, found {len(questions)}.")

    ids = [q.get("id") for q in questions]
    if ids != list(range(1, 51)):
        errors.append("IDs must be unique and sequential from 1 to 50.")

    diff_counts = Counter()
    cat_counts = Counter()

    for idx, q in enumerate(questions, start=1):
        missing = REQUIRED_FIELDS - set(q.keys())
        if missing:
            errors.append(f"Item {idx} missing fields: {sorted(missing)}")
            continue

        qid = q["id"]
        diff = q["difficulty"]
        cat = q["category"]

        if diff not in VALID_DIFFICULTIES:
            errors.append(f"Q{qid}: invalid difficulty '{diff}'")
        else:
            diff_counts[diff] += 1

        if cat not in EXPECTED_CATEGORIES:
            errors.append(f"Q{qid}: unexpected category '{cat}'")
        else:
            cat_counts[cat] += 1

        for field in ("question", "reference"):
            val = q[field]
            if not isinstance(val, str) or not val.strip():
                errors.append(f"Q{qid}: '{field}' must be a non-empty string.")
            elif "placeholder" in val.lower() or "todo" in val.lower():
                errors.append(f"Q{qid}: '{field}' contains placeholder text.")

        kps = q["key_points"]
        if not isinstance(kps, list) or not kps or not all(isinstance(k, str) and k.strip() for k in kps):
            errors.append(f"Q{qid}: 'key_points' must be a non-empty list of non-empty strings.")
        elif any("placeholder" in k.lower() for k in kps):
            errors.append(f"Q{qid}: 'key_points' contains placeholder text.")

    for cat, expected in EXPECTED_CATEGORIES.items():
        actual = cat_counts[cat]
        if actual != expected:
            errors.append(f"Category '{cat}': expected {expected}, found {actual}.")

    # Check for duplicate or near-identical questions within the dataset
    token_sets = [(q.get("id"), tokenize(q.get("question", ""))) for q in questions]
    for i in range(len(token_sets)):
        id_a, tok_a = token_sets[i]
        for j in range(i + 1, len(token_sets)):
            id_b, tok_b = token_sets[j]
            sim = jaccard_similarity(tok_a, tok_b)
            if sim >= 0.70:
                warnings.append(f"High similarity ({sim:.2f}) between Q{id_a} and Q{id_b}")

    # Check against prior benchmark files if present
    for prior_file in ("questions.json", "questions_hard.json", "questions_router_test.json"):
        if os.path.exists(prior_file):
            with open(prior_file, encoding="utf-8") as f:
                prior_qs = json.load(f)
            prior_tokens = [(pq.get("id"), tokenize(pq.get("question", ""))) for pq in prior_qs]
            for qid, tok in token_sets:
                for pid, ptok in prior_tokens:
                    sim = jaccard_similarity(tok, ptok)
                    if sim >= 0.70:
                        warnings.append(f"High similarity ({sim:.2f}) between new Q{qid} and {prior_file} Q{pid}")

    print("=== Category Distribution ===")
    for cat in EXPECTED_CATEGORIES:
        print(f"  {cat:<48} {cat_counts[cat]}")

    print("\n=== Difficulty Distribution ===")
    for diff in ("easy", "medium", "hard", "very_hard"):
        print(f"  {diff:<12} {diff_counts[diff]}")

    print("\n=== Validation Result ===")
    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("Warnings: 0")

    if errors:
        print(f"Errors ({len(errors)}):")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    print("PASSED: All 50 questions passed structural, distribution, and uniqueness checks.")


if __name__ == "__main__":
    main()
