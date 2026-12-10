import argparse
import json
import os
import sys
from collections import defaultdict


def load_json(path):
    """Load JSON from a file with clear error messages."""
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
    parser = argparse.ArgumentParser(description="Summarize benchmark latency and scores by model and difficulty.")
    parser.add_argument("--results", default="results.json", help="Path to results JSON file (default: results.json)")
    parser.add_argument("--scores", default="scores.json", help="Path to scores JSON file (default: scores.json)")
    args = parser.parse_args()

    results = load_json(args.results)
    scores = load_json(args.scores)

    stats = defaultdict(lambda: {"lat": [], "score": []})
    for key, r in results.items():
        if key not in scores:
            continue
        for group in [(r["model_size"], r["difficulty"]), (r["model_size"], "ALL")]:
            stats[group]["lat"].append(r["latency"])
            stats[group]["score"].append(scores[key])

    if not stats:
        print("No matching scored results found.")
        return

    print(f"{'model':<8}{'difficulty':<12}{'count':<8}{'avg latency':<14}{'avg score':<10}")
    for (model, diff), s in sorted(stats.items()):
        count = len(s["score"])
        avg_lat = sum(s["lat"]) / count
        avg_score = sum(s["score"]) / count
        print(f"{model:<8}{diff:<12}{count:<8}{avg_lat:<14.2f}{avg_score:<10.2f}")


if __name__ == "__main__":
    main()
