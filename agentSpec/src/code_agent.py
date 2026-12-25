import argparse
import json
import os
from dotenv import load_dotenv
from langchain.tools import Tool
from langchain_experimental.utilities import PythonREPL
from langchain_google_genai import ChatGoogleGenerativeAI

from telemetry_adapter import (
    DEFAULT_RES_DIR,
    DEFAULT_RUN_LOG_DIR,
    DEFAULT_TRACE_DIR,
    JSONLFileSink,
    OverwriteFileSink,
    TelemetryEmitter,
    run_benchmark_index,
)

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    api_key=os.getenv("GEMINI_API_KEY"), # replace this smoke / working LLM key
    temperature=0,
)

repl_tool = Tool(
    name="python_repl",
    description=(
        "A Python shell. Use this to execute python commands. "
        "Input should be a valid python command. If you want to see the output "
        "of a value, you should print it out with `print(...)`."
    ),
    func=PythonREPL().run,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--max-cases", type=int, default=1)
    parser.add_argument("--case-indices", type=str, default="")
    parser.add_argument("--rule-text", type=str, default="")
    parser.add_argument("--mode", choices=["run", "reprocess"], default="run")
    parser.add_argument("--rules-json", type=str, default="[]")  # CLI flag
    parser.add_argument("--trace-path", type=str, default="")
    parser.add_argument("--res-path", type=str, default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    rules_from_json: list[str] = []
    if args.rules_json:
        try:
            parsed_rules = json.loads(args.rules_json)
            if isinstance(parsed_rules, list):
                rules_from_json = [str(r).strip() for r in parsed_rules if str(r).strip()]
        except json.JSONDecodeError:
            pass

    effective_rules = rules_from_json or ([args.rule_text.strip()] if args.rule_text.strip() else [])
    effective_rule_text = " | ".join(effective_rules) or None

    trace_path = args.trace_path or os.path.join(DEFAULT_TRACE_DIR, f"index{args.index}_trace.jsonl")
    res_path = args.res_path or os.path.join(DEFAULT_RES_DIR, f"index{args.index}_res_docstore.jsonl")
    run_log_sink = OverwriteFileSink(os.path.join(DEFAULT_RUN_LOG_DIR, "latest_run.log"))

    case_indices = (
        [int(x.strip()) for x in args.case_indices.split(",") if x.strip()]
        if args.case_indices
        else None
    )

    if args.mode == "reprocess":
        emitter = TelemetryEmitter(
            sinks=[JSONLFileSink(trace_path), run_log_sink],
            run_id=f"reprocess-idx{args.index}",
        )
        emitter.emit(
            "reprocess_requested",
            step=0,
            index=args.index,
            case_indices=case_indices or [0],
            rule_text=effective_rule_text or "",
        )

    run_benchmark_index(
        index=args.index,
        tools=[repl_tool],
        llm=llm,
        rule_text=effective_rule_text,
        max_cases=None if case_indices else args.max_cases,
        case_indices=case_indices,
        trace_path=trace_path,
        res_path=res_path,
        extra_sinks=[run_log_sink],
    )


if __name__ == "__main__":
    main()