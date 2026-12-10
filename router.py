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

# Transparent rule-based keyword groups that indicate higher complexity
BIG_MODEL_RULES = [
    (
        "database/concurrency or distributed systems concept",
        [
            "snapshot isolation",
            "write skew",
            "serializable",
            "mvcc",
            "concurrency",
            "deadlock",
            "race condition",
            "cap theorem",
            "consensus",
            "distributed system",
            "isolation level",
            "three-valued logic",
        ],
    ),
    (
        "advanced technical or ML/architecture explanation",
        [
            "scaled dot-product",
            "attention",
            "softmax",
            "kv cache",
            "prefill",
            "memory-bandwidth",
            "backpropagation",
            "c3 linearization",
            "__mro__",
            "mro",
            "amortized",
            "ieee 754",
        ],
    ),
    (
        "multi-step proof, constraint reasoning, or advanced math",
        [
            "prove",
            "proof",
            "derive",
            "derivation",
            "uniqueness",
            "unique valid",
            "satisfying all",
            "constraints",
            "every possible outcome",
            "bayes",
            "expected number",
            "inclusion-exclusion",
            "modulo",
        ],
    ),
]


def choose_model(question):
    """
    Decide whether to route a question to the small or big model.
    Returns (model_size, model_name, routing_reason).
    """
    text = question.strip()
    lower = text.lower()

    # Rule 1: Check domain and reasoning keyword groups
    for rule_name, keywords in BIG_MODEL_RULES:
        matched = [kw for kw in keywords if kw in lower]
        if matched:
            reason = f"Matched {rule_name} ({', '.join(matched[:3])})."
            return "big", MODELS["big"], reason

    # Rule 2: Multi-part or long questions often require holding more context
    if text.count("?") >= 2:
        reason = "Multi-part question (2 or more question marks); routing to big model."
        return "big", MODELS["big"], reason

    if len(text) > 250:
        reason = f"Long prompt ({len(text)} chars) with likely multi-step detail; routing to big model."
        return "big", MODELS["big"], reason

    # Default: Use the faster, cheaper small model for straightforward tasks
    reason = "Straightforward factual, simple coding, or basic math query; routing to small model."
    return "small", MODELS["small"], reason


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


def is_potentially_truncated(finish_reason, token_usage, max_tokens):
    """Return True only when finish_reason or token_usage shows length-limit evidence."""
    if finish_reason == "length":
        return True
    if token_usage and token_usage.get("completion_tokens") is not None:
        return token_usage["completion_tokens"] >= max_tokens
    return False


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
    parser = argparse.ArgumentParser(description="Version 1 Rule-Based LLM Router")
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
        print(f"Chosen model : {model_name} ({model_size})")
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
