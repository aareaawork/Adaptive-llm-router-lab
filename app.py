import streamlit as st

from app_logic import build_dataset_summary, explain_routing, run_playground_query
from router_v2 import (
    BIG_THRESHOLD,
    MODELS,
    MODERATE_BIG_SIGNALS,
    SIMPLE_PREFIXES,
    STRONG_BIG_SIGNALS,
)

st.set_page_config(
    page_title="Adaptive LLM Router Lab",
    page_icon="🧭",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card {
        background-color: #131A2A;
        border: 1px solid #243047;
        border-radius: 10px;
        padding: 1rem 1.2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Adaptive LLM Router Lab")
st.caption(
    f"Transparent query routing between **{MODELS['small']}** (Small) and **{MODELS['big']}** (Big) via Groq."
)

if "history" not in st.session_state:
    st.session_state.history = []
if "playground_prompt" not in st.session_state:
    st.session_state.playground_prompt = ""

tab_play, tab_bench, tab_rules = st.tabs(
    ["Live Router Playground", "Benchmark Dashboard", "Routing Transparency"]
)

# ---------------------------------------------------------------------------
# TAB 1: Live Router Playground
# ---------------------------------------------------------------------------
with tab_play:
    st.subheader("Live Router Playground")
    st.caption(
        "**Primary Mode: Auto Router V2 (Recommended)** — Automatically routes each query to Small or Big based on complexity."
    )

    c1, c2, c3 = st.columns(3)
    if c1.button("Sample: Simple Factual", width="stretch"):
        st.session_state.playground_prompt = "What is the capital city of Canada?"
    if c2.button("Sample: Python Debugging", width="stretch"):
        st.session_state.playground_prompt = (
            "Find all bugs in this function:\n"
            "def second_largest(nums):\n"
            "    first = second = 0\n"
            "    for x in nums:\n"
            "        if x > first:\n"
            "            second = first\n"
            "            first = x\n"
            "    return second"
        )
    if c3.button("Sample: Concurrency & DB", width="stretch"):
        st.session_state.playground_prompt = (
            "Explain Snapshot Isolation, write skew anomalies, and how Serializable Snapshot Isolation prevents them."
        )

    prompt = st.text_area(
        "Enter your prompt",
        key="playground_prompt",
        height=140,
        placeholder="Ask a factual, coding, math, or architecture question...",
    )

    with st.expander("Advanced Evaluation & Model Controls", expanded=False):
        mode_label = st.radio(
            "Execution Mode",
            [
                "Auto Router V2 — Recommended (Primary)",
                "Manual Small — Model Comparison / Baseline Testing (openai/gpt-oss-20b)",
                "Manual Big — Model Comparison / Baseline Testing (openai/gpt-oss-120b)",
                "Auto Router V1 — Older Implementation (Comparison Only)",
            ],
            index=0,
        )
        max_tokens = st.slider(
            "Max completion tokens",
            min_value=500,
            max_value=6000,
            value=3000,
            step=250,
        )

    mode_map = {
        "Auto Router V2 — Recommended (Primary)": "auto_v2",
        "Manual Small — Model Comparison / Baseline Testing (openai/gpt-oss-20b)": "manual_small",
        "Manual Big — Model Comparison / Baseline Testing (openai/gpt-oss-120b)": "manual_big",
        "Auto Router V1 — Older Implementation (Comparison Only)": "auto_v1",
    }
    selected_mode = mode_map[mode_label]

    # Live offline routing preview before user clicks Run
    if prompt.strip():
        if selected_mode.startswith("auto_"):
            ver = "v2" if selected_mode == "auto_v2" else "v1"
            preview = explain_routing(prompt, version=ver)
            st.info(
                f"**Routing Preview ({ver.upper()}):** `{preview['chosen_model']}` ({preview['model_size']}) — {preview['reason']}"
            )
        else:
            forced = MODELS["small"] if selected_mode == "manual_small" else MODELS["big"]
            forced_size = "small" if selected_mode == "manual_small" else "big"
            st.info(
                f"**Manual Override Preview:** `{forced}` ({forced_size}) — Selected via Advanced Evaluation & Model Controls."
            )

    if st.button("Run Query", type="primary"):
        if not prompt.strip():
            st.warning("Please enter a prompt before submitting.")
        else:
            with st.spinner("Calling selected Groq model..."):
                record, err = run_playground_query(prompt, mode=selected_mode, max_tokens=max_tokens)
            if err:
                st.error(err)
            else:
                st.session_state.history.insert(0, record)

    if st.session_state.history:
        latest = st.session_state.history[0]
        st.markdown("---")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Selected Model", latest["model_size"].upper())
        m2.metric("Latency", f"{latest['latency']:.2f}s")
        comp_tok = (
            latest["token_usage"]["completion_tokens"]
            if latest.get("token_usage")
            else "N/A"
        )
        m3.metric("Completion Tokens", comp_tok)
        m4.metric("Finish Reason", latest.get("finish_reason") or "N/A")

        st.caption(f"**Model ID:** `{latest['chosen_model']}` | **Routing Reason:** {latest['routing_reason']}")

        if latest.get("potentially_truncated"):
            st.warning(
                "Warning: The response may have reached the completion token limit. Consider increasing Max completion tokens."
            )
        if latest.get("log_warning"):
            st.warning(latest["log_warning"])

        st.markdown("### Model Response")
        st.markdown(latest["answer"] or "_Empty response returned._")

        if len(st.session_state.history) > 1:
            with st.expander(f"Session History ({len(st.session_state.history) - 1} earlier runs)"):
                for item in st.session_state.history[1:]:
                    st.markdown(
                        f"- **{item['model_size'].upper()}** (`{item['latency']}s`) — {item['question'][:90]}..."
                    )

    st.markdown("---")
    st.markdown("### Why These Modes Exist")
    st.markdown(
        """
- **Auto Router V2 — Recommended:** Automatically analyzes the incoming query and selects Small or Big based on the current routing rules. This is the main purpose of the project: users submit questions without having to decide which model to use.
- **Manual Small — Baseline Testing:** Forces the smaller model to answer every query. Useful for measuring its response quality, speed, and behavior against the router and the larger model.
- **Manual Big — Baseline Testing:** Forces the larger model to answer every query. Useful for comparing response quality, latency, and token usage against Small and evaluating whether automatic routing makes sensible choices.
- **Auto Router V1 — Previous Implementation:** Runs the earlier routing strategy. Kept for research and comparison so users can understand how the routing approach evolved from V1 to V2.
        """.strip()
    )

# ---------------------------------------------------------------------------
# TAB 2: Benchmark Dashboard
# ---------------------------------------------------------------------------
with tab_bench:
    st.subheader("Benchmark & Evaluation Explorer")

    dataset_choice = st.selectbox(
        "Select Benchmark Dataset",
        [
            "Router V2 Test Set (20 Qs) — Live Model Runs & Live-Judged Scores",
            "Hard Benchmark (20 Qs) — Live Model Runs + Offline Router V1 Simulation",
            "Baseline Benchmark (30 Qs) — Live Model Runs",
            "Benchmark V2 Ready Set (50 Qs) — Audited, Not Yet Run",
        ],
    )

    if dataset_choice.startswith("Router V2 Test"):
        summary, err = build_dataset_summary(
            "questions_router_test.json",
            "router_v2_live_results.json",
            "router_v2_live_scores.json",
            router_version="v2",
            is_simulated=False,
        )
        source_note = (
            "**Measurement Type:** Actual live Groq responses and `judge.py` scores for Small & Big; "
            "Router V2 metrics reuse the selected model's actual saved response/score without a 3rd API call."
        )
    elif dataset_choice.startswith("Hard Benchmark"):
        summary, err = build_dataset_summary(
            "questions_hard.json",
            "results_hard.json",
            "scores_hard.json",
            router_version="v1",
            is_simulated=True,
        )
        source_note = (
            "**Measurement Type:** Actual live Groq measurements for Small & Big; "
            "**Offline Simulation** for Router V1 (`router.py`) replaying saved results/scores."
        )
    elif dataset_choice.startswith("Baseline Benchmark"):
        summary, err = build_dataset_summary(
            "questions.json",
            "results.json",
            "scores.json",
            router_version=None,
            is_simulated=False,
        )
        source_note = "**Measurement Type:** Actual live Groq measurements for Small & Big (no router run)."
    else:
        summary, err = build_dataset_summary(
            "questions_router_benchmark_v2.json",
            None,
            None,
        )
        source_note = (
            "**Status:** Audited 50-question benchmark ready for live evaluation. "
            "No scores or latencies exist yet (no metrics fabricated)."
        )

    if err:
        st.error(err)
    elif summary["status"] == "not_run":
        st.info(source_note)
        c1, c2 = st.columns(2)
        c1.metric("Total Questions", summary["total_questions"])
        c2.metric("Evaluation Status", "Not Yet Run")
        st.markdown("#### Category Distribution")
        st.dataframe(
            [{"Category": k, "Questions": v} for k, v in summary["category_counts"].items()],
            width="stretch",
            hide_index=True,
        )
        st.markdown("#### Difficulty Distribution")
        st.dataframe(
            [{"Difficulty": k, "Questions": v} for k, v in summary["difficulty_counts"].items()],
            width="stretch",
            hide_index=True,
        )
    else:
        if summary["is_simulated"]:
            st.warning(source_note)
        else:
            st.info(source_note)

        cols = st.columns(4 if summary["router_version"] else 2)
        cols[0].metric(
            "Always Small (20B)",
            f"{summary['small_avg_score']:.3f} / 5",
            f"{summary['small_avg_latency']:.2f}s avg latency",
            delta_color="off",
        )
        cols[1].metric(
            "Always Big (120B)",
            f"{summary['big_avg_score']:.3f} / 5",
            f"{summary['big_avg_latency']:.2f}s avg latency",
            delta_color="off",
        )
        if summary["router_version"]:
            ver = summary["router_version"].upper()
            diff_small = summary["router_avg_score"] - summary["small_avg_score"]
            cols[2].metric(
                f"Router {ver}",
                f"{summary['router_avg_score']:.3f} / 5",
                f"{diff_small:+.3f} vs Small | {summary['router_avg_latency']:.2f}s avg",
                delta_color="off",
            )
            rc = summary["routing_counts"]
            cols[3].metric(
                "Routing Split",
                f"{rc['small']} Small / {rc['big']} Big",
                f"{summary['total_questions']} questions",
                delta_color="off",
            )

        st.markdown("#### Per-Category Performance")
        st.dataframe(summary["category_summary"], width="stretch", hide_index=True)

        with st.expander("Per-Question Breakdown"):
            st.dataframe(summary["rows"], width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# TAB 3: Routing Transparency
# ---------------------------------------------------------------------------
with tab_rules:
    st.subheader("Explainable Rule-Based Routing Inspector")
    st.write(
        "Inspect how **Router V2** (`router_v2.py`) scores a prompt before any API call is made. "
        f"A prompt routes to **Big** when its complexity score reaches **{BIG_THRESHOLD}** or higher."
    )

    inspect_text = st.text_area(
        "Test prompt for offline rule inspection (0 API calls)",
        value="Explain why MVCC in PostgreSQL avoids read/write locks and how VACUUM prevents wraparound.",
        height=100,
    )
    info = explain_routing(inspect_text, version="v2")

    if info["chosen_model"]:
        c1, c2, c3 = st.columns(3)
        c1.metric("Decision", info["model_size"].upper())
        c2.metric("Complexity Score", f"{info['score']} / {info['threshold']}")
        c3.metric("Fast-Path Simple Match", "Yes" if info["fast_path"] else "No")
        st.success(f"**Routing Reason:** {info['reason']}")

        d1, d2, d3 = st.columns(3)
        d1.write("**Strong Domain Signals (+2)**")
        d1.write(info["strong_matches"] or ["None"])
        d2.write("**Moderate Signals (+1 each, max 3)**")
        d2.write(info["moderate_matches"] or ["None"])
        d3.write("**Structural Signals (+1 each)**")
        d3.write(info["structural_signals"] or ["None"])

    st.markdown("---")
    r1, r2, r3 = st.columns(3)
    with r1:
        st.markdown("**Strong Big Signals (+2)**")
        st.code("\n".join(STRONG_BIG_SIGNALS), language="text")
    with r2:
        st.markdown("**Moderate Big Signals (+1)**")
        st.code("\n".join(MODERATE_BIG_SIGNALS), language="text")
    with r3:
        st.markdown("**Simple Fast-Path Prefixes**")
        st.code("\n".join(SIMPLE_PREFIXES), language="text")
