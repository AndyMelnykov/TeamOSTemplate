# Knowledge graph: Graphify (on trial)

[Graphify](https://pypi.org/project/graphifyy/) turns this repo's docs into a knowledge graph: nodes for documents, features, metrics, tables and accounts, and edges for how they relate. Agents reach the graph through an MCP server and a Claude Code hook.

**Status: trial.** It lives on branch `eval/graphify` until the benchmark in [`evaluation/`](../../evaluation/CLAUDE.md) shows whether it helps. The run compares three repo copies: Product OS, Product OS plus Graphify, and plain folders. It also tests [ADR 0001](../adr/0001-structured-navigation-over-embeddings.md), which chose hand-built routers and indexes over retrieval, against a generated graph. If the result is "drop", these files come out of the repo.

## What's in the repo

| Path | What it is |
|---|---|
| `.graphifyignore` | What the graph leaves out: answer keys, agent tooling and Graphify's own files |
| `graphify-out/graph.json` | The graph: 848 nodes, 1006 edges and 76 communities, built from 291 files |
| `graphify-out/GRAPH_REPORT.md` | A readable summary: hubs, communities and the commit the graph was built from |
| `graphify-out/.graphify_labels.json` | Community names, used by the MCP `get_community` tool |
| `.mcp.json` | Registers the `graphify` MCP server |
| `.claude/settings.json` | Graphify's Claude Code hooks |
| `.claude/CLAUDE.md` | Graphify's always-on instructions and its skill registration |
| `.claude/skills/graphify/` | Graphify's `/graphify` skill |

Everything else in `graphify-out/` (the extraction cache, manifest, backups and `graph.html`) is gitignored.

## Set up

1. Install it: `python -m pip install --user "graphifyy[mcp]"`.
   - If pip fails with `InvalidChunkLength`, install `mcp` from its wheel URL first (see `PAPERCUTS.md`).
2. Put the user Scripts folder on PATH, for example `%APPDATA%\Python\Python313\Scripts`. That's where `graphify` and `graphify-mcp` live.
   - The hooks call bare `graphify`. Without it on PATH they fail on every Read, Grep, Glob and Bash call (exit 127). The call still runs; it just gets no hint.
   - The MCP server runs through `python -m graphify.serve`, so it doesn't need PATH.

## Rebuild

There is no automatic rebuild, because every rebuild calls an LLM. After changing docs, rebuild by hand, commit `graphify-out/`, and check that the leak check below still finds nothing.

```bash
# Use the Claude CLI on PATH, billed to the Claude plan rather than API credit
GRAPHIFY_CLAUDE_CLI_MODEL=claude-sonnet-5-5 graphify extract . --backend claude-cli --token-budget 15000
graphify cluster-only . --no-viz --backend=claude-cli   # regenerates GRAPH_REPORT.md and community names
```

- **Incremental rebuilds.** `extract` re-sends only changed files, using the local cache in `graphify-out/cache/`. On a fresh clone the first build is a full one.
- **Code-only changes.** `graphify update .` re-parses code without an LLM call. This repo is almost all markdown, so you usually need `extract`.
- **Keep `--token-budget 15000`.** The default of 60000 let the model skip 39 of 282 files and return no nodes for them, with no error. Graphify warns "N dispatched file(s) produced no nodes"; if you see it, re-run with a smaller budget.

## For the eval harness

Recorded during the 2026-12-09 spike. `scripts/evaluation/` relies on these facts.

- **`GRAPHIFY_FILES`**, the paths that only the `graphify` arm keeps (folders end in `/`):
  `.graphifyignore`, `.mcp.json`, `.claude/settings.json`, `.claude/CLAUDE.md`, `.claude/skills/graphify/`, `graphify-out/`, `docs/agents/graphify.md`.
  - The installer also added a `## graphify` section to the root `CLAUDE.md`. That was reverted, and the section moved word for word into `.claude/CLAUDE.md`, so the control arms drop it by deleting a file.
  - `.gitignore` also changed (ignore rules for `graphify-out/`). It has no effect on what an agent reads, so it isn't a Graphify file.
- **`GRAPH_TOOLS`**: allow these nine.
  - `mcp__graphify__query_graph`, `mcp__graphify__affected`, `mcp__graphify__get_node`, `mcp__graphify__get_section`, `mcp__graphify__get_neighbors`, `mcp__graphify__get_community`, `mcp__graphify__god_nodes`, `mcp__graphify__graph_stats`, `mcp__graphify__shortest_path`.
  - The server also exposes `import_cycles` (code only) and three PR tools: `list_prs`, `get_pr_impact` and `triage_prs`. PR tools are out of the spec's scope, so leave them off `--tools`.
- **MCP launch.** Command `python`, arguments `["-m", "graphify.serve", "graphify-out/graph.json"]`, on the stdio transport.
  - The graph path is relative to the process's working folder. Write an absolute path into the copy's eval config.
  - Tested with `claude -p … --mcp-config .mcp.json --strict-mcp-config --setting-sources project`: the server reports `connected`, and `query_graph` answers without error. On "what artifacts exist for credit-usage-dashboard?" the agent answered from one `query_graph` call in 2 turns.
- **The hooks steer to Bash, not MCP.**
  - Hooks: PreToolUse `Bash|Grep` → `graphify hook-guard search`, PreToolUse `Read|Glob` → `graphify hook-guard read`, and SessionStart `compact`.
  - Mode is non-strict. The hooks add a context hint (`additionalContext`) and never deny a call.
  - The hint names CLI commands (`graphify query "<question>"`, `graphify explain`, `graphify path`), and so do the always-on rules in `.claude/CLAUDE.md`. None of the hints mention the MCP tools.
  - With Bash disallowed, an agent can't follow the hint. Per the spec, allow `Bash(graphify:*)` in the graphify arm and count `graphify …` Bash calls as graph calls.
  - The hooks need `graphify` on the subprocess PATH. If it's missing, each hook exits 127, which Claude Code logs as a hook error, and the tool call still runs.
- **Node source paths.** Each node has `source_file`, repo-relative with forward slashes, for example `"source_file": "product-development/feature-index.yaml"`, plus `"source_location": "L128"`.
  - Edges (`links[]`) can carry `also_seen[].source_file`. Hyperedges sit under `graph.hyperedges[]`, each with its own `source_file`.
  - The top-level `built_at_commit` field records the commit the graph was built from (`1697333…`).
  - The build output has no backslashes and no absolute paths. Normalise anyway.
- **Leak check at build time.** No `source_file` is under `evaluation/`, `docs/superpowers/`, `.superpowers/`, `.claude/`, `scripts/` or `tests/`. Every in-scope tracked `.md` file has at least one node.
- **Build backend, model and cost.** Backend `claude-cli` (Claude Code 2.1.340, billed to the Claude plan, $0 in API credit), with `GRAPHIFY_CLAUDE_CLI_MODEL=claude-sonnet-5-5`. Three passes:

  | Pass | Wall time | Input tokens | Output tokens |
  |---|---|---|---|
  | Full extract | 1,119 s | 1,538,893 | 229,945 |
  | Re-extract of the 39 skipped files, with `--token-budget 15000` | 543 s | 423,659 | 115,503 |
  | Community labels (`cluster-only`) | 12 s | 49,971 | 1,192 |
  | **Total** | **about 28 min** | **2.01M** | **0.35M** |

  - The 8 `.sql` files under `product-development/analytics/queries/` yield no nodes even with `tree-sitter-sql` installed, so they aren't in the graph.
  - The 44 competitor pricing screenshots are included.
