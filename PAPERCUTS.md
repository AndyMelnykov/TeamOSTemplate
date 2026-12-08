# Papercuts

A running log of friction agents hit while working in this repo — dead-end tool calls, broken links, misleading docs, footgun configs, missing helpers. The point isn't to fix things in the moment; it's to leave a trail so a human (or another agent) can review the backlog later and fix what keeps costing time.

This is a markdown-only adaptation of the [papercuts](https://github.com/steveruizok) concept — an append-only log instead of a CLI + JSONL file, so it works in any repo with no install step. Copy this file and `.claude/skills/papercuts/` into another repo to reuse the practice there.

## How agents use this

See [.claude/skills/papercuts/SKILL.md](.claude/skills/papercuts/SKILL.md) — it fires automatically when an agent hits friction mid-task. Short version: don't stop to fix it, don't ask permission, append one line under **Log** below, then keep going.

## Entry format

```
- **YYYY-MM-DD** [tag] What you hit, and what would have prevented it. (severity, status)
```

- **tag** — free-form area, e.g. `tooling`, `docs`, `config`, `build`, `test`
- **severity** — `minor` (annoyance) / `major` (time sink) / `blocker` (hard wall, had to work around it)
- **status** — `unresolved` when filed; flip to `resolved` (never delete the entry) once someone fixes the underlying issue, ideally noting the fix

## Reviewing the backlog

Periodically skim **Log** below for repeat offenders — the same tag or file coming up more than once is a signal worth acting on. Fix the underlying problem, then flip the entry's status to `resolved`.

## Log

<!-- Newest entries at the bottom. Append here — do not edit or remove existing entries. -->

- **2026-08-31** [docs] `docs/agents/domain.md` documents a `docs/adr/` convention for repo-wide decisions, but nothing in the root `CLAUDE.md` doc index pointed to it before this entry — an agent writing its first ADR had to already know to open `domain-modeling/SKILL.md` to discover the path. Fixed by adding an explicit `docs/adr/` row to the root doc index. (minor, resolved)
- **2026-09-04** [docs] `product-development/product/strategy/plans/example_product-competitive-strategy-plan.md` referenced `strategy/vision/example_product-platform-vision.md` as a source file, but the actual file on disk is `strategy/vision/platform-vision.md` — a name that never existed. Fixed the reference while re-theming this file; would have cost the next agent that runs this plan a failed read. (minor, resolved)
- **2026-09-12** [docs] `.claude/commands/customer-call.md` Step 5c and `product-development/product/customers/CLAUDE.md` say feature requests are logged to "Linear / Jira / Asana," but `docs/agents/issue-tracker.md` and root `CLAUDE.md` establish GitHub Issues (via `gh`) as this repo's actual tracker — the two docs disagree on where a feature request ends up. Would have designed the new feature-request-intake command against the wrong tracker if not cross-checked against `docs/agents/issue-tracker.md` first. Fixed by updating both docs to point at GitHub Issues / `/feature-request-intake`. (minor, resolved)
- **2026-09-13** [tooling] The plan/CPO-check verification command `powershell -File scripts/check-references.ps1` fails with "running scripts is disabled on this system" on a stock Windows PowerShell execution policy — needed `powershell -ExecutionPolicy Bypass -File scripts/check-references.ps1` instead. Every plan/command in this repo that documents the bare form should note the `-ExecutionPolicy Bypass` fallback. (minor, unresolved)
- **2026-09-13** [docs] `product-development/product/PRDs/shared-components-prd.md` is missing the `## Sources` section required by `product-development/product/PRDs/CLAUDE.md`'s 7-section template — discovered while dry-running the Step 6 CPO check's new Review Tier item against it. Out of scope for the Review Tier work; a future pass should backfill Sources here the same way `ai-gen-v3-prd.md` was backfilled. Backfilled per the `ai-gen-v3-prd.md` pattern (integrity-check `prd-missing-sections` finding). (minor, resolved)
- **2026-09-14** [tooling] Local `main` had never been fetched/updated since 2026-07-30 while `origin/main` was already current through PR #19 (2026-09-12) — computing `git log main..HEAD` / `git diff main..HEAD` against the stale local ref produced a 404-file, 58-commit diff that looked like it included the whole repo's history, when the real diff against `origin/main` was 14 files / 11 commits. `git fetch origin main` before diffing against a named base branch would have caught this immediately. (minor, resolved — fixed locally by fetching before diffing this session; recurs for the next agent unless local `main` is kept in sync)
- **2026-11-03** [docs] Root `CLAUDE.md` "Domain docs" says there is a `CONTEXT-MAP.md` at the repo root plus a `CONTEXT.md` per functional area under `product-development/<area>/` and `team/`, but no `CONTEXT-MAP.md` exists and the only `CONTEXT.md` files are under `product/PRDs/{billing,extraction-quality}/`. An agent following the pointer hits a dead end. Either create the map or reword the section to match what exists. (minor, resolved: `CONTEXT-MAP.md` created and the section reworded in the product-loop vision docs plan, 2026-11-03)
- **2026-11-03** [docs] `product-development/product/Insights/CLAUDE.md` lists `customer-support/` and `customer-success/` subfolders in its folder tree, but neither exists on disk (only `customer-research-reddit/`). Mark them as "create when first used" or drop them from the tree. Fixed by Plan 1: `Insights/` migrated into `signals.csv` and removed. (minor, resolved)
- **2026-11-03** [docs] The product-loop plans index said Plan 1 adds the root `pytest.ini`, but Plan 0 Task 1 creates it (and Plan 0 had to run first); fixed the index wording. Plan text that restates another plan's deliverable drifts — cross-reference instead. (minor, resolved)
- **2026-11-03** [docs] Plan 1 Task 2 Step 5 expects `git grep 'INS-|SRC-|Insights/'` to hit only historical docs after the migration, but README, `.claude/commands/prd.md`, `reference/*`, ROADMAP, `product/CLAUDE.md` and the integrity-check code still name the old paths until Tasks 3-5 land; the step should list which files are expected to remain. Also Task 3's `tests/integrity_checks/test_signals.py` shares a basename with `tests/signals/test_signals.py` (pytest import-file mismatch without `__init__.py` or importlib mode). Fixed: plan text corrected and `pytest.ini` uses importlib mode. (minor, resolved)
- **2026-11-06** [docs] `credit-usage-dashboard-prd.md` names usage categories extraction/routing/signature while its RFC and the dashboards doc say extraction/refinement/publish (automation run/edit/publish); found while backfilling ACs and recorded as Open Question 7 in the PRD. One of the two needs correcting by the PRD owner. (minor, unresolved)
- **2026-11-09** [test] `tests/signals/fixtures/analytics/investigation-table-plain.md` is a verbatim copy of a real report, so its relative links (`../../metrics/...`, `../../queries/...`, `../../schemas/...`) break in `tests/`, and `scripts/check-references.ps1` fails with 3 broken references (Plan 4 Task 4 needs it clean). Fixed by turning the links into inline code spans, which the checker ignores. Fixtures copied from real docs need their relative links neutralised. (minor, resolved)
- **2026-12-05** [docs] On a clean `origin/main` checkout, `scripts/check-references.ps1` fails with 6 broken references: `README.md` and `ROADMAP.md` link into `docs/superpowers/plans/`, which PR #46 made local-only (gitignored). Every PR's link check now fails for reasons unrelated to it. Either drop or soften those links on `main`, or have the checker skip gitignored targets. (minor, unresolved)
- **2026-12-06** [tooling] The plans' commit steps (`git add <files> && git commit`) also commit anything already staged: a pre-staged deletion of `docs/gap-analysis-product-loop-2026-11-03.md` was swept into the project-retro Task 4 commit and had to be split out before pushing. Commit steps should use `git commit <paths>` (only the named files), or check `git diff --cached --name-only` first. (minor, unresolved)
- **2026-12-07** [tooling] `evaluation/project-retro-task-set.md` says to run the skill "in a fresh session" but `claude` is not on PATH under VS Code on Windows; I had to find the extension's bundled `claude.exe` and work out a headless `-p` invocation with allowed tools. Documenting that command in the task set would have prevented it. (minor, unresolved)
