"""A $0 end-to-end demo run, no API key needed.

The model outputs are pre-written (ScriptedLLM), but everything else is real:
files are written, pytest really runs, the first build really fails, the fix
really repairs it, and the report and zip are really produced.

The product is a genuine SALONE AUTOMOTIVE building block: a repair job card
with VIN validation and a plain-language customer summary.
"""
from __future__ import annotations

from .llm import ScriptedLLM
from .stations import BuildOutput, CriterionResult, FileOut, FixOutput, ModulePlan, Plan, Review, Spec

DEMO_BRIEF = """Porsche/BMW independent shops need a simple job card: capture the car (VIN, year, make,
model, mileage), the customer's complaint, what the tech found, and the work done. Then produce a
short plain-English summary a customer can understand. Reject bad VINs. Start tiny."""

SPEC = Spec(
    product_name="SALONE Job Card",
    slug="jobcard",
    problem="Shops record repairs inconsistently and customers do not understand technician notes.",
    target_user="Service advisor or technician at an independent Porsche/BMW repair shop.",
    user_stories=[
        "As a tech, I record a job with vehicle details, complaint, findings and work performed.",
        "As a service advisor, I get a short plain-English summary to send the customer.",
        "As a shop, I save and reload job cards as JSON.",
    ],
    acceptance_criteria=[
        "AC1: A VIN must be 17 characters and must not contain I, O or Q; otherwise ValueError.",
        "AC2: Mileage must be a non-negative integer; otherwise ValueError.",
        "AC3: customer_summary() mentions the vehicle, the complaint, and each item of work performed.",
        "AC4: A job card round-trips through to_json()/from_json() unchanged.",
    ],
    out_of_scope=["Photos", "AI-written explanations", "Multi-user accounts", "Billing"],
    open_questions=["Should labor hours and prices appear on the customer summary?"],
    risk_flags=["Customer summaries must not overstate diagnosis certainty."],
)

PLAN = Plan(
    architecture_summary="One dataclass module (jobcard/card.py) with validation, a summary method and JSON I/O. No dependencies.",
    modules=[
        ModulePlan(path="jobcard/__init__.py", purpose="Public exports"),
        ModulePlan(path="jobcard/card.py", purpose="JobCard dataclass, VIN/mileage validation, summary, JSON"),
        ModulePlan(path="tests/test_card.py", purpose="One test group per acceptance criterion"),
    ],
    test_strategy="pytest; tests named test_ac1_..., test_ac2_... mapping to acceptance criteria.",
    assumptions=["VIN check digit validation is out of scope for v1."],
)

_CARD_V1 = '''"""Repair job card for independent specialty shops."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

VIN_FORBIDDEN = set("IOQ")


def validate_vin(vin: str) -> str:
    vin = vin.strip().upper()
    if len(vin) != 17 or not vin.isalnum():
        raise ValueError(f"VIN must be 17 letters/digits, got {vin!r}")
    return vin  # BUG (deliberate, for the demo): forgets the I/O/Q rule


@dataclass
class JobCard:
    vin: str
    year: int
    make: str
    model: str
    mileage: int
    complaint: str
    findings: str
    work_performed: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.vin = validate_vin(self.vin)
        if not isinstance(self.mileage, int) or isinstance(self.mileage, bool) or self.mileage < 0:
            raise ValueError("mileage must be a non-negative integer")

    def customer_summary(self) -> str:
        work = "; ".join(self.work_performed) if self.work_performed else "no work performed yet"
        return (
            f"Your {self.year} {self.make} {self.model} ({self.mileage:,} miles) came in because: "
            f"{self.complaint}. What we found: {self.findings}. What we did: {work}."
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> "JobCard":
        return cls(**json.loads(text))
'''

_CARD_V2 = _CARD_V1.replace(
    "    return vin  # BUG (deliberate, for the demo): forgets the I/O/Q rule\n",
    "    if VIN_FORBIDDEN & set(vin):\n"
    "        raise ValueError(\"VIN cannot contain the letters I, O or Q\")\n"
    "    return vin\n",
)

_TESTS = '''import pytest

from jobcard import JobCard

GOOD_VIN = "WP0AB2A99KS123456"


def make(**kw):
    base = dict(vin=GOOD_VIN, year=2019, make="Porsche", model="911 GT3", mileage=18250,
                complaint="Check engine light", findings="Misfire on cylinder 4 from a failed coil",
                work_performed=["Replaced ignition coil, cylinder 4", "Cleared codes and road tested"])
    base.update(kw)
    return JobCard(**base)


def test_ac1_valid_vin_accepted_and_normalised():
    assert make(vin=GOOD_VIN.lower()).vin == GOOD_VIN


@pytest.mark.parametrize("vin", ["SHORT", GOOD_VIN + "X", "WP0AB2A99KS12345I", "WP0AB2A99KS12345O", "WP0AB2A99KS12345Q"])
def test_ac1_bad_vin_rejected(vin):
    with pytest.raises(ValueError):
        make(vin=vin)


@pytest.mark.parametrize("miles", [-1, 1.5, "100", True])
def test_ac2_bad_mileage_rejected(miles):
    with pytest.raises(ValueError):
        make(mileage=miles)


def test_ac3_summary_mentions_vehicle_complaint_and_work():
    s = make().customer_summary()
    assert "2019 Porsche 911 GT3" in s and "Check engine light" in s
    assert "Replaced ignition coil, cylinder 4" in s and "Cleared codes and road tested" in s


def test_ac4_json_round_trip():
    card = make()
    assert JobCard.from_json(card.to_json()) == card
'''

BUILD = BuildOutput(
    files=[
        FileOut(path="conftest.py", content=""),
        FileOut(path="jobcard/__init__.py", content="from .card import JobCard, validate_vin\n\n__all__ = [\"JobCard\", \"validate_vin\"]\n"),
        FileOut(path="jobcard/card.py", content=_CARD_V1),
        FileOut(path="tests/test_card.py", content=_TESTS),
        FileOut(path="README.md", content="# SALONE Job Card\n\nRun tests: `python -m pytest -q`\n\n```python\nfrom jobcard import JobCard\n```\n"),
    ],
    run_instructions="python -m pytest -q",
    notes="Standard library only.",
)

FIX = FixOutput(
    diagnosis="validate_vin never checked for the forbidden letters I, O, Q, so AC1 bad-VIN tests failed.",
    files=[FileOut(path="jobcard/card.py", content=_CARD_V2)],
)

REVIEW = Review(
    verdict="ship",
    score_0_to_10=8,
    criteria_results=[
        CriterionResult(criterion=c, met=True, evidence="Covered by test_" + c[:3].lower() + "_* in tests/test_card.py")
        for c in SPEC.acceptance_criteria
    ],
    security_issues=[],
    recommendations=["Add VIN check-digit validation (North American VINs) in v2.",
                     "Decide whether prices appear in the customer summary (open question)."],
)


def demo_llm() -> ScriptedLLM:
    return ScriptedLLM({"spec": [SPEC], "plan": [PLAN], "build": [BUILD], "fix": [FIX], "review": [REVIEW]})
