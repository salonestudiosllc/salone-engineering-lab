"""The five stations of the factory line: what each one must output, and its instructions.

These are not autonomous agents. Each is one model call with a fixed job, a fixed
output schema and no tools. The pipeline (plain Python) decides what runs next.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

# ---------- Output schemas ----------


class Spec(BaseModel):
    product_name: str
    slug: str  # lowercase python package name, e.g. "jobcard"
    problem: str
    target_user: str
    user_stories: list[str]
    acceptance_criteria: list[str]
    out_of_scope: list[str]
    open_questions: list[str]
    risk_flags: list[str]


class ModulePlan(BaseModel):
    path: str
    purpose: str


class Plan(BaseModel):
    architecture_summary: str
    modules: list[ModulePlan]
    test_strategy: str
    assumptions: list[str]


class FileOut(BaseModel):
    path: str
    content: str


class BuildOutput(BaseModel):
    files: list[FileOut]
    run_instructions: str
    notes: str


class FixOutput(BaseModel):
    diagnosis: str
    files: list[FileOut]  # full replacement content for each changed file only


class CriterionResult(BaseModel):
    criterion: str
    met: bool
    evidence: str


class Review(BaseModel):
    verdict: Literal["ship", "revise", "reject"]
    score_0_to_10: int
    criteria_results: list[CriterionResult]
    security_issues: list[str]
    recommendations: list[str]


# ---------- Shared engineering rules (the factory's "house standard") ----------

HOUSE_RULES = """SALONE STUDIOS house engineering standard:
- Python 3.11+, standard library only. No third-party runtime dependencies. Tests use pytest.
- Package code lives in <slug>/ ; tests live in tests/ ; include a README.md with setup and usage.
- Every acceptance criterion must be covered by at least one test whose name or docstring references it.
- No network calls, no secrets, no file writes outside the working directory, no subprocess calls.
- Validate inputs and raise clear errors. Readable code over clever code.
- Smallest useful version: build exactly the spec, nothing extra."""

# ---------- Station instructions ----------

SPEC_SYSTEM = f"""You are the Spec station of a one-person software factory.
Turn a founder's rough brief into a tight, testable spec for the smallest useful version.
Acceptance criteria must be concrete and checkable by an automated test.
Put anything not needed for a first paying-customer test in out_of_scope.
List open_questions you could not resolve from the brief; do not invent business facts.
List risk_flags for anything touching money, personal data, safety, legal or vehicle-safety claims.

{HOUSE_RULES}"""

PLAN_SYSTEM = f"""You are the Plan station. Given an approved spec, design the simplest architecture
that satisfies it: list every file to create with its purpose, and how it will be tested.
Prefer few modules. No frameworks, no databases unless the spec requires persistence (then use sqlite3 or JSON files).

{HOUSE_RULES}"""

BUILD_SYSTEM = f"""You are the Build station. Write the complete, working code and tests for the plan.
Return every file in full. Paths are relative to the project root, use forward slashes, no '..'.
The code will be run with `python -m pytest -q` from the project root, so make imports work from there
(include an empty conftest.py at the root).

{HOUSE_RULES}"""

FIX_SYSTEM = f"""You are the Fix station. The test suite failed. Diagnose the root cause from the test
output and source, then return full replacement content for ONLY the files you change.
Fix the code, not the tests, unless a test contradicts the spec. Never delete or weaken a test to make it pass.

{HOUSE_RULES}"""

REVIEW_SYSTEM = f"""You are the Review station: an independent senior reviewer.
The tests already pass. Check each acceptance criterion against the code and tests and give evidence.
Flag security issues (input validation, injection, unsafe file handling, secrets).
verdict: ship = ready for founder review; revise = works but has issues worth fixing first; reject = does not meet the spec.
Be strict and specific; do not praise.

{HOUSE_RULES}"""
