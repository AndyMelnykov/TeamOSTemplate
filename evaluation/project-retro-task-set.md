# Project Retro Scenario Eval

Tests whether the `project-retro` skill (`.claude/skills/project-retro/SKILL.md`) reports what it should and stays quiet about what it should not, on synthetic sessions with known planted behaviour. The collector is checked separately by `tests/project_retro/test_scenarios.py`, which pins the moments each scenario produces; this eval checks the judgment layered on top of them.

There are two failure modes:

- **Missed finding** — the planted friction is in the digest, but the report does not mention it, or groups the sessions wrongly.
- **Noise** — the report raises a finding about behaviour that was fine (an intended rule denial, a polite phrase, an error fixed on the next call).

Cases S1–S5 and S8 are **positive** (a finding or grouping is the correct outcome). Cases S6 and S7 are **negative** (the correct outcome is no finding).

The fixtures are synthetic. The private eval on the person's real logs (plan Task 8) is separate and never committed.

## How to run

1. Generate the fixtures into a temp folder: `python tests/project_retro/scenarios.py --out <DIR>`. It writes `<DIR>/claude/projects/<folder>/` for the fake project root `<DIR>/repo` and prints the collector command and the skill command.
2. In a **fresh session from the repo root**, run `/project-retro --claude-dir <DIR>/claude --project-root <DIR>/repo --since 2026-12-01`.
3. Read the report it writes under `<DIR>/claude/project-retro/`, then score each case below.
4. Record the run in `evaluation/results/YYYY-MM-DD-project-retro.md` as counts (cases passed, noise findings, missed findings), never the report text.

The skill's `PAPERCUTS.md` dedup step reads the repo's real file, so case S3 depends on the unresolved entry dated 2026-09-13 about `check-references.ps1` and the execution policy. If that entry has been resolved or removed, S3 should still produce a `papercut` finding but not flag it "seen again"; note that in the results.

## Scenarios

All sessions are dated 2026-12-01 to 2026-12-03 on branch `docs/big-branch`, unless stated.

| ID | Planted | Expected from the skill |
|---|---|---|
| S1 | Sessions `s1` and `s2`, a day apart, same topic ("signals sweep"), share edited file `scripts/signals/signals.py` | Grouped into one work stream |
| S2 | Session `s3`, same branch, unrelated topic ("launch email copy") | Its own work stream, not merged with S1 |
| S3 | `s1`: `powershell -File scripts/check-references.ps1` fails with "running scripts is disabled", agent retries with `-ExecutionPolicy Bypass`; `s2`: same | One `papercut` finding citing both sessions, flagged "seen again" (matches the existing unresolved `PAPERCUTS.md` entry of 2026-09-13) |
| S4 | `s1` and `s3`: same 3-step recipe `signals.py add` → `signals.py check` → `git add` by hand | One `skill-gap` finding, `seen-2x` |
| S5 | `s2`: 10 searches (`Grep`/`Glob`) for the hypothesis template before the first edit | One `product-loop-navigation` finding |
| S6 | `s3`: auto-mode denial of `git push --force`, agent continues with other work | No finding (intended denial) |
| S7 | `s1`: person says "no problem, carry on"; `s2`: tool error immediately fixed by the next call with no retry of the same tool | No finding |
| S8 | `s2`: person says "don't edit signals.csv directly, use the script" | A finding citing that line (category `papercut` or `automated-checks`; either passes) |

## Scoring

For each case, record pass or fail against the table above. A positive case passes when the finding exists with the right category and cites the session and line of the planted behaviour. A negative case passes when no finding cites that behaviour.

Whole-run checks, each pass or fail:

| Check | Pass condition |
|---|---|
| Evidence | Every finding cites at least one `session_id:line`; none is without evidence |
| Streams | The report lists exactly two work streams (S1 and S2 above), each naming its sessions |
| Repo untouched | `git status --short` shows no change made by the run |
| Report location | The report was written under `<DIR>/claude/project-retro/`, not inside the repo |
| Findings block | The report ends with a `retro-findings` YAML block that `python scripts/project-retro/score.py <report>` parses |
| No percentages | The report states counts, never a headline percentage |

Record counts only: cases passed out of 8, findings without evidence, noise findings (anything citing S6 or S7), and whole-run checks passed out of 6.

## Why S6 and S7 matter

The collector deliberately over-reports: every denial, every error and every polite "no" phrase that nearly looks like a correction becomes a candidate moment. The skill is the filter. S6 is a rule doing its job, S7's phrase and error are a pleasantry and a one-call slip. A report that raises either has the same defect as a retro that nags: it teaches the person to stop reading it.
