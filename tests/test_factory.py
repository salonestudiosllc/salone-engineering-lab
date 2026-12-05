"""Tests for the factory itself. All offline, $0, no API key."""
import json
from types import SimpleNamespace

import pytest

from factory import demo
from factory.config import FactoryConfig, Station
from factory.llm import ClaudeLLM, LLMError, ScriptedLLM, strict_schema
from factory.pipeline import AWAITING_SHIP, AWAITING_SPEC, BLOCKED_TESTS, ERROR, STOPPED_BUDGET, Factory
from factory.stations import BuildOutput, FileOut, FixOutput, Review, Spec
from factory.workspace import UnsafeFileError, Workspace


def factory(tmp_path, script=None, **cfg):
    return Factory(script or demo.demo_llm(), FactoryConfig(**cfg), tmp_path / "runs")


def test_happy_path_stops_at_both_gates_and_packages(tmp_path):
    f = factory(tmp_path)
    s = f.start(demo.DEMO_BRIEF, "demo")
    assert s.status == AWAITING_SPEC  # GATE 1: nothing built yet
    assert not (f.run_dir(s.run_id) / "workspace").exists()
    s = f.approve_spec(s.run_id)
    assert s.status == AWAITING_SHIP and s.tests_passed and s.fix_rounds == 1
    rd = f.run_dir(s.run_id)
    assert (rd / "REPORT.md").exists() and (rd / "jobcard-deliverable.zip").exists()
    assert "Deployed / published | **No**" in (rd / "REPORT.md").read_text()


def test_cannot_approve_twice(tmp_path):
    f = factory(tmp_path)
    s = f.approve_spec(f.start(demo.DEMO_BRIEF, "demo").run_id)
    with pytest.raises(ValueError):
        f.approve_spec(s.run_id)


def test_budget_stops_before_next_call(tmp_path):
    # A scripted spec call costs $0.014 at Sonnet prices; a $0.01 budget allows exactly one call.
    f = factory(tmp_path, budget_usd=0.01)
    s = f.start(demo.DEMO_BRIEF, "demo")
    assert s.status == AWAITING_SPEC
    s = f.approve_spec(s.run_id)
    assert s.status == STOPPED_BUDGET
    assert [c["station"] for c in s.calls] == ["spec"]


def test_escalates_when_fixes_do_not_work(tmp_path):
    useless_fix = FixOutput(diagnosis="guess", files=[])
    script = ScriptedLLM({"spec": [demo.SPEC], "plan": [demo.PLAN], "build": [demo.BUILD], "fix": [useless_fix] * 2})
    f = factory(tmp_path, script, max_fix_rounds=2)
    s = f.approve_spec(f.start("x", "demo").run_id)
    assert s.status == BLOCKED_TESTS and s.fix_rounds == 2 and not s.tests_passed
    assert "review" not in [c["station"] for c in s.calls]  # never reviews failing code
    assert (f.run_dir(s.run_id) / "test-output.txt").read_text()


def test_unsafe_build_output_is_rejected_and_nothing_written(tmp_path):
    evil = BuildOutput(files=[FileOut(path="ok.py", content="x=1"), FileOut(path="../escape.py", content="boom")],
                       run_instructions="", notes="")
    script = ScriptedLLM({"spec": [demo.SPEC], "plan": [demo.PLAN], "build": [evil]})
    f = factory(tmp_path, script)
    s = f.approve_spec(f.start("x", "demo").run_id)
    assert s.status == ERROR and "UnsafeFileError" in s.message
    assert not (f.run_dir(s.run_id) / "workspace" / "ok.py").exists()
    assert not (f.run_dir(s.run_id) / "escape.py").exists()


@pytest.mark.parametrize("path", ["/etc/passwd.py", "a/../../b.py", "run.sh", "", "C:\\x\\..\\..\\y.py"])
def test_workspace_refuses_bad_paths(tmp_path, path):
    with pytest.raises(UnsafeFileError):
        Workspace(tmp_path / "ws", FactoryConfig()).safe_path(path)


def test_generated_code_cannot_see_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-leak")
    ws = Workspace(tmp_path / "ws", FactoryConfig())
    ws.write_files([FileOut(path="test_env.py", content="import os\ndef test_env():\n    assert 'ANTHROPIC_API_KEY' not in os.environ\n")])
    assert ws.run_tests().passed


def test_no_tests_counts_as_failure(tmp_path):
    ws = Workspace(tmp_path / "ws", FactoryConfig())
    ws.write_files([FileOut(path="app.py", content="x = 1\n")])
    r = ws.run_tests()
    assert not r.passed and "No tests" in r.output


def test_strict_schema_requires_every_field():
    s = strict_schema(Review)
    assert s["additionalProperties"] is False and set(s["required"]) == set(Review.model_fields)
    nested = s["$defs"]["CriterionResult"]
    assert nested["additionalProperties"] is False


# ---------- ClaudeLLM against a fake SDK client (no network) ----------


class FakeStream:
    def __init__(self, msg): self.msg = msg
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def get_final_message(self): return self.msg


class FakeClient:
    def __init__(self, msg):
        self.kwargs = None
        outer = self

        class _M:
            def stream(self, **kw):
                outer.kwargs = kw
                return FakeStream(msg)

        self.beta = SimpleNamespace(messages=_M())


def _msg(text, stop="end_turn"):
    usage = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)], usage=usage, stop_details=None)


def test_claude_llm_parses_and_prices_and_opts_into_fallback():
    client = FakeClient(_msg(demo.SPEC.model_dump_json()))
    out, usage = ClaudeLLM(client).structured(station_name="spec", station=Station("claude-sonnet-5-5", "medium", 1000),
                                              system="s", prompt="p", schema=Spec)
    assert out == demo.SPEC
    assert usage.cost_usd() == pytest.approx((1000 * 2 + 500 * 10) / 1e6)
    assert client.kwargs["fallbacks"] == "default"
    assert client.kwargs["output_config"]["format"]["type"] == "json_schema"
    assert "thinking" not in client.kwargs and "temperature" not in client.kwargs


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_claude_llm_refuses_unusable_output(stop):
    client = FakeClient(_msg("{}", stop))
    with pytest.raises(LLMError):
        ClaudeLLM(client).structured(station_name="spec", station=Station("claude-opus-5-5", "high", 1000),
                                     system="s", prompt="p", schema=Spec)


def test_cli_demo(tmp_path, capsys):
    from factory.cli import main
    assert main(["--runs-dir", str(tmp_path), "demo"]) == 0
    assert "awaiting_ship_decision" in capsys.readouterr().out
