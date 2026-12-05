"""Command line for the factory.

    python -m factory demo                         # $0 full run with scripted model outputs
    python -m factory run jobs/my-brief.md         # real run: brief -> spec, stops at GATE 1
    python -m factory run jobs/my-brief.md --approve-spec   # pre-approve GATE 1 (e.g. from GitHub Actions)
    python -m factory approve <run_id>             # continue past GATE 1: plan, build, test, fix, review
    python -m factory status [run_id]              # list runs or show one
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import FactoryConfig
from .pipeline import Factory, RunState


def _print(s: RunState) -> None:
    print(f"\nRUN     {s.run_id}\nSTATUS  {s.status}\nSPENT   ${s.spent_usd:.4f} / ${s.budget_usd:.2f}")
    if s.review_verdict:
        print(f"REVIEW  {s.review_verdict}")
    print(f"NEXT    {s.message}\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="factory", description="SALONE STUDIOS software factory")
    ap.add_argument("--runs-dir", default="runs")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="start a job from a brief file")
    r.add_argument("brief", type=Path)
    r.add_argument("--budget", type=float, default=None, help="max model spend in USD for this run")
    r.add_argument("--approve-spec", action="store_true", help="skip the pause at GATE 1")
    a = sub.add_parser("approve", help="approve the spec of a paused run")
    a.add_argument("run_id")
    st = sub.add_parser("status")
    st.add_argument("run_id", nargs="?")
    sub.add_parser("demo", help="offline end-to-end demo, no API key, $0")
    args = ap.parse_args(argv)

    if args.cmd == "status":
        root = Path(args.runs_dir)
        if args.run_id:
            print(json.dumps(json.loads((root / args.run_id / "state.json").read_text()), indent=2))
        else:
            for d in sorted(root.glob("*/state.json")) if root.exists() else []:
                st_ = json.loads(d.read_text())
                print(f"{st_['run_id']:55} {st_['status']:28} ${st_['spent_usd']:.4f}")
        return 0

    if args.cmd == "demo":
        from .demo import DEMO_BRIEF, demo_llm
        f = Factory(demo_llm(), FactoryConfig(budget_usd=5.0), args.runs_dir)
        s = f.start(DEMO_BRIEF, "demo-jobcard")
        _print(s)
        print("[demo] auto-approving the spec (a real run waits for you here)")
        s = f.approve_spec(s.run_id)
        _print(s)
        print("[demo] model outputs were scripted; costs shown are illustrative, not billed.")
        return 0 if s.tests_passed else 1

    from .llm import ClaudeLLM
    f = Factory(ClaudeLLM(), FactoryConfig(), args.runs_dir)
    if args.cmd == "run":
        s = f.start(args.brief.read_text(), args.brief.stem, args.budget)
        _print(s)
        if args.approve_spec and s.status == "awaiting_spec_approval":
            s = f.approve_spec(s.run_id)
            _print(s)
    else:  # approve
        s = f.approve_spec(args.run_id)
        _print(s)
    return 0 if s.status in ("awaiting_spec_approval", "awaiting_ship_decision") else 1


if __name__ == "__main__":
    sys.exit(main())
