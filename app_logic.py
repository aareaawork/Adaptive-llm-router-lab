import json
import os
import time
from collections import defaultdict
from datetime import datetime, timezone

from dotenv import load_dotenv
from groq import APIError, Groq, RateLimitError

from router import BIG_MODEL_RULES as V1_RULES
from router import choose_model as choose_model_v1
from router_v2 import (
    BIG_THRESHOLD,
    MODELS,
    MODERATE_BIG_SIGNALS,
    SIMPLE_PREFIXES,
    STRONG_BIG_SIGNALS,
    choose_model as choose_model_v2,
    is_potentially_truncated,
    save_result,
)

load_dotenv()


def safe_load_json(path):
    """Load a JSON file safely, returning (data, error_message)."""
    if not os.path.exists(path):
        return None, f"File not found: {path}"
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except json.JSONDecodeError as e:
        return None, f"Malformed JSON in {path}: {e}"


def explain_routing(question, version="v2"):
    """
    Return a transparent breakdown of how a question is routed without calling any API.
    """
    text = (question or "").strip()
    lower = text.lower()

    if not text:
        return {
            "model_size": None,
            "chosen_model": None,
            "reason": "Enter a prompt to see routing details.",
            "score": 0,
            "threshold": BIG_THRESHOLD,
            "strong_matches": [],
            "moderate_matches": [],
            "structural_signals": [],
            "fast_path": False,
        }

    if version == "v1":
        size, model, reason = choose_model_v1(text)
        matched_v1 = [
            f"{name}: {', '.join(kws)}"
            for name, keywords in V1_RULES
            if (kws := [k for k in keywords if k in lower])
        ]
        return {
            "model_size": size,
            "chosen_model": model,
            "reason": reason,
            "score": None,
            "threshold": None,
            "strong_matches": matched_v1,
            "moderate_matches": [],
            "structural_signals": [
                s
                for s in [
                    "2+ question marks" if text.count("?") >= 2 else None,
                    f"length {len(text)} > 250" if len(text) > 250 else None,
                ]
                if s
            ],
            "fast_path": False,
        }

    # Version 2 transparent breakdown mirroring router_v2.choose_model
    size, model, reason = choose_model_v2(text)
    strong_matches = [kw for kw in STRONG_BIG_SIGNALS if kw in lower]
    moderate_matches = [kw for kw in MODERATE_BIG_SIGNALS if kw in lower]

    fast_path = (
        not strong_matches
        and len(text) <= 140
        and text.count("?") <= 1
        and lower.startswith(SIMPLE_PREFIXES)
    )

    structural_signals = []
    if text.count("?") >= 2:
        structural_signals.append(f"Multi-part ({text.count('?')} question marks, +1)")
    if len(text) > 350:
        structural_signals.append(f"Long prompt ({len(text)} chars > 350, +1)")
    if "\n1." in text or "\n- " in text:
        structural_signals.append("Multi-constraint/list format (+1)")

    score = 0
    if strong_matches:
        score += 2
    if not fast_path:
        score += min(len(moderate_matches), 3)
        score += len(structural_signals)

    return {
        "model_size": size,
        "chosen_model": model,
        "reason": reason,
        "score": score,
        "threshold": BIG_THRESHOLD,
        "strong_matches": strong_matches,
        "moderate_matches": moderate_matches,
        "structural_signals": structural_signals,
        "fast_path": fast_path,
    }


def run_playground_query(question, mode="auto_v2", max_tokens=3000, log_file="router_results.json"):
    """
    Execute a live Groq API call for the playground.
    mode: 'auto_v2', 'auto_v1', 'manual_small', or 'manual_big'.
    Returns (record_dict, error_message). Never exposes API keys or calls sys.exit().
    """
    text = (question or "").strip()
    if not text:
        return None, "Please enter a non-empty question."

    if not os.getenv("GROQ_API_KEY"):
        return None, "GROQ_API_KEY is not set. Add it to your .env file and restart the app."

    if mode == "manual_small":
        model_size, model_name = "small", MODELS["small"]
        reason = "Manual override: user selected Small model."
    elif mode == "manual_big":
        model_size, model_name = "big", MODELS["big"]
        reason = "Manual override: user selected Big model."
    elif mode == "auto_v1":
        model_size, model_name, reason = choose_model_v1(text)
    else:
        model_size, model_name, reason = choose_model_v2(text)

    client = Groq()
    start = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": text}],
            max_tokens=max_tokens,
        )
    except RateLimitError:
        return None, "Groq rate limit reached. Please wait a moment before retrying."
    except APIError as e:
        return None, f"Groq API error: {e}"
    except Exception as e:
        return None, f"Unexpected error calling Groq: {e}"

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

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "question": text,
        "model_size": model_size,
        "chosen_model": model_name,
        "routing_reason": reason,
        "max_tokens": max_tokens,
        "finish_reason": finish_reason,
        "potentially_truncated": is_potentially_truncated(finish_reason, token_usage, max_tokens),
        "answer": answer,
        "latency": latency,
        "token_usage": token_usage,
    }

    try:
        save_result(record, path=log_file)
    except Exception as e:
        record["log_warning"] = f"Could not save to {log_file}: {e}"

    return record, None


