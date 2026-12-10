import argparse
import json
import os
import sys
import time
from dotenv import load_dotenv
from groq import Groq, RateLimitError

load_dotenv()

MODELS = {"small": "openai/gpt-oss-20b", "big": "openai/gpt-oss-120b"}


def load_json(path, default=None):
    """Load JSON from a file with clear error messages."""
    if not os.path.exists(path):
        if default is not None:
            return default
        print(f"Error: File not found: {path}")
        sys.exit(1)

    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: Malformed JSON in {path}: {e}")
        sys.exit(1)


def save_results(path, results):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description="Run benchmark questions against small and big models.")
    parser.add_argument("--questions", default="questions.json", help="Path to questions JSON file (default: questions.json)")
    parser.add_argument("--results", default="results.json", help="Path to results JSON file (default: results.json)")
    parser.add_argument("--max-tokens", type=int, default=1500, help="Max completion tokens per call (default: 1500)")
    args = parser.parse_args()

    questions = load_json(args.questions)
    if not isinstance(questions, list):
        print(f"Error: {args.questions} must contain a JSON list of questions.")
        sys.exit(1)

    results = load_json(args.results, default={})
    if not isinstance(results, dict):
        print(f"Error: {args.results} must contain a JSON object.")
        sys.exit(1)

    client = Groq()

    for q in questions:
        for name, model in MODELS.items():
            key = f"{q['id']}_{name}"
            if key in results:
                continue  # already done, resume safely

            start = time.perf_counter()
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": q["question"]}],
                    max_tokens=args.max_tokens,
                )
            except RateLimitError:
                print("Hit the rate limit. Progress is saved, run again later.")
                save_results(args.results, results)
                sys.exit(1)
            latency = time.perf_counter() - start

            answer = ""
            if response.choices and response.choices[0].message:
                answer = response.choices[0].message.content or ""

            if not answer.strip():
                print(f"Warning: Q{q['id']} [{name}] returned an empty answer.")

            completion_tokens = response.usage.completion_tokens if response.usage else None

            results[key] = {
                "id": q["id"],
                "difficulty": q["difficulty"],
                "model_size": name,
                "model": model,
                "answer": answer,
                "latency": round(latency, 3),
                "completion_tokens": completion_tokens,
            }
            save_results(args.results, results)
            print(f"Q{q['id']} [{name}] {latency:.2f}s")
            time.sleep(2)  # small pause to stay under per-minute limits

    print("Done!")


if __name__ == "__main__":
    main()
