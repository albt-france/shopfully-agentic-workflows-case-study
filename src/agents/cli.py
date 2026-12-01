"""Command line: ask one agent one question.

    python -m src.agents.cli ask --agent marketing "Did the August 2026 peak in Italy come from our campaigns?"
    python -m src.agents.cli ask --agent finance "Reconcile October 2026" --mode none
"""
import argparse
import sys

from . import get_agent


def main(argv=None):
    ap = argparse.ArgumentParser(prog="agents")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask")
    a.add_argument("--agent", choices=["finance", "sales", "marketing"], required=True)
    a.add_argument("--mode", choices=["none", "llm"], default=None, help="default: none unless LLM_PROVIDER is set in .env")
    a.add_argument("question")
    args = ap.parse_args(argv)
    ans = get_agent(args.agent, mode=args.mode).ask(args.question)
    print(ans.text)
    print(f"\n[{ans.agent} | mode {ans.mode} | intent {ans.intent} | label {ans.label} | flags {ans.flags} | {ans.ms:.0f} ms]")
    for line in ans.tool_calls:
        print("  trace:", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
