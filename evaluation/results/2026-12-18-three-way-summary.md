# Three setups compared: plain folders vs. Product OS vs. Product OS + Graphify

Summary written 2026-12-18 from runs that already exist; no new runs were made. Branch `eval/graphify`.

| Setup | What the agent gets |
|---|---|
| **Traditional** ("without anything") | The same documents as plain folders: no `CLAUDE.md` routers, no `feature-index.yaml`, no `reference/`, no signals, no hypotheses, no call summaries |
| **Product OS** ("agents.md and stuff") | The repo as committed: root `CLAUDE.md`, per-folder routers, `feature-index.yaml`, `reference/` |
| **Graphify on top** | Product OS plus a generated knowledge graph, its MCP tools, hooks and always-on instructions |

Sources: [2026-12-11 run](2026-12-11-run.md) (7 tasks, 63 runs, all three setups, this repo at ~480 files), [t0 and t1 scale runs](2026-12-18-scale.md) (10 tasks, 90 runs per tier, Product OS and Graphify only), and the analysis in `docs/presentations/changes analysis graphify.md`.

## Side by side

| | Traditional | Product OS | Product OS + Graphify |
|---|---|---|---|
| Accuracy, 7 tasks, ~480 files (2026-12-11) | 93% | 95% | 98% (one run's difference) |
| Context tokens, tasks 1–6, median | 63.8k (+48%) | 43.2k | 77.5k (+79%) |
| Time to answer, tasks 1–6, median | 30 s | 20 s | 28 s |
| Agent cost, total (63 runs) | $3.64 (−24%) | $4.76 | $5.66 (+19%) |
| "Find everything about X" (task 2) | 3 of 3 partial: missed the Figma link, bug investigation and tickets | 3 of 3 correct | 3 of 3 correct |
| Task with little to read (tasks 4, 7) | cheapest (task 7: 647k vs. 1.12M) | middle | most expensive (task 7: 2.66M) |
| Accuracy at t0 / t1 scale (10 tasks) | not run | 100% / 100% | 100% / 100% |
| Context tokens at t0 / t1 scale, median | not run | 55.1k / 61.5k | 82.1k / 89.0k |
| Build and upkeep | none | hand-kept indexes | graph rebuild: 4.35M tokens at t0, 1.18M more at t1 |

Traditional could not be run at scale: its copy removes `signals/` and every hypothesis document, so it has nothing to answer the scale tasks from.

## What this shows

1. **The routers and indexes are what change outcomes.** Task 2 is the only task where the setups split on accuracy, and the split follows `feature-index.yaml` exactly: with it, 6 of 6 complete; without it, 0 of 3. Definition lookups were also cheaper with `reference/` (task 3: 29k tokens vs. 117k for traditional).
2. **Plain folders are not much worse when the question is narrow.** Traditional was within 2 points on accuracy and was the cheapest setup on tasks with little to read. It loses on "find everything" questions and on definitions that only exist in `reference/`.
3. **Graphify added cost and no accuracy.** About +79% tokens on the 2026-12-11 run, +45% to +49% at t0 and t1. At t0 and t1, every setup answered every task correctly, so accuracy could not separate them.
4. **Most of the Graphify cost is a fixed per-call tax** (about 6k tokens: nine tool schemas, a shell tool and always-on instructions), plus detours that came from the hooks. In the graph-tools-only arm the agent almost never used the graph (1 of 30 runs at each tier), so the tax is not only wiring.
5. **Scale did not change the order.** From ~480 files to ~860 documents, Product OS cost grew 12% and the Graphify gap stayed near +27k tokens. Graphify's break-even is "never" at both sizes.

## Limits

- t2 and t3 were not run (the 5-hour plan limit stopped the run), so nothing is known above ~860 documents.
- Three reps per task; differences of 2–3 accuracy points are within noise.
- The scale content is synthetic, and its Product OS indexes are complete by construction.
- Traditional has no scale data.

## If this needs a cheap re-check later

- To re-check the three-way gap on this repo: `evaluate.py build`, `run` and `judge` on `evaluation/tasks.yaml` (63 runs, about $14 of agent cost on 2026-12-11).
- To re-check at scale: only Product OS and Graphify can be compared; t0 plus t1 is about 180 runs plus about 5.5M graph-build tokens.