def _avg(vals):
    return round(sum(vals) / len(vals), 3) if vals else None


def build_dataset_summary(questions_path, results_path, scores_path, router_version=None, is_simulated=False):
    """
    Build a verified summary from existing benchmark JSON files without fabricating metrics.
    """
    questions, q_err = safe_load_json(questions_path)
    if q_err:
        return None, q_err

    results, r_err = safe_load_json(results_path) if results_path else (None, None)
    scores, s_err = safe_load_json(scores_path) if scores_path else (None, None)

    if results_path and r_err:
        return None, r_err
    if scores_path and s_err:
        return None, s_err

    # Unrun dataset (e.g., questions_router_benchmark_v2.json)
    if results is None or scores is None:
        cat_counts = defaultdict(int)
        diff_counts = defaultdict(int)
        for q in questions:
            cat_counts[q.get("category", "uncategorized")] += 1
            diff_counts[q.get("difficulty", "unknown")] += 1
        return {
            "status": "not_run",
            "total_questions": len(questions),
            "category_counts": dict(cat_counts),
            "difficulty_counts": dict(diff_counts),
        }, None

    rows = []
    by_cat = defaultdict(list)
    routing_counts = {"small": 0, "big": 0}

    for q in questions:
        qid = q["id"]
        sk, bk = f"{qid}_small", f"{qid}_big"
        if sk not in results or bk not in results or sk not in scores or bk not in scores:
            continue

        s_score, b_score = scores[sk], scores[bk]
        s_lat, b_lat = results[sk]["latency"], results[bk]["latency"]

        routed_size = None
        routing_reason = None
        r_score = None
        r_lat = None

        if router_version == "v1":
            routed_size, _, routing_reason = choose_model_v1(q["question"])
        elif router_version == "v2":
            routed_size, _, routing_reason = choose_model_v2(q["question"])

        if routed_size:
            routing_counts[routed_size] += 1
            r_score = s_score if routed_size == "small" else b_score
            r_lat = s_lat if routed_size == "small" else b_lat

        row = {
            "id": qid,
            "difficulty": q.get("difficulty", "unknown"),
            "category": q.get("category", "general"),
            "routed_size": routed_size,
            "routing_reason": routing_reason,
            "small_score": s_score,
            "big_score": b_score,
            "router_score": r_score,
            "small_latency": s_lat,
            "big_latency": b_lat,
            "router_latency": r_lat,
        }
        rows.append(row)
        by_cat[row["category"]].append(row)

    category_summary = []
    for cat, items in sorted(by_cat.items()):
        entry = {
            "Category": cat,
            "Count": len(items),
            "Small Avg Score": _avg([x["small_score"] for x in items]),
            "Big Avg Score": _avg([x["big_score"] for x in items]),
            "Small Avg Latency (s)": _avg([x["small_latency"] for x in items]),
            "Big Avg Latency (s)": _avg([x["big_latency"] for x in items]),
        }
        if router_version:
            entry["Router Avg Score"] = _avg([x["router_score"] for x in items])
            entry["Router Avg Latency (s)"] = _avg([x["router_latency"] for x in items])
        category_summary.append(entry)

    return {
        "status": "evaluated",
        "is_simulated": is_simulated,
        "router_version": router_version,
        "total_questions": len(rows),
        "small_avg_score": _avg([r["small_score"] for r in rows]),
        "big_avg_score": _avg([r["big_score"] for r in rows]),
        "router_avg_score": _avg([r["router_score"] for r in rows]) if router_version else None,
        "small_avg_latency": _avg([r["small_latency"] for r in rows]),
        "big_avg_latency": _avg([r["big_latency"] for r in rows]),
        "router_avg_latency": _avg([r["router_latency"] for r in rows]) if router_version else None,
        "routing_counts": routing_counts if router_version else None,
        "category_summary": category_summary,
        "rows": rows,
    }, None
