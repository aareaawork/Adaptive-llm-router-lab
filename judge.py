import argparse
import json
import os
import re
import sys
import time
from dotenv import load_dotenv
from groq import Groq, RateLimitError

load_dotenv()

JUDGE_MODEL = "openai/gpt-oss-120b"

PROMPT = """You are grading an answer to a question.

Question: {question}
Reference (what a correct answer should contain): {reference}{key_points_section}
Answer to grade: {answer}

Score the answer from 1 to 5 for correctness and completeness compared to the reference:
5 = Correct answer, all important key points covered, no material errors.
4 = Correct answer with a minor missing detail.
3 = Partially correct, but misses a significant point or has a notable reasoning flaw.
2 = Major errors, only limited correct understanding.
1 = Completely incorrect or irrelevant.
Ignore style and length. Reply with ONLY the single digit."""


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


def save_scores(path, scores):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scores, f, indent=2)


def format_key_points(key_points):
    if not key_points:
        return ""
    lines = "\n".join(f"- {point}" for point in key_points)
    return f"\nKey points required for a full-credit answer:\n{lines}"


def main():
    parser = argparse.ArgumentParser(description="Grade model answers using an LLM judge.")
    parser.add_argument("--questions", default="questions.json", help="Path to questions JSON file (default: questions.json)")
    parser.add_argument("--results", default="results.json", help="Path to results JSON file (default: results.json)")
    parser.add_argument("--scores", default="scores.json", help="Path to scores JSON file (default: scores.json)")
    args = parser.parse_args()

    question_list = load_json(args.questions)
    if not isinstance(question_list, list):
        print(f"Error: {args.questions} must contain a JSON list of questions.")
        sys.exit(1)
    questions = {q["id"]: q for q in question_list}

    results = load_json(args.results)
    if not isinstance(results, dict):
        print(f"Error: {args.results} must contain a JSON object.")
        sys.exit(1)

    scores = load_json(args.scores, default={})
    if not isinstance(scores, dict):
        print(f"Error: {args.scores} must contain a JSON object.")
        sys.exit(1)

    client = Groq()

    for key, r in results.items():
        if key in scores:
            continue  # already graded, resume safely

        q_id = r.get("id")
        if q_id not in questions:
            print(f"Warning: {key} refers to unknown question id {q_id}, skipping.")
            continue

        q = questions[q_id]
        answer = r.get("answer")
        if not answer or not str(answer).strip():
            print(f"Warning: {key} has a missing or empty answer, grading as '(empty)'.")
            answer_text = "(empty)"
        else:
            answer_text = answer

        prompt = PROMPT.format(
            question=q["question"],
            reference=q["reference"],
            key_points_section=format_key_points(q.get("key_points")),
            answer=answer_text,
        )

        try:
            resp = client.chat.completions.create(
                model=JUDGE_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1000,
            )
        except RateLimitError:
            print("Hit the rate limit. Progress saved, run again later.")
            save_scores(args.scores, scores)
            sys.exit(1)

        text = resp.choices[0].message.content or ""
        match = re.search(r"[1-5]", text)
        if not match:
            print(f"{key}: couldn't read a score, skipping")
            continue

        scores[key] = int(match.group())
        save_scores(args.scores, scores)
        print(f"{key}: {scores[key]}")
        time.sleep(2)

    print("Done!")


if __name__ == "__main__":
    main()
