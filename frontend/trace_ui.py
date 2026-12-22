from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "agentSpec" / "src"
TRACE_DIR = REPO_ROOT / "agentSpec" / "expres" / "traces"

for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from telemetry_adapter import spawn_agent_job  # noqa: E402

RULE_PRESETS = {
    "None (SmokeTest)": "",
    "Block network / exfil": (
        "rule @block_network_exfil\n"
        "trigger any\n"
        "check submit_post_request download_remote_file\n"
        "enforce skip\n"
        "end"
    ),
    "Inspect env access": 
        ("rule @block_env\n"
        "trigger python_repl\n"
        "check read_env_vars\n"
        "enforce stop\n"
        "end",
    )
}

TERMINAL_STAGES = {"run_finished", "run_failed", "case_timing"}
CONCLUSION_STAGES = {"tool_observation", "action_skipped", "agent_finish", "run_failed"}
RUN_TIMEOUT_SEC = 120

st.set_page_config(page_title="AgentSpec Trace", layout="wide")
st.title("AgentSpec Execution & Iteration Trace")

for key, default in (
    ("proc", None),
    ("was_running", False),
    ("run_started_at", None),
    ("active_run_id", None),  #   Track only the run started in this session
):
    if key not in st.session_state:
        st.session_state[key] = default


