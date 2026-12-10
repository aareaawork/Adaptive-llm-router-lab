import argparse
import json
import os
import sys

from router_v2 import choose_model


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


def main():
    parser = argparse.ArgumentParser(description="Dry-run test for router_v2.py on a test question set.")
    parser.add_argument(
        "--questions",
        default="questions_router_test.json",
        help="Path to test questions JSON file (default: questions_router_test.json)",
    )
    parser.add_argument(
        "--output",
        default="router_v2_dry_run.json",
        help="Output JSON file for routing decisions (default: router_v2_dry_run.json)",
    )
    args = parser.parse_args()

    questions = load_json(args.questions)
    if not isinstance(questions, list):
        print(f"Error: {args.questions} must contain a JSON list.")
        sys.exit(1)

    decisions = []
    counts = {"small": 0, "big": 0}

    print(f"{'ID':<4} {'Category':<34} {'Routed':<7} {'Routing Reason'}")
    print("-" * 100)

    for q in questions:
        qid = q.get("id")
        cat = q.get("category", "unknown")
        text = q.get("question", "")
        if not text:
            print(f"{str(qid):<4} {cat:<34} {'SKIP':<7} Missing question text")
            continue

        model_size, model_name, reason = choose_model(text)
        counts[model_size] += 1

        print(f"{str(qid):<4} {cat:<34} {model_size:<7} {reason}")
        decisions.append(
            {
                "id": qid,
                "difficulty": q.get("difficulty"),
                "category": cat,
                "question": text,
                "model_size": model_size,
                "chosen_model": model_name,
                "routing_reason": reason,
            }
        )

    print("\n=== Routing Summary ===")
    print(f"Total questions : {len(decisions)}")
    print(f"Routed to small : {counts['small']}")
    print(f"Routed to big   : {counts['big']}")

    output_data = {
        "questions_file": args.questions,
        "counts": counts,
        "total": len(decisions),
        "decisions": decisions,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"Saved decisions to {args.output}")


if __name__ == "__main__":
    main()
