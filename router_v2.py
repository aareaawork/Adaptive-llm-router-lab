import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from dotenv import load_dotenv
from groq import APIError, Groq, RateLimitError

load_dotenv()

MODELS = {
    "small": "openai/gpt-oss-20b",
    "big": "openai/gpt-oss-120b",
}

DEFAULT_OUTPUT_FILE = "router_results.json"

# High-confidence complex phrases (2 points each -> enough to route to big)
STRONG_BIG_SIGNALS = [
    "snapshot isolation",
    "write skew",
    "serializable",
    "mvcc",
    "two-phase commit",
    "cap theorem",
    "raft consensus",
    "consistent hashing",
    "memory-bandwidth",
    "kv cache",
    "c3 linearization",
    "three-valued logic",
    "amortized analysis",
    "dynamic programming",
    "np-complete",
    "b-tree",
    "lsm tree",
]

# Moderate complexity signals (1 point each -> need at least 2 points total for big)
MODERATE_BIG_SIGNALS = [
    "prove",
    "derivation",
    "derive",
    "uniqueness",
    "counterexample",
    "trade-off",
    "tradeoff",
    "compare and contrast",
    "step-by-step",
    "worst-case",
    "time complexity",
    "space complexity",
    "concurrency",
    "deadlock",
    "race condition",
    "distributed",
    "transaction",
    "isolation level",
    "transformer",
    "backpropagation",
    "bayes",
    "conditional probability",
    "expected value",
    "inclusion-exclusion",
    "recurrence",
    "edge case",
    "subtle bug",
]

SIMPLE_PREFIXES = (
    "what is ",
    "who wrote ",
    "when was ",
    "where is ",
    "define ",
    "convert ",
    "how many ",
    "what does ",
    "write a python function to ",
)

BIG_THRESHOLD = 2


def choose_model(question):
    """
    Select 'small' or 'big' using a simple 2-point complexity threshold.
    Returns (model_size, model_name, routing_reason).
    """
    text = question.strip()
    lower = text.lower()

    score = 0
    reasons = []

    # 1. Check strong domain/conceptual triggers (+2 points each)
    strong_matches = [kw for kw in STRONG_BIG_SIGNALS if kw in lower]
    if strong_matches:
        score += 2
        reasons.append(f"strong domain signal ({', '.join(strong_matches[:2])})")

    # 2. Fast-path clearly simple short questions when no strong signal matched
    if not strong_matches and len(text) <= 140 and text.count("?") <= 1:
        if lower.startswith(SIMPLE_PREFIXES):
            reason = "Short straightforward lookup/basic task; routing to small model."
            return "small", MODELS["small"], reason

    # 3. Check moderate reasoning/technical signals (+1 point per matched keyword, capped at 3)
    moderate_matches = [kw for kw in MODERATE_BIG_SIGNALS if kw in lower]
    if moderate_matches:
        score += min(len(moderate_matches), 3)
        reasons.append(f"reasoning/technical signals ({', '.join(moderate_matches[:3])})")

    # 4. Check structural complexity (+1 point each)
    if text.count("?") >= 2:
        score += 1
        reasons.append("multi-part question (2+ question marks)")

    if len(text) > 350:
        score += 1
        reasons.append(f"long prompt ({len(text)} chars)")

    if "\n1." in text or "\n- " in text:
        score += 1
        reasons.append("multi-constraint/list format")

    if score >= BIG_THRESHOLD:
        reason = f"Complexity score {score} >= {BIG_THRESHOLD}: {'; '.join(reasons)}."
        return "big", MODELS["big"], reason

    if reasons:
        reason = f"Complexity score {score} < {BIG_THRESHOLD} ({'; '.join(reasons)}); routing to small model."
    else:
        reason = "No complex reasoning or advanced conceptual signals; routing to small model."
    return "small", MODELS["small"], reason


def is_potentially_truncated(finish_reason, token_usage, max_tokens):
    """Return True only when finish_reason or token_usage shows length-limit evidence."""
    if finish_reason == "length":
        return True
    if token_usage and token_usage.get("completion_tokens") is not None:
        return token_usage["completion_tokens"] >= max_tokens
    return False


def save_result(record, path=DEFAULT_OUTPUT_FILE):
    """Append a router result record to a JSON list file safely."""
    history = []
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                history = data
            else:
                print(f"Warning: {path} did not contain a JSON list; starting a new list.")
        except json.JSONDecodeError as e:
            print(f"Error: Malformed JSON in {path}: {e}")
            sys.exit(1)

    history.append(record)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def ask_routed_model(question, max_tokens=3000):
    """Route a question, call the selected Groq model, and return the full record."""
    if not os.getenv("GROQ_API_KEY"):
        print("Error: GROQ_API_KEY is not set. Add it to your .env file or environment.")
        sys.exit(1)

    model_size, model_name, reason = choose_model(question)
    client = Groq()

    start = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": question}],
            max_tokens=max_tokens,
        )
    except RateLimitError:
        print("Error: Hit Groq rate limit. Please wait a moment and try again.")
        sys.exit(1)
    except APIError as e:
        print(f"Error: Groq API request failed: {e}")
        sys.exit(1)
    latency = round(time.perf_counter() - start, 3)

    answer = ""
    finish_reason = None
    if response.choices:
        finish_reason = getattr(response.choices[0], "finish_reason", None)
        if response.choices[0].message:
            answer = response.choices[0].message.content or ""

    if not answer.strip():
        print("Warning: The selected model returned an empty answer.")

    token_usage = None
    if getattr(response, "usage", None) is not None:
        token_usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        }

    potentially_truncated = is_potentially_truncated(finish_reason, token_usage, max_tokens)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "router_version": "v2",
        "question": question,
        "model_size": model_size,
        "chosen_model": model_name,
        "routing_reason": reason,
        "max_tokens": max_tokens,
        "finish_reason": finish_reason,
        "potentially_truncated": potentially_truncated,
        "answer": answer,
        "latency": latency,
        "token_usage": token_usage,
    }


def main():
    parser = argparse.ArgumentParser(description="Version 2 Selective Rule-Based LLM Router")
    parser.add_argument("-q", "--question", help="Question to route and answer")
    parser.add_argument("--max-tokens", type=int, default=3000, help="Max completion tokens (default: 3000)")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_FILE, help="Output JSON file (default: router_results.json)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the routing decision without calling the Groq API or saving results",
    )
    args = parser.parse_args()

    if args.max_tokens < 1:
        print("Error: --max-tokens must be at least 1.")
        sys.exit(1)

    question = args.question
    if not question:
        try:
            question = input("Enter your question: ").strip()
        except EOFError:
            question = ""

    if not question:
        print("Error: Question cannot be empty.")
        sys.exit(1)

    if args.dry_run:
        model_size, model_name, reason = choose_model(question)
        print(f"Chosen model  : {model_name} ({model_size})")
        print(f"Routing reason: {reason}")
        return

    record = ask_routed_model(question, max_tokens=args.max_tokens)
    save_result(record, path=args.output)

    print(f"Chosen model  : {record['chosen_model']} ({record['model_size']})")
    print(f"Routing reason: {record['routing_reason']}")
    print(f"Latency       : {record['latency']}s")
    if record["token_usage"]:
        print(f"Tokens        : {record['token_usage']}")
    if record.get("finish_reason"):
        print(f"Finish reason : {record['finish_reason']}")
    print(f"Saved to      : {args.output}")
    if record.get("potentially_truncated"):
        print("Warning: The response may have reached the completion token limit. Consider increasing --max-tokens.")
    print("\n=== Answer ===")
    print(record["answer"])


if __name__ == "__main__":
    main()