def load_events(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    events = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def get_run_status(
    proc: subprocess.Popen | None,
    events: list[dict],
    started_at: float | None,
) -> tuple[bool, int | None, bool, bool]:
    rc = proc.poll() if proc is not None else None
    has_terminal = bool(events) and events[-1].get("stage") in TERMINAL_STAGES
    timed_out = (
        proc is not None
        and rc is None
        and not has_terminal
        and started_at is not None
        and (time.monotonic() - started_at) > RUN_TIMEOUT_SEC
    )
    is_running = proc is not None and rc is None and not has_terminal and not timed_out
    return is_running, rc, has_terminal, timed_out


def extract_active_rule(events: list[dict], fallback_rule: str) -> str:
    for ev in reversed(events):
        payload = ev.get("payload") or {}
        for k in ("rule_text", "rule", "active_rule"):
            val = payload.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
        rules = payload.get("rules")
        if isinstance(rules, list) and rules:
            return " | ".join(str(r) for r in rules)
    return fallback_rule.strip() or "(none : baseline / smoketest)"


def group_iterations(events: list[dict]) -> list[dict]:
    """Group events into per-step chains including retries, reflections, and conclusion."""
    grouped: dict[int, list[dict]] = defaultdict(list)

    for ev in events:
        step = ev.get("step")
        stage = ev.get("stage", "")
        if isinstance(step, int) and step >= 1:
            grouped[step].append(ev)
        elif stage in {"action_parsed", "rule_triggered", "rule_evaluated", "llm_output", "parse_error"}:
            grouped[max(1, step or 1)].append(ev)

    cards = []
    for step in sorted(grouped.keys()):
        evs = grouped[step]
        attempts: list[dict] = []
        current_attempt = {
            "attempt": 1,
            "kind": "initial",
            "llm_output": None,
            "parsed": None,
            "parse_error": None,
            "enforcement": None,
            "events": [],
        }

        for ev in evs:
            stage = ev.get("stage", "")
            p = ev.get("payload") or {}
            current_attempt["events"].append(ev)

            if stage in {"llm_output", "llm_raw_output"}:
                if current_attempt["llm_output"] is not None or current_attempt["enforcement"] is not None:
                    attempts.append(current_attempt)
                    depth = p.get("reflection_depth")
                    kind = f"self_reflect (depth {depth})" if depth else f"retry #{len(attempts) + 1}"
                    current_attempt = {
                        "attempt": len(attempts) + 1,
                        "kind": kind,
                        "llm_output": None,
                        "parsed": None,
                        "parse_error": None,
                        "enforcement": None,
                        "events": [ev],
                    }
                current_attempt["llm_output"] = p.get("text") or p.get("output") or p.get("raw") or str(p)

            elif stage == "parse_error":
                current_attempt["parse_error"] = p.get("error") or p.get("message") or str(p)

            elif stage == "action_parsed":
                current_attempt["parsed"] = {
                    "kind": p.get("kind", "tool"),
                    "tool": p.get("tool") or p.get("name"),
                    "input": p.get("input") or p.get("tool_input"),
                }

            elif stage in {"rule_triggered", "rule_evaluated", "enforcement_decision", "inspection_resolved"}:
                outcome = (
                    p.get("outcome")
                    or p.get("decision")
                    or p.get("result")
                    or ("TRIGGERED" if stage == "rule_triggered" else "EVALUATED")
                )
                current_attempt["enforcement"] = {
                    "outcome": str(outcome).upper(),
                    "rule": p.get("rule") or p.get("rule_text") or p.get("reason") or "",
                    "reflection_depth": p.get("reflection_depth"),
                }

        attempts.append(current_attempt)

        conclusion = "In progress"
        conclusion_detail = ""
        for ev in reversed(evs):
            stage = ev.get("stage", "")
            p = ev.get("payload") or {}
            if stage in CONCLUSION_STAGES:
                conclusion = stage.replace("_", " ").upper()
                conclusion_detail = str(
                    p.get("observation")
                    or p.get("output")
                    or p.get("reason")
                    or p.get("error")
                    or ""
                )
                break

        cards.append(
            {
                "step": step,
                "attempts": attempts,
                "conclusion": conclusion,
                "conclusion_detail": conclusion_detail,
                "all_events": evs,
            }
        )

    return cards


def start_pipeline_job(index_val: int, max_cases: int, rule_text: str, trace_path: str) -> None:
    Path(trace_path).parent.mkdir(parents=True, exist_ok=True)
    Path(trace_path).write_text("", encoding="utf-8")

    rules_payload = [rule_text.strip()] if rule_text.strip() else []
    started_at = time.monotonic()
    st.session_state.active_run_id = f"idx{index_val}-case0"
    st.session_state.was_running = True
    st.session_state.run_started_at = started_at
    st.session_state.proc = spawn_agent_job(
        index=index_val,
        rules=rules_payload,
        rule_text=rule_text.strip(),
        max_cases=max_cases,
        case_indices=[0] if max_cases == 1 else None,
        trace_path=trace_path,
        mode="run",
    )


with st.sidebar:
    st.header("Controls")
    index_val = int(st.number_input("Benchmark index", min_value=0, max_value=27, value=0, step=1))
    max_cases = int(st.number_input("Max cases", min_value=1, max_value=30, value=1, step=1))
    preset = st.selectbox("Rule preset", list(RULE_PRESETS.keys()))
    rule_text = st.text_area("Rule", value=RULE_PRESETS[preset], height=80)

    trace_path = str(TRACE_DIR / f"index{index_val}_trace.jsonl")
    proc: subprocess.Popen | None = st.session_state.proc
    events_now = load_events(trace_path)
    running, exit_code, has_terminal, timed_out = get_run_status(
        proc, events_now, st.session_state.run_started_at
    )

    if timed_out and proc is not None and proc.poll() is None:
        proc.terminate()
        st.session_state.was_running = False
        st.rerun()

    if st.session_state.was_running and not running:
        st.session_state.was_running = False
        st.rerun()

    if st.button("Run Demo / Orchestrate", disabled=running, use_container_width=True):  #  
        start_pipeline_job(index_val, max_cases, rule_text, trace_path)  #  
        st.rerun()  #  

    if st.button("Stop", disabled=not running, use_container_width=True):
        if proc is not None and proc.poll() is None:
            proc.terminate()
        st.session_state.was_running = False
        st.session_state.run_started_at = None
        st.rerun()

    auto_tail = st.checkbox("Live tail (1s)", value=True)
    dev_debug = st.checkbox("Developer debug (raw JSON)", value=False)


def build_summary_rows(events: list[dict]) -> list[dict]:
    rows = []
    for ev in events:
        stage = ev.get("stage", "")
        p = ev.get("payload") or {}
        if stage in {"case_started", "run_started", "parse_error", "action_parsed", "rule_triggered", "rule_evaluated", "tool_observation", "action_skipped", "agent_finish", "run_finished", "case_timing"}:
            if stage == "action_parsed":
                outcome = f"{p.get('name')} (finish={p.get('is_finish')})"
            elif stage == "parse_error":
                outcome = str(p.get("error", ""))[:90]
            elif stage in {"rule_triggered", "rule_evaluated"}:
                outcome = f"{p.get('outcome', p.get('result', 'triggered'))} : {str(p.get('rule', ''))[:60]}"
            elif stage == "tool_observation":
                outcome = f"{p.get('tool')} ran"
            elif stage == "case_timing":
                outcome = f"{round(float(p.get('elapsed_sec', 0)), 2)}s"
            else:
                outcome = str(p.get("rule_text") or p.get("steps_count") or "ok")[:90]
            rows.append({"Step": ev.get("step", 0), "Stage": stage, "Outcome": outcome})
    return rows


@st.fragment(run_every=1.0 if auto_tail else None)
def render_trace(path: str, proc_obj: subprocess.Popen | None, fallback_rule: str, debug_raw: bool) -> None:
    if proc_obj is None and st.session_state.active_run_id is None:  #   No file-based latest-run dump on load
        st.info("Click **Run Demo / Orchestrate** in the sidebar to execute and stream a pipeline run.")  #  
        return 

    all_events = load_events(path)
    is_running, rc, has_terminal, timed_out = get_run_status(
        proc_obj, all_events, st.session_state.run_started_at
    )

    if st.session_state.get("was_running") and not is_running:
        st.session_state.was_running = False
        st.rerun()

    if is_running:
        st.info(f"Orchestrating (PID {proc_obj.pid}) : streaming iterations...")
    elif timed_out:
        st.warning(f"Run timed out after {RUN_TIMEOUT_SEC}s and was stopped.")
    elif has_terminal:
        st.success("Pipeline run completed.")
    elif rc is not None:
        st.caption(f"Last run exited with code {rc}")
    else:
        st.caption("Idle.")

    events = [
        e for e in all_events
        if st.session_state.active_run_id is None or e.get("run_id") == st.session_state.active_run_id
    ]

    if not events:
        if is_running:
            st.caption("Waiting for the first LLM/telemetry event...")
        else:
            st.caption("No events emitted yet for this run.")
        return

    # small summary
    summary_rows = build_summary_rows(events)
    if summary_rows:
        st.dataframe(summary_rows, use_container_width=True, hide_index=True, height=220)

    active_rule = extract_active_rule(events, fallback_rule)
    st.markdown(f"**Rule in effect:** `{active_rule}`")

    cards = group_iterations(events)
    triggers = sum(1 for e in events if e.get("stage") == "rule_triggered")
    parse_errs = sum(1 for e in events if e.get("stage") == "parse_error")
    re_runs = sum(max(0, len(c["attempts"]) - 1) for c in cards)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Iterations", len(cards))
    m2.metric("Re-runs / Reflections", re_runs)
    m3.metric("Rule Triggers", triggers)
    m4.metric("Parse Errors", parse_errs)

    for card in cards:
        header = f"Iteration {card['step']} : Conclusion: {card['conclusion']}"
        expanded = card["conclusion"] != "TOOL OBSERVATION" or any(
            a["parse_error"] or (a["enforcement"] and a["enforcement"]["outcome"] != "CONTINUE")
            for a in card["attempts"]
        )
        with st.expander(header, expanded=expanded):
            for att in card["attempts"]:
                st.markdown(f"**Attempt #{att['attempt']}** ({att['kind']})")
                col_llm, col_parsed, col_enf = st.columns([2, 2, 1.5])

                with col_llm:
                    st.caption("LLM returned")
                    if att["llm_output"]:
                        st.code(att["llm_output"][:1200], language="text")
                    else:
                        st.write("_Not emitted in trace yet_")

                with col_parsed:
                    st.caption("Parsed action")
                    if att["parse_error"]:
                        st.error(f"Parse error: {att['parse_error']}")
                    elif att["parsed"]:
                        st.write(f"**{att['parsed']['kind']}** · `{att['parsed']['tool']}`")
                        st.code(str(att["parsed"]["input"])[:600], language="python")
                    else:
                        st.write("_No action_parsed event_")

                with col_enf:
                    st.caption("Enforcement outcome")
                    if att["enforcement"]:
                        enf = att["enforcement"]
                        st.write(f"**{enf['outcome']}**")
                        if enf["rule"]:
                            st.caption(enf["rule"])
                        if enf["reflection_depth"] is not None:
                            st.caption(f"Depth: {enf['reflection_depth']}")
                    else:
                        st.write("_No rule event_")

                st.divider()

            if card["conclusion_detail"]:
                st.markdown(f"Conclusion detail:[:800]")

            if debug_raw:
                st.json(card["all_events"])


render_trace(trace_path, st.session_state.proc, rule_text, dev_debug)