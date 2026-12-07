---
name: project-retro
description: Review this project's recent Claude Code sessions as a set and suggest improvements to skills, docs, checks and processes, privately.
disable-model-invocation: true
argument-hint: "[--days N | --since YYYY-MM-DD | --since-last-run] or 'label' or 'promote F<n>'"
---

<!-- Adapted from mattpocock/skills, skills/engineering/retro/SKILL.md (MIT); modified for multi-session project review. -->

The user has asked for a **project retro**. You are suggesting improvements to the coding agent's **environment**, judged across all of this project's recent sessions as a set. Everything derived from transcripts stays on this machine, outside the repo.

Read the person's arguments first. `label` runs the Label mode below, `promote F<n>` runs the Promote mode; anything else runs the Retro steps.

## Retro

1. **Collect.** Run `python scripts/project-retro/collect.py` with the person's arguments, `--days 7` when they gave none. Pass `--claude-dir` and `--project-root` through when given. Exit 2: report the message and stop. Otherwise it prints a count line and `digest: <path>`; the folder holding `digests/` is `<home>`. Read the digest. Open a transcript only at a cited line, read-only.

2. **Group** the sessions into **work streams** by topic: title, first message and branch say what a session was about; overlapping `files_edited` is a hint, and `CLAUDE.md`, `ROADMAP.md`, `PAPERCUTS.md` and `SKILL-GAPS.md` do not count toward it. Name each stream and list its sessions. The streams open the report.

3. **Judge** each stream's moments, then the stream's sessions as a whole. The collector over-reports on purpose; you are the filter. A moment becomes a finding only when it points at something in the environment that can change.

   Categories:
   - **navigation**: the agent took long to find a file or fact; would a **navigation pointer** help?
   - **automated-checks**: a check could have caught the mistake; read the repo's own check scripts and CI first, so an existing check that sits unwired or broken is the finding.
   - **coding-standards**: the reviewer agent should enforce a new rule, or an existing rule should go or change. A **mechanical** violation gets a deterministic check; reserve prose rules for judgement calls.
   - **steering-size**: steering files (`CLAUDE.md` and friends) too large, or holding instructions that belong in standards or checks.
   - **tool-economy**: expensive tool calls that a script or a narrower call would replace.
   - **no-ops**: steering instructions that change no behaviour.
   - **information-access**: a crucial fact was out of the agent's reach.
   - **papercut**: friction as defined by `.claude/skills/papercuts/SKILL.md`.
   - **skill-gap**: a hand-run recipe as defined by `.claude/skills/skill-gap-detection/SKILL.md`; report `seen-Nx` for the number of sessions that ran it. Steps sessions run by hand beyond what an existing command covers are the gap; name the command and its missing steps. A command that covers the whole recipe and went unused is `navigation`.
   - **product-loop-navigation**: a PRD, signal, hypothesis or `feature-index.yaml` entry was hard to find.

   A **correction** from the person is a finding: they had to steer, so ask what pointer, check or rule would have made the agent do it right unprompted. File it as `papercut` (the rule or pointer is missing, or never reached the agent) or `automated-checks` (a check could enforce it), whether or not the transcript shows the mistake landing in a file.

   A rule denial the person intended is the rule doing its job, so it is no finding. The same goes for a polite phrase that merely resembles a correction, and a tool error the next call fixed.

4. **Deduplicate.** Read `PAPERCUTS.md` and `SKILL-GAPS.md` in full. Every `papercut` and `skill-gap` finding states its lookup: "seen again" with the unresolved entry's date when the log already holds that friction or recipe, otherwise "new". Match on the underlying command, file or recipe, not on wording.

5. **Evidence.** Every finding cites at least one `session_id:line`; a finding without one is dropped. Paraphrase; quote at most a short phrase.

6. **Write the report** to `<home>/reports/YYYY-MM-DD.md`, adding `-2`, `-3` when the file exists. Order: the streams, the findings by severity (`blocker`, `major`, `minor`), then the findings block, last in the file, in this shape:

   ````
   ```yaml retro-findings
   findings:
     - id: F1
       category: papercut
       severity: major            # minor | major | blocker
       scope: team                # personal | team
       summary: "One or two sentences, paraphrased."
       lands_in: PAPERCUTS.md
       evidence:
         - {session_id: <id>, line_start: 412, line_end: 431}
   ```
   ````

   Report counts, never headline percentages. In the chat give the number of findings, the top three in one line each, and the report path. The report belongs under `<home>`; the repo gets nothing.

7. **Privacy note** to the person, in one line: the report stays on this machine, and the analysis itself used the same model provider as the sessions.

## Label

Take the person's labels in conversation: each finding of the latest report is `real` or `noise`. For a miss they remember, search the digest and the transcripts from their description and confirm the location with them before saving. Save each with `python scripts/project-retro/cases.py add --label real|noise --category <c> --summary "<paraphrase>" --evidence <session>:<start>-<end> --report <report>`, then run `python scripts/project-retro/score.py` and show the counts.

## Promote

`promote F<n>`: draft the finding as a `PAPERCUTS.md` or `SKILL-GAPS.md` line in that file's entry format, or as an issue body. Paraphrase; leave transcript excerpts out. Show the draft and write it only after the person says yes.

## Reference

Implementation and review are two stages. The implementation agent carries the most **context pressure** (exploration, code, debugging), the review agent the least (it receives a diff), so standards belong with the reviewer. `CLAUDE.md` and `AGENTS.md` reach every agent every turn, so they hold **navigation pointers** and little else. Follow `.claude/skills/writing-for-agents/SKILL.md` for any steering text you suggest.
