import argparse
import json
import os
import re
import sys
import time
from dotenv import load_dotenv
from groq import APIError, Groq, RateLimitError

from judge import JUDGE_MODEL, PROMPT as JUDGE_PROMPT, format_key_points
from router_v2 import MODELS, choose_model

load_dotenv()

DEFAULT_QUESTIONS_FILE = "questions_router_test.json"
DEFAULT_RESULTS_FILE = "router_v2_live_results.json"
DEFAULT_SCORES_FILE = "router_v2_live_scores.json"


def load_json(path, default=None):
    """Load JSON from a file with clear error handling."""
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


def save_json(path, data):
    """Safely write JSON to disk."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def avg(values):
    return round(sum(values) / len(values), 3) if values else 0.0


def get_retry_after_seconds(err):
    """Extract numeric Retry-After seconds from a Groq RateLimitError if present."""
    response = getattr(err, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        val = float(raw)
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


def call_with_rate_limit_retry(api_fn, label, initial_wait, max_retries, save_fn):
    """Run an API call with exponential backoff on RateLimitError."""
    for attempt in range(max_retries + 1):
        try:
            return api_fn()
        except RateLimitError as err:
            save_fn()
            if attempt >= max_retries:
                print(f"Rate limit persisted on {label} after {max_retries} retries. Progress saved; re-run to resume.")
                sys.exit(1)

            wait = initial_wait * (2 ** attempt)
            retry_after = get_retry_after_seconds(err)
            if retry_after is not None:
                wait = max(wait, retry_after)
                print(
                    f"Rate limit hit on {label} (retry {attempt + 1}/{max_retries}). "
                    f"Respecting retry-after ({retry_after:.1f}s); waiting {wait:.1f}s..."
                )
            else:
                print(
                    f"Rate limit hit on {label} (retry {attempt + 1}/{max_retries}). "
                    f"Waiting {wait:.1f}s..."
                )
            time.sleep(wait)
        except APIError as err:
            save_fn()
            print(f"API error on {label}: {err}. Progress saved; re-run to resume.")
            sys.exit(1)


def collect_model_responses(client, questions, results, results_path, max_tokens, initial_wait, max_retries, call_delay):
    """Call small and big models once per question, resuming from saved results."""
    for q in questions:
        qid = q["id"]
        for size, model_name in MODELS.items():
            key = f"{qid}_{size}"
            existing = results.get(key)
            if isinstance(existing, dict) and existing.get("answer") is not None:
                continue  # resume safely without regenerating valid answers

            print(f"Generating Q{qid} [{size}]...")
            start = time.perf_counter()
            response = call_with_rate_limit_retry(
                lambda m=model_name, txt=q["question"]: client.chat.completions.create(
                    model=m,
                    messages=[{"role": "user", "content": txt}],
                    max_tokens=max_tokens,
                ),
                label=f"Q{qid} [{size}]",
                initial_wait=initial_wait,
                max_retries=max_retries,
                save_fn=lambda: save_json(results_path, results),
            )
            latency = round(time.perf_counter() - start, 3)

            answer = ""
            finish_reason = None
            if response.choices:
                finish_reason = getattr(response.choices[0], "finish_reason", None)
                if response.choices[0].message:
                    answer = response.choices[0].message.content or ""

            token_usage = None
            if getattr(response, "usage", None) is not None:
                token_usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                }

            results[key] = {
                "id": qid,
                "difficulty": q.get("difficulty", "unknown"),
                "category": q.get("category", "unknown"),
                "model_size": size,
                "model": model_name,
                "answer": answer,
                "latency": latency,
                "finish_reason": finish_reason,
                "token_usage": token_usage,
            }
            save_json(results_path, results)
            print(f"Generated Q{qid} [{size}] {latency:.2f}s")
            if call_delay > 0:
                time.sleep(call_delay)


def judge_responses(client, questions_by_id, results, scores, scores_path, initial_wait, max_retries, call_delay):
    """Grade all saved model responses using judge.py's rubric and resume support."""
    for key, r in results.items():
        existing_score = scores.get(key)
        if isinstance(existing_score, int) and 1 <= existing_score <= 5:
            continue  # resume safely without overwriting valid scores

        qid = r.get("id")
        model_size = r.get("model_size", "unknown")
        if qid not in questions_by_id:
            print(f"Warning: {key} refers to unknown question id {qid}, skipping.")
            continue

        q = questions_by_id[qid]
        answer_text = r.get("answer") or "(empty)"
        prompt = JUDGE_PROMPT.format(
            question=q["question"],
            reference=q["reference"],
            key_points_section=format_key_points(q.get("key_points")),
            answer=answer_text,
        )

        print(f"Judging Q{qid} [{model_size}]...")
        resp = call_with_rate_limit_retry(
            lambda p=prompt: client.chat.completions.create(
                model=JUDGE_MODEL,
                messages=[{"role": "user", "content": p}],
                max_tokens=1000,
            ),
            label=f"judging Q{qid} [{model_size}]",
            initial_wait=initial_wait,
            max_retries=max_retries,
            save_fn=lambda: save_json(scores_path, scores),
        )

        text = resp.choices[0].message.content or ""
        match = re.search(r"[1-5]", text)
        if not match:
            print(f"Warning: {key} judge response had no 1-5 digit, skipping.")
            continue

        scores[key] = int(match.group())
        save_json(scores_path, scores)
        print(f"Judged {key}: {scores[key]}/5")
        if call_delay > 0:
            time.sleep(call_delay)


