# Project retro: a private, multi-session review of Claude Code logs

**Date:** 2026-12-04
**Status:** Draft, awaiting approval
**Research behind it:** [docs/research/2026-12-04-session-log-analysis-privacy.md](../../research/2026-12-04-session-log-analysis-privacy.md)

## Why

Every self-improvement mechanism in this repo (`PAPERCUTS.md`, `SKILL-GAPS.md`, their digest checks) depends on an agent noticing friction *during* a session and choosing to log it. Nothing looks back afterwards. `SKILL-GAPS.md` is still empty after three months of work, which suggests agents rarely self-report.

The user wants a tool that reads the Claude Code session logs for **one project**, across **a set of sessions** rather than one (they routinely split a piece of work across sessions to manage the context window), and gives that person **suggestions**: how they, or the whole team, could improve the repo's skills, docs, checks and processes.

The intended setting is a team of product managers, each running Claude Code (mostly the official VS Code extension) on their own machine against this shared repo. Session logs are personal. Today the user works alone, but the design must already hold for the team case.

## Goals

- Review all sessions of one project in a time window, grouped into **work streams** (sessions on the same git branch), so patterns that span session breaks are visible.
- Produce suggestions specific to this repo: papercuts, skill gaps, missing navigation pointers, missing automated checks, steering that does nothing, missing information access. Each one cites the session and line it came from.
- Keep everything derived from transcripts private to the person whose machine it ran on.
- Make the skill measurable: evals that score its findings, including a private set labelled from the user's own logs, so tuning it is evidence-driven.

## Non-goals (v1)

- Applying any change. The skill proposes; the person decides what, if anything, to promote into the repo.
- A team-level rollup or dashboard. With 2-5 people any aggregate identifies individuals (Viva and Copilot both refuse group views under 5; see the research note).
- Analysis across projects, token/cost analytics (`/insights`, ccusage and others cover those).
- Running on a schedule and notifying by email. That is Stage 2, outlined at the end, built only after Stage 1's evals show the findings are worth reading.

## Anti-goals (would make this a failure even if it works)

- **Generic advice.** The documented weakness of the upstream `retro` skill is that the agent "invents generic advice to satisfy the retro categories". A finding with no `session:line` evidence is dropped, not reported.
- **Leaking transcript content into the shared repo.** No report, digest, excerpt or eval label derived from real logs is ever written inside the repo.
- **An unread report.** If a weekly report is long and noisy the person stops opening it. Fewer, ranked, evidenced findings beat coverage.
- **The system changing itself.** Nothing is written to skills, docs, `CLAUDE.md`, `PAPERCUTS.md` or `SKILL-GAPS.md` unless the person asks for that specific finding to be promoted.

## Constraints

- **Logs are local and short-lived.** `~/.claude/projects/<project-slug>/<session-id>.jsonl`, plus `<session-id>/subagents/agent-*.jsonl`. Claude Code deletes them after `cleanupPeriodDays` (default 30). The user does not want to change that default. Anything worth keeping for evals must be saved before then, outside the repo.
- **The transcript format is undocumented and changes.** Records seen today include `user`, `assistant`, `attachment`, `ai-title`, `api-request` and a dozen others; fields the collector can rely on today include `type`, `sessionId`, `timestamp`, `cwd`, `gitBranch`, `entrypoint` (`claude-vscode` for the extension), `isSidechain`, `message.content[]` with `tool_use` / `tool_result` blocks (`is_error`), `permissionDecision`, `aiTitle`. The collector must ignore unknown record types and fail soft on missing fields.
- **Project scoping is built into Claude Code.** Each folder opened in VS Code (or the desktop app, or the CLI) gets its own log folder: the working directory with path separators and `:` replaced by `-` (here `c--Projects-ProductTeamOS-TeamOSTemplate`), and every record carries `cwd`. On the user's machine nine projects each have their own folder, with no mixing. Reading this repo's folder alone gives exactly this project's sessions.
- **Retention is not uniform.** Some `claude-desktop` sessions on the user's machine are older than 30 days, so the collector must filter by the window itself, not rely on deletion.
- **Analysis still involves a model call.** The judging agent sends transcript excerpts to the model provider, exactly as the original sessions did. Docs must say "the report stays on your machine", never "nothing leaves your machine".
- **Platform.** The user is on Windows; teammates may be on macOS. Python (as in `scripts/signals/`, `scripts/integrity-checks/`) and pytest (root `pytest.ini`) are the repo's tooling.
- **Licences.** Upstream code is MIT; keep the licence notice and attribution in each copied file.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Use Claude Code's built-in `/insights`** | No build. But it is part of the Claude Code binary, so it can't be edited or evaluated, uses generic categories, spans all projects, and knows nothing about this repo's papercuts/skill-gaps. | Rejected: fails "project-specific" and "measurable". |
| **B. Fork existing open-source skills and adapt them, with evals from the user's own logs** | Reuses a proven judging prompt and working log parsing; we write only the parts nobody has (multi-session, privacy, evals). | **Chosen**, by the user. |
| C. Write from scratch | Full control, but re-solves log parsing and prompt design that upstream already solved. | Rejected: the user wants to start from popular, maintained work. |

