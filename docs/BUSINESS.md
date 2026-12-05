# SALONE STUDIOS™ Software Factory — Business Decision

*SALONE_Factory_Business_v01_2026-12-05*

## DECISION

**The factory is the means of production. It is not the product.** Nobody pays for "an AI software
factory". They pay for working software that fixes a problem they already have. So:

1. **Phase 1 (now): SALONE is the first customer.** Use the factory to ship the SALONE AUTOMOTIVE
   app (repair photo log → customer explanations, $29/month per shop hypothesis). Every run also
   trains Britt as a developer and produces reusable code.
2. **Phase 2 (after 3 good internal runs): sell fixed-scope builds to specialty shops.**
   Productized service: one small internal tool per engagement, fixed price, fixed scope, monthly
   maintenance. Same customers as SALONE AUTOMOTIVE, so every sales call also tests the $29 app.
3. **Phase 3 (only with evidence): package the method.** The briefs, house rules and pipeline
   become teaching material for **The One Woman Business** (how one woman runs a software
   factory). Separate project, reused IP.

## WHY THIS ORDER

| Option | Revenue | Validation speed | Reusable IP | Solo-feasible | Verdict |
|---|---|---|---|---|---|
| Sell "factory as a service" to anyone | Uncertain | Slow (no niche) | Low | No — custom work for strangers is agency work | **Reject** |
| Build SALONE products with it | $29/mo/shop (hypothesis) | Medium | High | Yes | **Do first** |
| Fixed-scope builds for shops | Per-project + maintenance | Fast (a shop says yes or no) | Medium-high | Yes, if scope is fixed | **Do second** |
| Sell the factory software itself | Low | Slow | Medium | Support burden | **Not now** |

## ASSUMPTIONS (not yet proven)

- A passing build of a small tool costs a few dollars of model spend. **Measure it on the first run.**
- Britt's review time per job is under 1 hour. **Measure it.**
- Specialty shops will pay for small custom tools. **Unproven — needs 5 shop conversations.**
- Price points for Phase 2 are not set. Do not quote any price until Phase 1 cost data exists.

## WHAT TO MEASURE (every run writes these to `runs/<id>/REPORT.md`)

| Metric | Where it comes from |
|---|---|
| Model spend per run | Cost ledger in REPORT.md |
| Tests passing on first build? | `log.jsonl` → `tests` round 0 |
| Fix rounds needed | REPORT.md |
| Reviewer verdict | REPORT.md |
| Britt minutes (spec review + ship review) | Britt writes it down — the factory cannot measure this |

## CONTINUE / STOP RULE

After 3 real runs on SALONE briefs:
- **Continue** if ≥2 of 3 reach `awaiting_ship_decision` and Britt would actually use the code.
- **Narrow** if runs block on tests: briefs are too big — split them smaller.
- **Stop and rethink** if spend per passing build is high relative to the value of the tool, or
  Britt spends more time fixing output than she would writing it with Claude directly.

## WHAT THE FACTORY WILL NOT DO (by design)

Deploy, publish, contact customers, spend past its budget, or decide on its own what to build.
**The model recommends and produces; the pipeline controls; Britt decides.**
