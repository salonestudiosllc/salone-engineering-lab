"""The factory line.

    brief -> SPEC -> [GATE 1: Britt approves spec] -> PLAN -> BUILD -> TEST
          -> (FIX -> TEST) x up to N -> REVIEW -> PACKAGE -> [GATE 2: Britt decides to ship]

Plain Python controls the order. Models never decide what runs next, never deploy,
never publish, never spend past the budget. Every step is logged to the run folder.
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import FactoryConfig
from .llm import LLM, LLMError, Usage
from .stations import (
    BUILD_SYSTEM, FIX_SYSTEM, PLAN_SYSTEM, REVIEW_SYSTEM, SPEC_SYSTEM,
    BuildOutput, FixOutput, Plan, Review, Spec,
)
from .workspace import UnsafeFileError, Workspace

# Run statuses
AWAITING_SPEC = "awaiting_spec_approval"
AWAITING_SHIP = "awaiting_ship_decision"
BLOCKED_TESTS = "blocked_tests_failing"
STOPPED_BUDGET = "stopped_budget"
ERROR = "error"


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class RunState:
    run_id: str
    job_name: str
    status: str
    created_at: str
    brief: str
    spent_usd: float = 0.0
    budget_usd: float = 0.0
    calls: list[dict] = field(default_factory=list)
    fix_rounds: int = 0
    tests_passed: bool = False
    review_verdict: str | None = None
    message: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "job"


class Factory:
    def __init__(self, llm: LLM, config: FactoryConfig | None = None, runs_dir: Path | str = "runs"):
        self.llm = llm
        self.config = config or FactoryConfig()
        self.runs_dir = Path(runs_dir)

    # ---------- run folder helpers ----------

    def run_dir(self, run_id: str) -> Path:
        return self.runs_dir / run_id

    def _save(self, s: RunState) -> None:
        (self.run_dir(s.run_id) / "state.json").write_text(json.dumps(asdict(s), indent=2))

    def load(self, run_id: str) -> RunState:
        return RunState(**json.loads((self.run_dir(run_id) / "state.json").read_text()))

    def _log(self, s: RunState, event: str, **data) -> None:
        with (self.run_dir(s.run_id) / "log.jsonl").open("a") as f:
            f.write(json.dumps({"t": _now(), "event": event, **data}) + "\n")

    def _write_json(self, s: RunState, name: str, model) -> None:
        (self.run_dir(s.run_id) / name).write_text(model.model_dump_json(indent=2))

    def _read(self, s: RunState, name: str, cls):
        return cls.model_validate_json((self.run_dir(s.run_id) / name).read_text())

    # ---------- the one way stations are called ----------

    def _call(self, s: RunState, station_name: str, system: str, prompt: str, schema):
        if s.spent_usd >= s.budget_usd:
            raise BudgetExceeded(f"Budget ${s.budget_usd:.2f} reached before {station_name}.")
        station = self.config.stations[station_name]
        self._log(s, "call_start", station=station_name, model=station.model, effort=station.effort)
        out, usage = self.llm.structured(station_name=station_name, station=station, system=system, prompt=prompt, schema=schema)
        cost = usage.cost_usd()
        s.spent_usd = round(s.spent_usd + cost, 6)
        s.calls.append({"station": station_name, **asdict(usage), "cost_usd": round(cost, 6)})
        self._log(s, "call_done", station=station_name, cost_usd=round(cost, 6), spent_usd=s.spent_usd)
        self._save(s)
        return out

    def _guarded(self, s: RunState, fn) -> RunState:
        try:
            fn()
        except BudgetExceeded as e:
            s.status, s.message = STOPPED_BUDGET, str(e)
        except (LLMError, UnsafeFileError) as e:
            s.status, s.message = ERROR, f"{type(e).__name__}: {e}"
        self._log(s, "status", status=s.status, message=s.message)
        self._save(s)
        return s

    # ---------- Stage 1: brief -> spec, then stop at GATE 1 ----------

    def start(self, brief: str, job_name: str = "job", budget_usd: float | None = None) -> RunState:
        run_id = f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{_slug(job_name)}-{secrets.token_hex(2)}"
        self.run_dir(run_id).mkdir(parents=True)
        s = RunState(run_id=run_id, job_name=job_name, status="running", created_at=_now(), brief=brief,
                     budget_usd=self.config.budget_usd if budget_usd is None else budget_usd)
        (self.run_dir(run_id) / "brief.md").write_text(brief)
        self._log(s, "start", job=job_name, budget_usd=s.budget_usd)

        def go():
            spec = self._call(s, "spec", SPEC_SYSTEM, f"Founder brief:\n\n{brief}", Spec)
            spec.slug = _slug(spec.slug).replace("-", "_") or "app"
            self._write_json(s, "spec.json", spec)
            (self.run_dir(run_id) / "SPEC.md").write_text(render_spec(spec))
            s.status = AWAITING_SPEC
            s.message = f"Review runs/{run_id}/SPEC.md, then run: python -m factory approve {run_id}"

        return self._guarded(s, go)

    # ---------- Stage 2: after Britt approves the spec ----------

    def approve_spec(self, run_id: str) -> RunState:
        s = self.load(run_id)
        if s.status != AWAITING_SPEC:
            raise ValueError(f"Run {run_id} is '{s.status}', not awaiting spec approval.")
        s.status = "running"
        self._log(s, "spec_approved")
        self._save(s)
        return self._guarded(s, lambda: self._build_line(s))

    def _build_line(self, s: RunState) -> None:
        spec = self._read(s, "spec.json", Spec)
        ws = Workspace(self.run_dir(s.run_id) / "workspace", self.config)
        spec_json = spec.model_dump_json(indent=2)

        plan = self._call(s, "plan", PLAN_SYSTEM, f"Approved spec:\n{spec_json}", Plan)
        self._write_json(s, "plan.json", plan)

        build = self._call(s, "build", BUILD_SYSTEM,
                           f"Approved spec:\n{spec_json}\n\nPlan:\n{plan.model_dump_json(indent=2)}", BuildOutput)
        self._write_json(s, "build.json", build)
        written = ws.write_files(build.files)
        self._log(s, "files_written", files=written)

        result = ws.run_tests()
        self._log(s, "tests", round=0, passed=result.passed, exit_code=result.exit_code)
        while not result.passed and s.fix_rounds < self.config.max_fix_rounds:
            s.fix_rounds += 1
            fix = self._call(s, "fix", FIX_SYSTEM,
                             f"Spec:\n{spec_json}\n\nTest output:\n{result.output}\n\nCurrent source:\n{ws.snapshot()}", FixOutput)
            self._write_json(s, f"fix-{s.fix_rounds}.json", fix)
            ws.write_files(fix.files)
            self._log(s, "fix_applied", round=s.fix_rounds, diagnosis=fix.diagnosis, files=[f.path for f in fix.files])
            result = ws.run_tests()
            self._log(s, "tests", round=s.fix_rounds, passed=result.passed, exit_code=result.exit_code)

        (self.run_dir(s.run_id) / "test-output.txt").write_text(result.output)
        s.tests_passed = result.passed
        if not result.passed:
            s.status = BLOCKED_TESTS
            s.message = (f"Tests still failing after {s.fix_rounds} fix rounds. Escalated to Britt: "
                         f"see runs/{s.run_id}/test-output.txt. Narrow the brief or fix by hand.")
            self._package(s, spec, plan, None, result.output)
            return

        review = self._call(s, "review", REVIEW_SYSTEM,
                            f"Spec:\n{spec_json}\n\nTest output (passing):\n{result.output}\n\nSource:\n{ws.snapshot()}", Review)
        self._write_json(s, "review.json", review)
        s.review_verdict = review.verdict
        self._package(s, spec, plan, review, result.output)
        s.status = AWAITING_SHIP
        s.message = (f"Tests pass. Reviewer verdict: {review.verdict} ({review.score_0_to_10}/10). "
                     f"Read runs/{s.run_id}/REPORT.md. Nothing has been deployed or published.")

    def _package(self, s: RunState, spec: Spec, plan: Plan, review: Review | None, test_output: str) -> None:
        rd = self.run_dir(s.run_id)
        (rd / "REPORT.md").write_text(render_report(s, spec, plan, review, test_output))
        shutil.make_archive(str(rd / f"{spec.slug}-deliverable"), "zip", rd / "workspace")
        self._log(s, "packaged", spent_usd=s.spent_usd)


# ---------- Human-readable outputs ----------


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {i}" for i in items) or "- (none)"


def render_spec(spec: Spec) -> str:
    return f"""# SPEC: {spec.product_name}