Within B, the bases:

- **Judging skill: [mattpocock/skills `retro`](https://github.com/mattpocock/skills/blob/main/skills/engineering/retro/SKILL.md)** (MIT). Proposal-only, severity-ranked, categories aimed at the agent's environment, already calls `writing-for-agents` (installed here). Same author as 14 skills already in `skills-lock.json`. Limitation it inherits: one session at a time, coding-centric categories.
- **Collector: [BayramAnnakov/claude-reflect](https://github.com/BayramAnnakov/claude-reflect)** (MIT, ~2k stars). `scripts/lib/reflect_utils.py` and `extract_tool_errors.py`, `extract_tool_rejections.py`, `extract_session_learnings.py` already parse session JSONL, scope to one project (`--project`) and detect tool errors, rejections and user corrections, cross-platform.
- Considered and not used as a base: ykdojo `review-claudemd` (closest shape, 15-20 recent sessions, but no stated licence), athola `friction-detector` (MIT; its candidate → graduated-rule tiers are a useful idea for Stage 2 repeat counting), claude-doctor and joelclaw (no licence).

## Design

Three parts plus a private data folder.

### 1. Private data folder (outside the repo)

`~/.claude/project-retro/<project-slug>/` holds everything derived from transcripts:

```
digests/YYYY-MM-DD.json      collector output for one run
reports/YYYY-MM-DD.md        the person's report
evals/cases.yaml             private labelled cases (see Evals)
evals/excerpts/<case-id>.txt saved transcript excerpts, kept past the 30-day deletion
state.json                   last run's window end, for "since last run"
```

Reports and digests older than `cleanupPeriodDays` are deleted by the collector at the start of each run, so derived data lives no longer than its source. `evals/` is exempt: the person chose to keep those cases.

### 2. Collector script: `scripts/project-retro/collect.py`

Deterministic, no model calls. Adapted from claude-reflect's `lib/reflect_utils.py` and extractors, with attribution.

- **Input:** project root (default: current directory, mapped to its project folder), window `--since YYYY-MM-DD` or `--days N` (default 7) or `--since-last-run`, optional `--entrypoint` filter (default: all; the user's sessions are all `claude-vscode` today, but CLI sessions on the same project are equally relevant).
- **Reads:** every main session file in the project folder whose records fall in the window, plus its `subagents/*.jsonl`. Excludes the current session and earlier project-retro runs.
- **Records per-session context** for grouping: `aiTitle`, the person's first message (truncated), `gitBranch`(es), start/end time, entrypoint, and files edited. It does not group; the skill does (below). Git branch is not a usable grouping key: in the user's logs 12 of 14 sessions sit on one long-running branch covering many topics.
- **Extracts candidate moments**, each with `session_id`, `file`, `line`, `timestamp`, `work_stream`, `kind`, and a short excerpt (a few hundred characters, with secret-looking tokens masked using claude-reflect's patterns):
  - `tool_error`: a `tool_result` with `is_error: true`, and whether the next tool call retried the same tool.
  - `rejection`: a tool call the person declined (rejection text in the tool result).
  - `denied_by_rule`: a tool call blocked by permission rules or the auto-mode classifier (`permissionDecision` with `source: config`). Kept separate from `rejection`: a denial that was intended and that the agent worked around cleanly is noise; repeated denials of the same harmless action are friction (a permissions papercut).
  - `interrupt`: the person interrupted the agent.
  - `correction`: a person's message that corrects the agent (claude-reflect's correction detection).
  - `long_search`: a run of N or more read/search calls (`Read`, `Grep`, `Glob`, `Bash` with `ls`/`find`/`grep`) before the first write in a turn. Navigation candidate.
  - `repeated_recipe`: the same sequence of three or more tool/command steps appearing in two or more sessions in the window. Skill-gap candidate.
- **Output:** one JSON digest to the private folder, plus a printed count line (`S sessions, W work streams, M moments by kind`) in the style of `analytics_sweep.py`.

### 3. Skill: `.claude/skills/project-retro/SKILL.md`

A fork of `retro`, renamed because it reviews a project's set of sessions, not one session. **Not** recorded in `skills-lock.json`: that file only has `source` / `skillPath` / `computedHash` fields, and an installer re-syncing against upstream could overwrite the fork. Provenance (upstream repo, path, commit, MIT notice, "modified") goes in a comment at the top of `SKILL.md` instead. `disable-model-invocation: true`: it runs only when the person types `/project-retro`.

Changes from upstream:

1. **Run the collector first** and read the digest. Open transcripts only at cited lines, read-only, for context around a moment.
2. **Group sessions into work streams by topic, then judge per stream**, not per session, so a struggle that spans a session break counts once, with all its evidence. The agent groups using each session's title, first message and branch, with overlapping edited files as a hint (ignoring hub files every session touches, such as `CLAUDE.md`, `ROADMAP.md`, `PAPERCUTS.md`). The report lists the streams it formed, so the person can see and correct a wrong grouping. A wrong grouping only blurs a finding; it never invents one, because evidence stays per `session:line`.
3. **Categories:** keep upstream's seven (navigation, automated checks, coding standards, global steering size, tool economy, no-ops, information access) and add this repo's:
   - **Papercut:** matches the triggers in `.claude/skills/papercuts/SKILL.md`, and no entry in `PAPERCUTS.md` already covers it.
   - **Skill gap:** a `repeated_recipe` (or a hand-run recipe seen once that an existing `SKILL-GAPS.md` entry describes), judged by `.claude/skills/skill-gap-detection/SKILL.md`; report the count across sessions as `seen-Nx`.
   - **Product-loop navigation:** the agent struggled to find a product artifact (PRD, signal, hypothesis, feature-index entry) that `feature-index.yaml` or a `CLAUDE.md` doc index should have pointed to.
4. **Every finding cites evidence** as `session-id:line` (one or more) and is dropped without it. Each finding states category, severity, what happened (one or two sentences, paraphrased), the proposed change, where it would land (`PAPERCUTS.md`, `SKILL-GAPS.md`, a skill, a doc, a check, an issue), and **scope**: personal habit or team-wide.
5. **Deduplicate** against existing `PAPERCUTS.md` and `SKILL-GAPS.md` entries; an existing unresolved entry that recurred is reported as "seen again", which is itself useful.
6. **Write the report** to `reports/YYYY-MM-DD.md` in the private folder, findings in severity order, plus a fenced YAML block listing the same findings in structured form (for eval scoring). Show the person a short summary in chat and the report path.
7. **Promotion is a separate, explicit step.** When the person picks a finding to share, the skill drafts the one-line `PAPERCUTS.md` / `SKILL-GAPS.md` entry or issue text in paraphrase, with no transcript excerpts, and writes it only on their go-ahead.
8. **Never** edit repo files otherwise, and never write anything derived from transcripts inside the repo.

### 4. Evals

Two sets, because real cases are private.

- **Committed, synthetic** (shareable with the team):
  - `tests/project_retro/fixtures/` holds made-up session JSONL files in the real format: a planted tool error with retry, a rejection, a rule denial, an interrupt, a correction, a long search, a recipe repeated across two sessions, two sessions on the same topic a day apart, a session outside the window, a subagent file, plus noise that must not be flagged (a tool error the agent immediately recovered from, a normal clarification that isn't a correction).
  - `tests/project_retro/test_collect.py` (pytest) checks the collector finds exactly the planted moments, records per-session context, respects the window and includes subagents.
  - The task set includes a grouping case: the two same-topic sessions must land in one work stream, and an unrelated session on the same branch must not.
  - `evaluation/project-retro-task-set.md` is a scenario task set in the pattern of `evaluation/papercuts-task-set.md`: for each fixture set, the findings the skill should report and the ones it must not.
- **Private, from the user's logs** (`~/.claude/project-retro/<slug>/evals/`):
  - **Bootstrap:** run `/project-retro --days 30` on the current sessions. The person labels each finding `real` or `noise`, and adds findings it missed that they remember. Each label is stored in `cases.yaml` with its evidence location and a saved excerpt (so it survives log deletion).
  - **Labelling is a skill step, backed by a script.** The person labels in conversation ("3 is real, 5 is noise; it missed the time I couldn't find the hypothesis template"). For a remembered miss, the skill searches the digest and transcripts from the description and confirms the location with the person. `scripts/project-retro/cases.py` writes and validates `cases.yaml` and saves excerpts; the agent never hand-edits the YAML. A miss that can't be located is stored as `unlocated` and reported in its own count, not matched.
  - **Scoring:** `scripts/project-retro/score.py` matches the YAML findings from a report against `cases.yaml` by evidence location (same session, overlapping lines) and prints counts: real found, noise reported, real missed. Counts, never headline percentages (per `evaluation/skill-acceptance-protocol.md`).
  - **Use:** re-score after every change to the skill or collector. A change that flips more `real` to missed than it removes `noise` is rejected.
  - Each weekly run can add new labelled cases, so the set grows from the person's own work.

## Stage 2 (outline only; designed after Stage 1's evals are trusted)

- A weekly local scheduled task (Windows Task Scheduler; launchd/cron elsewhere) runs Claude Code headless with `/project-retro --since-last-run` and read-only tools.
- A separate notifier script, not the agent, sends a **content-free** "your weekly project retro is ready" email. It reads the recipient from a per-user config file in the private folder (or the person's Claude account email), never from the repo, and the agent has no email tool, so the agent can't pick or change the recipient. The report itself never travels by email.
- Repeat counting across weeks (an idea from athola `friction-detector`): a finding seen in several weekly runs rises in severity.

## Decided by the user

- Fork, not build from scratch; base on popular, maintained skills (Matt Pocock's `retro` + claude-reflect's extractors).
- Review a set of sessions for one project, not one session.
- Suggestions only; no automatic changes.
- Private to the person whose logs were analysed; the team sees only what that person chooses to share.
- Delivery (Stage 2): full report stays local, email carries only a "ready" notice, recipient fixed by a script.
- Weekly cadence; keep the default 30-day log retention.

## My calls (correct any)

- Names: skill `project-retro`, scripts in `scripts/project-retro/`, private folder `~/.claude/project-retro/<slug>/`.
- Work streams are grouped by topic, by the agent, with edited files as a hint (git branch was tried and rejected against the user's real logs).
- Permission-rule and auto-mode denials are collected as their own kind, `denied_by_rule`.
- The fork records its provenance in `SKILL.md`, not in `skills-lock.json`.
- Labelling eval cases is a skill step backed by `cases.py`; misses that can't be located are counted separately.
- All entrypoints included by default, with a filter flag.
- Derived reports and digests are deleted on the same 30-day schedule as logs; private eval cases are kept.
- Git worktrees (which get their own project folders) are out of v1.

## Left to the builder

- Exact thresholds (`long_search` N, minimum recipe length, excerpt size) and correction-detection patterns, tuned against the evals.
- How much of claude-reflect's code to copy versus rewrite, as long as attribution and the MIT notice stay.
- Report wording and layout, within the rules above.
