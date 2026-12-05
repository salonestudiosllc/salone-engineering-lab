# SALONE STUDIOS™ Software Factory

A one-person AI software factory. You write a short brief; five AI stations turn it into tested
code; you approve at two gates. It never deploys, publishes, or spends past its budget.

```
brief ─► SPEC ─► [GATE 1: Britt approves] ─► PLAN ─► BUILD ─► TEST (real pytest)
                                                          │        │ fail
                                                          │        ▼
                                                          │   FIX ─► TEST  (max 3 rounds, then escalate to Britt)
                                                          ▼ pass
                                               REVIEW ─► PACKAGE ─► [GATE 2: Britt decides to ship]
```

**Honest label:** this is a *workflow*, not a swarm of autonomous agents. Each station is one model
call with a fixed job and a fixed output schema. Plain Python decides what runs next. That is
deliberate: cheaper, debuggable, and it can't wander off. See [docs/BUSINESS.md](docs/BUSINESS.md)
for how this makes money.

| Station | Model (edit in `factory/config.py`) | Job |
|---|---|---|
| Spec | Claude Sonnet 5.5 | Brief → testable acceptance criteria, open questions, risk flags |
| Plan | Claude Sonnet 5.5 | Simplest architecture + file list |
| Build | Claude Opus 5.5 | All code + tests |
| Fix | Claude Opus 5.5 | Reads real test failures, patches code (never weakens tests) |
| Review | Claude Sonnet 5.5 | Independent check of each criterion + security |

## Try it now — $0, no API key

```bash
pip install -r requirements.txt
python -m factory demo
```

The demo uses pre-written model outputs, but the rest is real: it writes a SALONE AUTOMOTIVE
job-card module, runs its tests, **the first build fails on purpose**, the Fix station repairs it,
tests pass, and you get `runs/<id>/REPORT.md` plus a zip.

## Real run

**From a phone or any browser (recommended):**
1. GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**.
   Name `ANTHROPIC_API_KEY`, paste your key from console.anthropic.com.
2. **Actions** tab → **factory** → **Run workflow**.
3. Brief: `jobs/salone-auto-photo-notes.md`. Budget: `3.00`. Leave *approve spec* **off** the first time.
4. When it finishes, download the **factory-run** artifact and read `SPEC.md`.
5. Happy with the spec? Run the workflow again with *approve spec* **on**.
6. Download the artifact again and read `REPORT.md`. You decide what ships.

**From a computer terminal:**
```bash
export ANTHROPIC_API_KEY=...          # never commit this
python -m factory run jobs/salone-auto-photo-notes.md --budget 3
# read runs/<id>/SPEC.md, then:
python -m factory approve <id>
python -m factory status
```

## New job

Copy `jobs/salone-auto-photo-notes.md`, describe the problem in plain words, keep it small.
If a run ends `blocked_tests_failing`, the brief was too big: split it.

## What's in each run folder

`brief.md` · `SPEC.md` · `plan.json` · `workspace/` (the code) · `test-output.txt` ·
`REPORT.md` (verdict + cost ledger) · `<slug>-deliverable.zip` · `log.jsonl` (every step)

## Safety rails

- Budget checked before every model call (`--budget`, default $5).
- Generated files: no `..`, no absolute paths, allowed file types only, size and count limits;
  one bad path rejects the whole batch.
- Tests run in a subprocess with a timeout and **no API key in the environment**.
- Not a full sandbox: real runs belong in GitHub Actions (throwaway machine), not your laptop.
- Refusal fallback is on for Opus/Sonnet calls (`fallbacks: "default"`), so a false-positive
  safety decline re-runs on another model instead of failing the job.

## Learn by building — what each file teaches

| File | Concept you learn there |
|---|---|
| `factory/pipeline.py` | Orchestration, state machines, logging, human-in-the-loop gates |
| `factory/llm.py` | Calling Claude, structured JSON output, cost tracking, error handling |
| `factory/stations.py` | Prompt design as a spec; data schemas with Pydantic |
| `factory/workspace.py` | Treating generated code as untrusted; subprocesses; path security |
| `tests/test_factory.py` | Testing without spending money (fakes and scripted models) |

## Status

| | |
|---|---|
| COMPLETE | Pipeline, gates, budget cap, fix loop, review, packaging, CLI, offline demo, 17 tests, CI workflow |
| NOT YET DONE | First real run with an API key (needs Britt's key + approval to spend) |
| NOT YET DONE | Prompt caching (cost lever once real usage data exists) |
| LATER, ONLY IF NEEDED | Kotlin/Android build targets; multi-job queue; Managed Agents for open-ended jobs |