**Problem:** {spec.problem}

**Target user:** {spec.target_user}

## User stories
{_bullets(spec.user_stories)}

## Acceptance criteria (each must have a test)
{_bullets(spec.acceptance_criteria)}

## Out of scope
{_bullets(spec.out_of_scope)}

## Open questions (Britt to answer)
{_bullets(spec.open_questions)}

## Risk flags
{_bullets(spec.risk_flags)}
"""


def render_report(s: RunState, spec: Spec, plan: Plan, review: Review | None, test_output: str) -> str:
    calls = "\n".join(
        f"| {c['station']} | {c['model']} | {c['input_tokens']:,} | {c['output_tokens']:,} | ${c['cost_usd']:.4f} |" for c in s.calls
    )
    if review:
        crit = "\n".join(f"- [{'x' if r.met else ' '}] {r.criterion} — {r.evidence}" for r in review.criteria_results)
        review_md = f"""**Verdict:** {review.verdict} ({review.score_0_to_10}/10)

### Acceptance criteria
{crit}

### Security issues
{_bullets(review.security_issues)}

### Recommendations
{_bullets(review.recommendations)}"""
    else:
        review_md = "Not reviewed: tests did not pass."
    return f"""# FACTORY RUN REPORT — {spec.product_name}

| | |
|---|---|
| Run | `{s.run_id}` |
| Tests passing | **{'YES' if s.tests_passed else 'NO'}** |
| Fix rounds | {s.fix_rounds} |
| Model spend | ${s.spent_usd:.4f} of ${s.budget_usd:.2f} budget |
| Deployed / published | **No** — Britt decides |

## Architecture
{plan.architecture_summary}

## Review
{review_md}

## Open questions from spec
{_bullets(spec.open_questions)}

## Cost ledger
| Station | Model | Input tok | Output tok | Cost |
|---|---|---|---|---|
{calls}

## Final test output
```
{test_output.strip()[-3000:]}
```
"""
