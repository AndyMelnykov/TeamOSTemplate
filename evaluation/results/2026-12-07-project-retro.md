# project-retro scenario run, 2026-12-07

Procedure: `evaluation/project-retro-task-set.md`. Fixtures from `tests/project_retro/scenarios.py`; skill run headless from the repo root in a fresh session per run. Counts only.

## Final run (run 4, skill as committed)

| Measure | Result |
|---|---|
| Cases passed (S1-S8) | 8 / 8 |
| Findings without evidence | 0 |
| Noise findings (citing S6 or S7) | 0 |
| Whole-run checks passed | 6 / 6 |
| Findings reported | 5 (4 planted, 1 extra, cites no S6/S7 line) |

S3 was flagged "seen again": the `PAPERCUTS.md` entry of 2026-09-13 is still unresolved.

## Tuning history

| Run | Cases passed | Failed | Skill change that followed |
|---|---|---|---|
| 1 | 7 / 8 | S8: correction dismissed because a rule already covers it | A correction is a finding; an existing rule that did not reach the agent is the finding |
| 2 | 7 / 8 | S3: not flagged "seen again" | Step 4 requires every papercut and skill-gap finding to state its lookup result |
| 3 | 6 / 8 | S4: filed as `navigation`; S8: filed as `navigation` | Partly covered recipe is `skill-gap`; correction is `papercut` or `automated-checks` |
| 4 | 8 / 8 | none | none |

Whole-run checks passed in every run. Four runs, one sample each: the final run shows the skill can pass, not that it always does.