def summarize_results(questions, results, scores):
    """Compare Always Small, Always Big, and Router V2 using saved responses & scores."""
    small_scores, big_scores, router_scores = [], [], []
    small_lats, big_lats, router_lats = [], [], []
    routing_counts = {"small": 0, "big": 0}
    skipped = []

    print("\n=== Per-Question Results ===")
    header = (
        f"{'ID':<4} {'Diff':<8} {'Category':<33} {'Routed':<7} "
        f"{'Small':<12} {'Big':<12} {'Router V2':<12}"
    )
    print(header)
    print("-" * len(header))

    for q in questions:
        qid = q["id"]
        sk = f"{qid}_small"
        bk = f"{qid}_big"

        if sk not in results or bk not in results or sk not in scores or bk not in scores:
            skipped.append(qid)
            continue

        routed_size, _, _ = choose_model(q["question"])
        routing_counts[routed_size] += 1

        s_score, b_score = scores[sk], scores[bk]
        s_lat, b_lat = results[sk]["latency"], results[bk]["latency"]

        r_score = s_score if routed_size == "small" else b_score
        r_lat = s_lat if routed_size == "small" else b_lat

        small_scores.append(s_score)
        big_scores.append(b_score)
        router_scores.append(r_score)
        small_lats.append(s_lat)
        big_lats.append(b_lat)
        router_lats.append(r_lat)

        print(
            f"{qid:<4} {q.get('difficulty', ''):<8} {q.get('category', ''):<33} "
            f"{routed_size:<7} {f'{s_score} ({s_lat:.2f}s)':<12} "
            f"{f'{b_score} ({b_lat:.2f}s)':<12} {f'{r_score} ({r_lat:.2f}s)':<12}"
        )

    if not router_scores:
        print("No complete scored questions available to summarize.")
        return

    s_avg, b_avg, r_avg = avg(small_scores), avg(big_scores), avg(router_scores)
    print("\n=== Strategy Comparison ===")
    print(f"{'Strategy':<15} {'Avg Score':<12} {'Avg Latency':<12}")
    print("-" * 39)
    print(f"{'Always Small':<15} {s_avg:<12.3f} {avg(small_lats):<12.3f}s")
    print(f"{'Always Big':<15} {b_avg:<12.3f} {avg(big_lats):<12.3f}s")
    print(f"{'Router V2':<15} {r_avg:<12.3f} {avg(router_lats):<12.3f}s")

    print(f"\nRouter V2 score difference vs Always Small: {r_avg - s_avg:+.3f}")
    print(f"Router V2 score difference vs Always Big  : {r_avg - b_avg:+.3f}")
    print(f"Routing counts: small={routing_counts['small']}, big={routing_counts['big']}")
    if skipped:
        print(f"Skipped incomplete question IDs: {skipped}")


def main():
    parser = argparse.ArgumentParser(description="Live benchmark evaluation for Router V2.")
    parser.add_argument("--questions", default=DEFAULT_QUESTIONS_FILE, help="Test questions JSON file")
    parser.add_argument("--results", default=DEFAULT_RESULTS_FILE, help="Live results JSON file")
    parser.add_argument("--scores", default=DEFAULT_SCORES_FILE, help="Live scores JSON file")
    parser.add_argument("--max-tokens", type=int, default=3000, help="Max completion tokens (default: 3000)")
    parser.add_argument(
        "--initial-wait",
        type=float,
        default=30.0,
        help="Initial wait in seconds on rate limit before exponential backoff (default: 30)",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=4,
        help="Maximum retries per API call on rate limit (default: 4)",
    )
    parser.add_argument(
        "--call-delay",
        type=float,
        default=2.0,
        help="Delay in seconds between normal API calls (default: 2.0)",
    )
    args = parser.parse_args()

    if args.initial_wait < 1 or args.max_retries < 0 or args.call_delay < 0:
        print("Error: --initial-wait must be >= 1, and --max-retries / --call-delay must be >= 0.")
        sys.exit(1)

    if not os.getenv("GROQ_API_KEY"):
        print("Error: GROQ_API_KEY is not set. Add it to your .env file or environment.")
        sys.exit(1)

    questions = load_json(args.questions)
    questions_by_id = {q["id"]: q for q in questions}
    results = load_json(args.results, default={})
    scores = load_json(args.scores, default={})

    client = Groq()
    collect_model_responses(
        client,
        questions,
        results,
        args.results,
        args.max_tokens,
        args.initial_wait,
        args.max_retries,
        args.call_delay,
    )
    judge_responses(
        client,
        questions_by_id,
        results,
        scores,
        args.scores,
        args.initial_wait,
        args.max_retries,
        args.call_delay,
    )
    summarize_results(questions, results, scores)


if __name__ == "__main__":
    main()
