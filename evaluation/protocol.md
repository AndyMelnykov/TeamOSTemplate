# Evaluation Protocol

Does the Product OS structure help an agent answer product questions, compared with the same content kept the way teams kept it before agents?

## Conditions

Both conditions are copies of the repo at one git ref. The repo itself is never modified.

| Condition | What the agent gets |
|---|---|
| **Product OS** | The repo as committed, minus `evaluation/` (the answer keys) and the local-only `docs/superpowers/` plans. |
| **Traditional** | The documents a team kept in SharePoint or a shared drive a few years ago: PRDs, strategy, competitive research, launch emails, sales enablement, processes, platform overview, design, engineering RFCs, plans and bug investigations, data-engineering docs, analytics (metrics, queries, schemas, dashboards, experiments, investigations, playbooks), account notes and meeting docs written by people. |

The traditional copy removes:

- **Maps and indexes:** every `CLAUDE.md`, `README.md`, `CONTEXT.md`, `CONTEXT-MAP.md`, `AGENTS.md`, `feature-index.yaml`, `analytics/data-catalog.yaml`, `analytics/dashboards.md`.
- **Agent-era artifacts:** `reference/`, `signals/`, `analytics/snapshots/`, `analytics/metric-watch.yaml`, `product/workflows/`, hypothesis docs, meeting transcripts and summaries, and customer call transcripts and summaries.
- **Repo tooling:** `.claude/`, `.github/`, `scripts/`, `tests/`, `templates/`, `docs/`, `team/` and the root files (`ROADMAP.md`, `PAPERCUTS.md`, `SKILL-GAPS.md`, `LICENSE` and the rest).

Files are only deleted, never rewritten. A kept document can still mention a file the traditional copy lacks (for example, a PRD that points to `reference/metrics.md`); that is how such documents looked when the source of truth lived elsewhere. The exact rules are in `scripts/evaluation/eval_conditions.py`.

## Runs

- **Tasks:** the seven tasks in [`task-set.md`](task-set.md); prompts, per-condition expected answers and grading rules are in [`tasks.yaml`](tasks.yaml).
- **Prompt:** identical in both conditions: the task prompt plus one line asking the agent to work only from the repository and end with a `Sources:` list of file paths. Neither condition is told how the repo is organized; in the Product OS copy, the root `CLAUDE.md` loads automatically, as it does for any Claude Code session in the repo.
- **Agent:** Claude Code headless (`claude -p`), Claude Sonnet 5.5, effort `high`, tools Read, Glob, Grep and Write (Write limited to the copy).
- **Isolation:** each run starts a fresh session in a fresh copy outside the repo folder, with user settings, plugins and MCP servers off (`--setting-sources project --strict-mcp-config`), no git history and no session persistence.
- **Samples:** three runs per task per condition (42 runs). Runs are interleaved across conditions.

## Grading

Claude Opus 5.5 grades each run as an LLM judge, against the expected answer and grading rule for that task and condition. The judge sees the task, the expected answer and sources, the agent's final answer, the files it read, the paths it cited (with any that do not exist in its copy flagged), and any files it wrote. It is not told the condition name, though for tasks 3 and 6 the expected answer differs by condition and so reveals it.

## Metrics

| Metric | How it is measured |
|---|---|
| Task completion accuracy | Judge grade: correct (1), partial (0.5) or incorrect (0) |
| Wrong-source rate | Share of runs where the judge finds the answer relies on an outdated, conflicting or duplicate source, or cites a path that does not exist |
| Citation accuracy | Share of runs whose `Sources:` list includes an expected source (for tasks with no documented source: cites real files and invents no canonical one) |
| Files opened | Distinct files read with the Read tool |
| Search calls | Grep and Glob calls. Grep can return file content, so a run can answer with zero files opened |
| Context tokens | Input tokens processed across all turns, including cache reads and writes, from the session's usage totals |
| Time to answer | Wall-clock time of the session |

## Running it

```bash
python scripts/evaluation/evaluate.py build  --out <work-dir> --ref <git-ref>
python scripts/evaluation/evaluate.py run    --out <work-dir>
python scripts/evaluation/evaluate.py judge  --out <work-dir>
python scripts/evaluation/evaluate.py report --out <work-dir> --dest evaluation/results/YYYY-MM-DD-run
```

`<work-dir>` must be outside the repo. `run` and `judge` skip work already done, so both can be resumed. The CLI uses the newest Claude Code binary bundled with the VS Code extension, then `claude` on `PATH`; override with `--claude` or `CLAUDE_BIN`. Opus 5.5 needs Claude Code 2.1.280 or newer.

## Reporting

Each run gets `evaluation/results/YYYY-MM-DD-run.md` with the aggregate deltas at the top, plus a `YYYY-MM-DD-run/` folder holding `runs.csv` (one row per run), `answers.jsonl` (each answer with the judge's rationale) and `summary.md`. Raw transcripts stay in the work directory.
