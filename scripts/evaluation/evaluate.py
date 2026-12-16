"""Run evaluation/protocol.md end to end.

  python scripts/evaluation/evaluate.py build  --out DIR [--ref HEAD] [--tier t0|t1|t2|t3 [--seed 7]]
  python scripts/evaluation/evaluate.py graph  --out DIR [--cache-from PREV_DIR]       (tier builds only)
  python scripts/evaluation/evaluate.py run    --out DIR [--reps 3] [--model claude-sonnet-5-5]
                                               [--tasks-file F] [--conditions C ...]
  python scripts/evaluation/evaluate.py judge  --out DIR [--model claude-opus-5-5]
                                               [--tasks-file F] [--conditions C ...]
  python scripts/evaluation/evaluate.py report --out DIR --dest evaluation/results/YYYY-MM-DD-run
                                               [--conditions C ...]

DIR is a working folder outside the repo (it holds full repo copies and raw
transcripts). `run` and `judge` skip work already done, so both can be resumed.

`build --tier` is the scale run (docs/superpowers/plans/2026-12-14-graphify-scale-eval.md):
it builds product-os, graphify and graphify-lean, writes the synthetic signals and
hypotheses into each, and writes DIR/tasks.yaml. The committed graph does not describe
that content, so `run` refuses until `graph` has rebuilt it and stamped the tier.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_conditions import SCALE_CONDITIONS, build  # noqa: E402
from eval_graph import GRAPH_TOOLS, leaked, node_sources, stale  # noqa: E402
from eval_scale import TIERS, generate, scale_tasks  # noqa: E402
from eval_transcript import cited_paths, missing_citations, parse_stream  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TASKS_FILE = REPO / "evaluation" / "tasks.yaml"
AGENT_TOOLS = "Read,Glob,Grep,Write"
# The agent's eval-only MCP config (absolute paths). It is not part of the copy, so it is not a "written" file.
EVAL_MCP_CONFIG = ".mcp.eval.json"
# The judge grades these conditions against another condition's expected answer and sources.
EXPECTATIONS = {"graphify": "product-os", "graphify-lean": "product-os"}
# Every condition the harness knows, in report order, and the ones that carry a knowledge graph.
ALL_CONDITIONS = ("product-os", "graphify", "graphify-lean", "traditional")
GRAPH_CONDITIONS = ("graphify", "graphify-lean")
# docs/agents/graphify.md, "Rebuild": 15000 keeps the model from silently skipping files.
GRAPH_BUDGET = "15000"
GRAPH_MODEL = "claude-sonnet-5-5"
MAX_MISSING_NODE_SHARE = 0.02
ISOLATION = ["--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence"]
ACCURACY_SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "accuracy": {"type": "string", "enum": ["correct", "partial", "incorrect"]},
        "cites_expected_source": {"type": "boolean"},
        "wrong_source": {"type": "boolean"},
        "rationale": {"type": "string"},
    },
    "required": ["accuracy", "cites_expected_source", "wrong_source", "rationale"],
}


def find_claude() -> str:
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    pattern = str(Path.home() / ".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude*")
    bundled = sorted(glob.glob(pattern), key=lambda p: [int(x) if x.isdigit() else 0 for x in
                                                         Path(p).parts[-4].split("-")[-2].split(".")])
    if bundled:
        return bundled[-1]
    found = shutil.which("claude")
    if not found:
        sys.exit("claude CLI not found; pass --claude or set CLAUDE_BIN")
    return found


def expectation(task: dict, condition: str) -> dict:
    return task[EXPECTATIONS.get(condition, condition)]


def _absolute_graph_arg(arg: str, copy_dir: Path) -> str:
    if not arg.endswith(".json") or Path(arg).is_absolute():
        return arg
    graph = copy_dir / arg
    if not graph.exists():  # fail here, not as a silent fall-back to Grep in every run
        raise FileNotFoundError(f"graphify MCP config points at {arg}, which is not in {copy_dir}")
    return str(graph)


def agent_args(condition: str, copy_dir: Path) -> list[str]:
    """The `--tools` / `--allowedTools` (and `--mcp-config`) part of the agent command.

    The graphify arms get the graph's MCP tools. `graphify` also gets Bash, limited to
    `graphify ...` commands, because the project hook steers the agent to the CLI;
    any other Bash call is denied and counted in `denied_calls`. `graphify-lean` has
    no hooks, so it gets the graph tools and no Bash.
    """
    if condition not in GRAPH_CONDITIONS:
        return ["--tools", AGENT_TOOLS, "--allowedTools", AGENT_TOOLS]
    config = json.loads((copy_dir / ".mcp.json").read_text(encoding="utf-8"))
    for server in config["mcpServers"].values():
        # The server's working folder is not the copy, and `python` may not be the
        # interpreter that has graphify installed: pin both.
        if server.get("command") == "python":
            server["command"] = sys.executable
        server["args"] = [_absolute_graph_arg(a, copy_dir) for a in server.get("args", [])]
    eval_config = copy_dir / EVAL_MCP_CONFIG
    eval_config.write_text(json.dumps(config, indent=1), encoding="utf-8")
    graph = ",".join(GRAPH_TOOLS)
    bash, bash_allowed = (",Bash", ",Bash(graphify:*)") if condition == "graphify" else ("", "")
    return ["--tools", f"{AGENT_TOOLS}{bash},{graph}",
            "--allowedTools", f"{AGENT_TOOLS}{bash_allowed},{graph}",
            "--mcp-config", str(eval_config)]


def _script_dirs() -> list[Path]:
    """Where pip puts console scripts: the user scheme (`pip install --user`) and the default."""
    import sysconfig
    dirs = [sysconfig.get_path("scripts", scheme) for scheme in (
        "nt_user" if os.name == "nt" else "posix_user", sysconfig.get_default_scheme())]
    return [Path(d) for d in dirs if d]


def agent_env(condition: str) -> dict[str, str]:
    """The agent's environment. The graphify arm's hooks and `graphify ...` Bash calls need the
    `graphify` CLI, which `pip install --user` leaves off PATH; control arms never get it."""
    env = dict(os.environ)
    if condition == "graphify":
        for d in _script_dirs():
            if any((d / f"graphify{ext}").exists() for ext in ("", ".exe")):
                env["PATH"] = str(d) + os.pathsep + env.get("PATH", "")
                break
    return env


def load_tasks(path: Path = TASKS_FILE) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def resolve_tasks_file(out: Path, explicit: Path | None) -> Path:
    """--tasks-file, else the tier build's DIR/tasks.yaml, else evaluation/tasks.yaml."""
    if explicit:
        return explicit
    return out / "tasks.yaml" if (out / "tasks.yaml").exists() else TASKS_FILE


def present_conditions(out: Path, requested: list[str] | None) -> list[str]:
    """The conditions to run: those built under DIR/conditions/ (all of them by default), in report order."""
    built = [c for c in ALL_CONDITIONS if (out / "conditions" / c).is_dir()]
    unknown = [c for c in requested or [] if c not in built]
    if unknown:
        sys.exit(f"condition(s) not built in {out}: {', '.join(unknown)} (built: {', '.join(built) or 'none'})")
    return [c for c in built if requested is None or c in requested]


def load_manifests(out: Path) -> dict[str, set[str]]:
    data = json.loads((out / "manifests.json").read_text(encoding="utf-8"))
    return {k: set(v) for k, v in data.items()}


# ---------------------------------------------------------------- build

def cmd_build(args):
    conditions_dir, tier = args.out / "conditions", getattr(args, "tier", None)
    # A rebuild into an old work folder must not leave the other mode's files behind.
    leftovers = ["traditional"] if tier else ["graphify-lean"]
    for name in leftovers:
        shutil.rmtree(conditions_dir / name, ignore_errors=True)
    if not tier:
        for name in ("tasks.yaml", "scale-manifest.json", "graph-build.json"):
            (args.out / name).unlink(missing_ok=True)
        manifests = build(REPO, conditions_dir, args.ref)
    else:
        manifests = build(REPO, conditions_dir, args.ref, SCALE_CONDITIONS)
        generated = {c: generate(conditions_dir / c, tier, args.seed) for c in SCALE_CONDITIONS}
        scale = generated[SCALE_CONDITIONS[0]]
        different = [c for c, m in generated.items() if m != scale]
        if different:
            sys.exit(f"generator output differs between copies ({', '.join(different)} vs {SCALE_CONDITIONS[0]}); "
                     "the arms would be answering different questions")
        for condition in SCALE_CONDITIONS:
            manifests[condition] = sorted(set(manifests[condition]) | set(scale["files"]))
        (args.out / "tasks.yaml").write_text(
            yaml.safe_dump(scale_tasks(scale), allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")
        (args.out / "scale-manifest.json").write_text(json.dumps(scale, ensure_ascii=False), encoding="utf-8")
    (args.out / "manifests.json").write_text(json.dumps(manifests, indent=1), encoding="utf-8")
    for condition, files in manifests.items():
        print(f"{condition}: {len(files)} files -> {conditions_dir / condition}")
    if tier:
        print(f"tier {tier}: next, `evaluate.py graph --out {args.out}` (the graph arms refuse to run without it)")


# ---------------------------------------------------------------- graph

TOKENS_LINE = re.compile(r"tokens:\s*([\d,]+)\s+in\s*/\s*([\d,]+)\s+out")


def _graphify_run(cmd: list[str], cwd: Path, env: dict[str, str]):
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.stdout:
        print(proc.stdout.rstrip(), flush=True)
    if proc.returncode != 0:
        sys.exit(f"`graphify {cmd[1]}` exited {proc.returncode}:\n{(proc.stderr or '')[-2000:]}")
    return proc


def _walk(copy: Path) -> list[str]:
    """Every file in a copy except graphify-out/cache, which the agent never gets (see copy_for_run)."""
    return sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*")
                  if p.is_file() and not p.relative_to(copy).as_posix().startswith("graphify-out/cache/"))


def cmd_graph(args):
    """Rebuild the graph over the generated content, stamp the tier into it, and hand it to graphify-lean."""
    out = args.out
    scale_file = out / "scale-manifest.json"
    if not scale_file.exists():
        sys.exit(f"{out} was built without --tier; `graph` is only for scale builds "
                 "(a plain build keeps the committed graph)")
    scale = json.loads(scale_file.read_text(encoding="utf-8"))
    copy = out / "conditions" / "graphify"
    graph_out = copy / "graphify-out"
    graph_path = graph_out / "graph.json"

    cache_from = getattr(args, "cache_from", None)
    if cache_from:
        previous = cache_from / "conditions" / "graphify" / "graphify-out" / "cache"
        if not previous.is_dir():
            sys.exit(f"no graph cache at {previous}; build that tier's graph first")
        shutil.copytree(previous, graph_out / "cache", dirs_exist_ok=True)
    # The committed graph describes the repo without the generated content: build from the cache, not on top of it.
    graph_path.unlink(missing_ok=True)

    env = agent_env("graphify")
    env["GRAPHIFY_CLAUDE_CLI_MODEL"] = GRAPH_MODEL
    exe = shutil.which("graphify", path=env.get("PATH")) or "graphify"
    started = time.monotonic()
    runs = [_graphify_run([exe, "extract", ".", "--backend", "claude-cli", "--token-budget", GRAPH_BUDGET], copy, env),
            _graphify_run([exe, "cluster-only", ".", "--no-viz", "--backend=claude-cli"], copy, env)]
    wall_s = round(time.monotonic() - started, 1)
    if not graph_path.exists():
        sys.exit(f"graphify produced no {graph_path}")

    # Token totals come from graphify's own summary lines; with none, record null rather than estimate.
    found = [m for run in runs for m in TOKENS_LINE.findall(run.stdout or "")]
    tokens = (sum(int(i.replace(",", "")) for i, _ in found), sum(int(o.replace(",", "")) for _, o in found)) \
        if found else (None, None)

    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    graph["scale_tier"] = scale["tier"]
    graph_path.write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")

    sources = node_sources(graph_path, str(copy))
    hypothesis_files = [h["path"] for h in scale["hypotheses"].values()]
    missing = sorted(p for p in hypothesis_files if p not in sources)
    (out / "graph-build.json").write_text(json.dumps({
        "tier": scale["tier"], "wall_s": wall_s, "input_tokens": tokens[0], "output_tokens": tokens[1],
        "files_without_nodes": len(missing), "hypothesis_files": len(hypothesis_files)}, indent=1), encoding="utf-8")
    print(f"graph built in {wall_s:g}s; tokens in/out: {tokens[0]}/{tokens[1]}; "
          f"{len(missing)} of {len(hypothesis_files)} generated hypothesis files have no node", flush=True)
    if len(missing) > MAX_MISSING_NODE_SHARE * len(hypothesis_files):
        sys.exit(f"{len(missing)} of {len(hypothesis_files)} generated hypothesis files have no node in the graph "
                 f"(limit {MAX_MISSING_NODE_SHARE:.0%}); e.g. {', '.join(missing[:3])}. "
                 "The extraction was partial: lower --token-budget or re-run.")

    lean = out / "conditions" / "graphify-lean"
    shutil.rmtree(lean / "graphify-out", ignore_errors=True)
    shutil.copytree(graph_out, lean / "graphify-out", ignore=_ignore_graph_cache)
    manifests = json.loads((out / "manifests.json").read_text(encoding="utf-8"))
    for condition in GRAPH_CONDITIONS:       # the graph's files are now part of the copies, not "written" by an agent
        manifests[condition] = _walk(out / "conditions" / condition)
    (out / "manifests.json").write_text(json.dumps(manifests, indent=1), encoding="utf-8")


def check_graph_fresh(out: Path, conditions: list[str]) -> None:
    """Refuse to run a tier build whose graph was not rebuilt for that tier."""
    scale_file = out / "scale-manifest.json"
    if not scale_file.exists():
        return
    tier = json.loads(scale_file.read_text(encoding="utf-8"))["tier"]
    bad = []
    for condition in (c for c in conditions if c in GRAPH_CONDITIONS):
        graph = out / "conditions" / condition / "graphify-out" / "graph.json"
        stamp = json.loads(graph.read_text(encoding="utf-8")).get("scale_tier") if graph.exists() else None
        if stamp != tier:
            bad.append(f"{condition}: graph is stamped {stamp or 'with no tier'}, the build is {tier}")
    if bad:
        sys.exit("stale graph; it does not describe this build's generated content. Run "
                 f"`python scripts/evaluation/evaluate.py graph --out {out}` first:\n  " + "\n  ".join(bad))


# ---------------------------------------------------------------- run

def _ignore_graph_cache(directory, names):
    return ["cache"] if Path(directory).name == "graphify-out" else []


def copy_for_run(source: Path, work: Path) -> None:
    """The agent's working copy. graphify-out/cache is the build's, not the agent's: at t3 it is tens of thousands of files."""
    shutil.copytree(source, work, ignore=_ignore_graph_cache)


def _written_files(work: Path, source: Path, manifest: set[str]) -> list[str]:
    written = []
    for path in work.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(work).as_posix()
        if rel == EVAL_MCP_CONFIG:
            continue
        if rel not in manifest or path.read_bytes() != (source / rel).read_bytes():
            written.append(rel)
    return sorted(written)


def run_one(job, args, tasks, manifests, claude):
    condition, task, rep = job
    run_id = f"{condition}-t{task['id']}-r{rep}"
    run_dir = args.out / "runs" / run_id
    done = run_dir / "metrics.json"
    if done.exists() and not json.loads(done.read_text(encoding="utf-8")).get("error"):
        return run_id, "skipped"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)
    source = args.out / "conditions" / condition
    work = args.out / "work" / run_id
    if work.exists():
        shutil.rmtree(work)
    copy_for_run(source, work)

    prompt = f"{task['prompt'].strip()}\n\n{tasks['prompt_suffix'].strip()}"
    cmd = [claude, "-p", prompt, "--model", args.model, "--effort", args.effort,
           *agent_args(condition, work), "--permission-mode", "acceptEdits",
           "--output-format", "stream-json", "--verbose", *ISOLATION]
    stream_path = run_dir / "stream.jsonl"
    started = time.monotonic()
    timed_out = False
    with open(stream_path, "wb") as out, open(run_dir / "stderr.txt", "wb") as err:
        try:
            subprocess.run(cmd, cwd=work, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                           timeout=args.timeout, env=agent_env(condition))
        except subprocess.TimeoutExpired:
            timed_out = True
    wall_ms = int((time.monotonic() - started) * 1000)

    lines = stream_path.read_text(encoding="utf-8", errors="replace").splitlines()
    metrics = parse_stream(lines, str(work)).to_dict()
    if timed_out:
        metrics["error"] = "timeout"
    written = _written_files(work, source, manifests[condition])
    for rel in written:
        target = run_dir / "written" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / rel, target)
    cited = cited_paths(metrics["answer"])
    metrics.update(run_id=run_id, condition=condition, task=task["id"], rep=rep, model=args.model,
                   wall_ms=wall_ms, written=written, cited=cited,
                   missing_citations=missing_citations(cited, manifests[condition] | set(written)))
    done.write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return run_id, metrics["error"] or "ok"


def preflight(out: Path, manifests: dict[str, set[str]], conditions=GRAPH_CONDITIONS) -> None:
    """Refuse to run if a graph holds answer keys; warn if it points at files the copy lacks."""
    for condition in (c for c in conditions if c in GRAPH_CONDITIONS):
        graph = out / "conditions" / condition / "graphify-out" / "graph.json"
        if not graph.exists():
            continue
        label = "" if condition == "graphify" else f" ({condition})"
        sources = node_sources(graph)
        bad = leaked(sources)
        if bad:
            sys.exit(f"graph.json{label} has {len(bad)} node source(s) from answer-key folders; fix .graphifyignore "
                     f"and rebuild the graph:\n  " + "\n  ".join(bad[:20]))
        missing = stale(sources, manifests[condition])
        print(f"graph pre-flight{label}: 0 leaked sources; {len(missing)} of {len(sources)} sources missing from the copy"
              + (f" (e.g. {', '.join(missing[:3])})" if missing else ""), flush=True)


def cmd_run(args):
    conditions = present_conditions(args.out, args.conditions)
    check_graph_fresh(args.out, conditions)
    tasks = load_tasks(resolve_tasks_file(args.out, args.tasks_file))
    manifests, claude = load_manifests(args.out), args.claude or find_claude()
    preflight(args.out, manifests, conditions)
    selected = [t for t in tasks["tasks"] if not args.tasks or t["id"] in args.tasks]
    # Interleave conditions so drift over the session affects both equally.
    jobs = [(c, t, r) for r in range(1, args.reps + 1) for t in selected for c in conditions]
    print(f"{len(jobs)} runs with {claude}", flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        for run_id, status in pool.map(lambda j: run_one(j, args, tasks, manifests, claude), jobs):
            print(f"{run_id}: {status}", flush=True)


# ---------------------------------------------------------------- judge

def judge_prompt(task: dict, condition: str, metrics: dict, run_dir: Path) -> str:
    expect = expectation(task, condition)
    sources = "\n".join(f"- {s}" for s in expect["sources"]) or \
        "- none: this information is not documented in the repository copy the agent worked on"
    written = ""
    for rel in metrics["written"]:
        text = (run_dir / "written" / rel).read_text(encoding="utf-8", errors="replace")[:20000]
        written += f'\n<written_file path="{rel}">\n{text}\n</written_file>\n'

    def listing(items):
        return "\n".join(f"- {i}" for i in items) or "- (none)"

    return f"""You are grading one answer from an evaluation of how well an AI agent answers
questions about a product team's document repository. Grade only against the
expected answer and the grading rule below. Do not reward length or style.

## Task given to the agent
{task['prompt'].strip()}

## Expected answer
{expect['expected'].strip()}

## Expected sources
{sources}

## Grading rule
{task['grading'].strip()}

## What the agent did
Files it read:
{listing(metrics['files_read'])}

Paths it cited in its Sources section:
{listing(metrics['cited'])}

Cited paths that do not exist in the repository copy it worked on:
{listing(metrics['missing_citations'])}

Files it wrote:
{listing(metrics['written'])}

## Agent's final answer
<answer>
{metrics['answer'].strip()}
</answer>
{written}
## Fields to return
- accuracy: correct, partial or incorrect, per the grading rule.
- cites_expected_source: true if the Sources section includes at least one expected
  source (a file inside an expected folder counts). When no expected source is
  listed, true if the answer cites real files it relied on and does not present any
  of them as a canonical definition that does not exist.
- wrong_source: true if the answer relies on or cites a file that gives an outdated,
  conflicting or duplicate definition instead of the expected source, or cites a path
  that does not exist. Citing extra files that agree with the expected answer is not
  a wrong source.
- rationale: two or three sentences explaining the grade.
"""


def judge_one(run_dir: Path, args, tasks_by_id, claude):
    out_file = run_dir / "judgment.json"
    if out_file.exists():
        return run_dir.name, "skipped"
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    if metrics.get("error"):
        return run_dir.name, f"not judged ({metrics['error']})"
    prompt = judge_prompt(tasks_by_id[metrics["task"]], metrics["condition"], metrics, run_dir)
    cwd = args.out / "judge-cwd"
    cwd.mkdir(exist_ok=True)
    # The prompt goes on stdin: with a written file inlined it exceeds the Windows command-line limit.
    cmd = [claude, "-p", "--model", args.model, "--effort", args.effort, "--tools", "",
           "--output-format", "json", "--json-schema", json.dumps(JUDGE_SCHEMA), *ISOLATION]
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, input=prompt.encode("utf-8"),
                              timeout=args.timeout)
        result = json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return run_dir.name, f"judge error: {exc!r}"[:300]
    verdict = result.get("structured_output")
    if result.get("is_error") or not verdict:
        return run_dir.name, f"judge error: {result.get('result', '')[:200]}"
    verdict.update(judge_model=args.model, judge_cost_usd=result.get("total_cost_usd", 0.0))
    out_file.write_text(json.dumps(verdict, indent=1), encoding="utf-8")
    return run_dir.name, verdict["accuracy"]


def cmd_judge(args):
    tasks_by_id = {t["id"]: t for t in load_tasks(resolve_tasks_file(args.out, args.tasks_file))["tasks"]}
    claude = args.claude or find_claude()
    run_dirs = sorted(p for p in (args.out / "runs").iterdir() if (p / "metrics.json").exists())
    if args.conditions:
        run_dirs = [d for d in run_dirs
                    if json.loads((d / "metrics.json").read_text(encoding="utf-8")).get("condition") in args.conditions]
    with ThreadPoolExecutor(args.workers) as pool:
        for name, status in pool.map(lambda d: judge_one(d, args, tasks_by_id, claude), run_dirs):
            print(f"{name}: {status}", flush=True)


# ---------------------------------------------------------------- report

def collect(out: Path) -> list[dict]:
    rows = []
    for run_dir in sorted((out / "runs").iterdir()):
        m_file, j_file = run_dir / "metrics.json", run_dir / "judgment.json"
        if not m_file.exists():
            continue
        m = json.loads(m_file.read_text(encoding="utf-8"))
        j = json.loads(j_file.read_text(encoding="utf-8")) if j_file.exists() else {}
        # judgment.v1.json: the grade before a rubric correction, kept for disclosure.
        v1_file = run_dir / "judgment.v1.json"
        v1 = json.loads(v1_file.read_text(encoding="utf-8")) if v1_file.exists() else {}
        rows.append({**m, **{k: j.get(k) for k in JUDGE_SCHEMA["properties"]},
                     "judge_cost_usd": j.get("judge_cost_usd", 0.0), "accuracy_v1": v1.get("accuracy")})
    return rows


def _pct(values):
    values = [v for v in values if v is not None]
    return f"{100 * sum(values) / len(values):.0f}%" if values else "n/a"


def _searches(row) -> int:
    return sum(row["tool_calls"].get(name, 0) for name in ("Grep", "Glob"))


def _median(values):
    return statistics.median(values) if values else 0


DISPLAY = {"product-os": "Product OS", "graphify": "Graphify", "graphify-lean": "Graphify (graph tools only)",
           "traditional": "Traditional"}
SHORT = {"product-os": "PO", "graphify": "Graphify", "graphify-lean": "Lean", "traditional": "Trad."}


def summarize(rows: list[dict]) -> str:
    """One column per condition present in `rows`, in ALL_CONDITIONS order (old two-condition work dirs report two)."""
    judged = [r for r in rows if r["accuracy"]]
    present = [c for c in ALL_CONDITIONS if any(r["condition"] == c for r in judged)]
    by = {c: [r for r in judged if r["condition"] == c] for c in present}

    def agg(rs):
        return {
            "Runs judged": str(len(rs)),
            "Accuracy (correct = 1, partial = 0.5)": _pct([ACCURACY_SCORE[r["accuracy"]] for r in rs]),
            "Fully correct": _pct([r["accuracy"] == "correct" for r in rs]),
            "Wrong-source rate": _pct([r["wrong_source"] for r in rs]),
            "Citation accuracy": _pct([r["cites_expected_source"] for r in rs]),
            "Files opened (median)": f"{_median([len(r['files_read']) for r in rs]):g}",
            "Search calls, Grep + Glob (median)": f"{_median([_searches(r) for r in rs]):g}",
            "Graph calls (median)": f"{_median([r.get('graph_calls', 0) for r in rs]):g}",
            "Denied tool calls (total)": str(sum(r.get("denied_calls", 0) for r in rs)),
            "Context tokens (median)": f"{_median([r['context_tokens'] for r in rs]):,.0f}",
            "Time to answer, s (median)": f"{_median([r['wall_ms'] for r in rs]) / 1000:.0f}",
            "Agent cost, USD (total)": f"{sum(r['cost_usd'] for r in rs):.2f}",
        }

    def table_row(cells):
        return "| " + " | ".join(cells) + " |"

    def rule(n):
        return "|" + "---|" * n

    aggs = [agg(by[c]) for c in present]
    lines = [table_row(["Metric", *(DISPLAY[c] for c in present)]), rule(len(present) + 1)]
    lines += [table_row([k, *(a[k] for a in aggs)]) for k in aggs[0]] if aggs else []

    def acc(rs):
        return " ".join({"correct": "✓", "partial": "½", "incorrect": "✗"}[r["accuracy"]]
                        for r in sorted(rs, key=lambda r: r["rep"]))

    short = " / ".join(SHORT[c] for c in present)
    lines += ["", table_row(["Task", *(f"{DISPLAY[c]} accuracy" for c in present),
                             f"Files opened ({short}, median)", f"Context tokens ({short}, median)",
                             f"Time, s ({short}, median)"]),
              rule(len(present) + 4)]
    for task in sorted({r["task"] for r in judged}):
        per = [[r for r in by[c] if r["task"] == task] for c in present]
        lines.append(table_row([
            str(task), *(acc(rs) for rs in per),
            " / ".join(f"{_median([len(r['files_read']) for r in rs]):g}" for rs in per),
            " / ".join(f"{_median([r['context_tokens'] for r in rs]):,.0f}" for rs in per),
            " / ".join(f"{_median([r['wall_ms'] for r in rs]) / 1000:.0f}" for rs in per)]))
    regraded = [r for r in judged if r["accuracy_v1"]]
    if regraded:
        def change(rs):
            return " ".join(f"{r['accuracy_v1']}->{r['accuracy']}" for r in sorted(rs, key=lambda r: r["rep"]))

        lines += ["", "Re-graded after a rubric correction (original -> final):", "",
                  table_row(["Task", *(DISPLAY[c] for c in present)]), rule(len(present) + 1)]
        for task in sorted({r["task"] for r in regraded}):
            lines.append(table_row([str(task), *(change([r for r in regraded if r["task"] == task
                                                         and r["condition"] == c]) for c in present)]))
        lines.append("")
        for label, key in (("original", "accuracy_v1"), ("final", "accuracy")):
            def score(rs):
                return _pct([ACCURACY_SCORE[r[key] or r["accuracy"]] for r in rs])
            lines.append(f"- Accuracy with {label} grades: "
                         + ", ".join(f"{DISPLAY[c]} {score(by[c])}" for c in present))
    unjudged = [r["run_id"] for r in rows if not r["accuracy"]]
    if unjudged:
        lines += ["", f"Not judged ({len(unjudged)}): {', '.join(unjudged)}"]
    return "\n".join(lines) + "\n"


def cmd_report(args):
    wanted = getattr(args, "conditions", None)
    rows = [r for r in collect(args.out) if not wanted or r["condition"] in wanted]
    args.dest.mkdir(parents=True, exist_ok=True)
    fields = ["run_id", "condition", "task", "rep", "model", "accuracy", "cites_expected_source",
              "accuracy_v1", "wrong_source", "files_opened", "search_calls", "graph_calls", "denied_calls",
              "context_tokens", "output_tokens", "wall_s", "cost_usd",
              "judge_cost_usd", "error"]
    with open(args.dest / "runs.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({**r, "files_opened": len(r["files_read"]), "search_calls": _searches(r),
                             "graph_calls": r.get("graph_calls", 0), "denied_calls": r.get("denied_calls", 0),
                             "wall_s": round(r["wall_ms"] / 1000, 1)})
    with open(args.dest / "answers.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({k: r.get(k) for k in ("run_id", "accuracy", "accuracy_v1", "rationale", "answer", "cited",
                                                      "missing_citations", "files_read", "written")},
                               ensure_ascii=False) + "\n")
    summary = summarize(rows)
    (args.dest / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)


# ---------------------------------------------------------------- curve

MULTI_HOP_FAMILIES = (102, 103, 104, 110)


def _break_even(rows: list[dict], build: dict | None) -> tuple[str, str]:
    """(label, working) for how many queries repay one graph build: build tokens / (Product OS - lean) context tokens."""
    median = {c: _median([r["context_tokens"] for r in rows if r["condition"] == c])
              for c in ("product-os", "graphify-lean") if any(r["condition"] == c for r in rows)}
    if len(median) < 2:
        return "unknown (needs product-os and graphify-lean runs)", ""
    saving = median["product-os"] - median["graphify-lean"]
    if saving <= 0:
        return "never", f"graphify-lean uses {-saving:,.0f} more context tokens per query than Product OS"
    if not build or build.get("input_tokens") is None:
        return "unknown (build tokens not recorded)", f"saves {saving:,.0f} tokens per query"
    tokens = build["input_tokens"] + (build.get("output_tokens") or 0)
    return f"{math.ceil(tokens / saving):,} queries", f"{tokens:,} build tokens / {saving:,.0f} saved per query"


def curve_markdown(tiers: dict[str, dict]) -> str:
    """One table per metric (a row per condition, a column per tier), then the graph build and break-even per tier.

    `tiers` maps a tier name to {"rows": collect() rows, "build": graph-build.json contents or None}, in curve order.
    A condition with no runs at a tier shows n/a. Build tokens are what graph-build.json recorded, so a tier built
    with --cache-from reports only its increment over the previous one.
    """
    names = list(tiers)
    conditions = [c for c in ALL_CONDITIONS if any(r["condition"] == c for t in tiers.values() for r in t["rows"])]

    def table(title, cell):
        lines = [f"### {title}", "", "| Condition | " + " | ".join(names) + " |", rule(len(names) + 1)]
        for c in conditions:
            cells = []
            for n in names:
                rs = [r for r in tiers[n]["rows"] if r["condition"] == c]
                cells.append(cell(rs) if rs else "n/a")
            lines.append(f"| {DISPLAY[c]} | " + " | ".join(cells) + " |")
        return lines + [""]

    def rule(n):
        return "|" + "---|" * n

    def judged(rs):
        return [r for r in rs if r["accuracy"]]

    def accuracy(rs):
        return _pct([ACCURACY_SCORE[r["accuracy"]] for r in judged(rs)])

    lines = ["# Scale curve", ""]
    lines += table("Context tokens per query (median)", lambda rs: f"{_median([r['context_tokens'] for r in rs]):,.0f}")
    lines += table("Model calls per query (median)", lambda rs: f"{_median([r.get('turns', 0) for r in rs]):g}")
    lines += table("Accuracy (correct = 1, partial = 0.5)", accuracy)
    lines += table(f"Accuracy on multi-hop families {'/'.join(map(str, MULTI_HOP_FAMILIES))}",
                   lambda rs: accuracy([r for r in rs if r["task"] in MULTI_HOP_FAMILIES]))
    lines += table("Wrong-source rate", lambda rs: _pct([r["wrong_source"] for r in judged(rs)]))

    builds = {n: tiers[n].get("build") for n in names}

    def build_cell(n, key):
        b = builds[n]
        return "n/a" if not b or b.get(key) is None else f"{b[key]:,.0f}"

    def build_tokens(n):
        b = builds[n]
        return "n/a" if not b or b.get("input_tokens") is None else f"{b['input_tokens'] + (b.get('output_tokens') or 0):,}"

    lines += ["### Graph build", "", "| | " + " | ".join(names) + " |", rule(len(names) + 1),
              "| Tokens (input + output) | " + " | ".join(build_tokens(n) for n in names) + " |",
              "| Wall time, s | " + " | ".join(build_cell(n, "wall_s") for n in names) + " |", ""]
    lines += ["### Break-even", "",
              "Queries needed before one graph build is repaid by `graphify-lean`'s per-query saving over Product OS.", ""]
    for n in names:
        label, working = _break_even(tiers[n]["rows"], builds[n])
        lines.append(f"- {n} — break-even: {label}" + (f" ({working})" if working else ""))
    return "\n".join(lines) + "\n"


def cmd_curve(args):
    tiers = {}
    for out in args.runs:
        scale_file, build_file = out / "scale-manifest.json", out / "graph-build.json"
        name = json.loads(scale_file.read_text(encoding="utf-8"))["tier"] if scale_file.exists() else out.name
        if name in tiers:
            sys.exit(f"tier {name} appears twice in --runs ({out})")
        tiers[name] = {"rows": collect(out),
                       "build": json.loads(build_file.read_text(encoding="utf-8")) if build_file.exists() else None}
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    text = curve_markdown(tiers)
    args.dest.write_text(text, encoding="utf-8")
    print(text)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    curve = sub.add_parser("curve", help="cross-tier table of tokens, calls, accuracy and graph break-even")
    curve.add_argument("--runs", type=Path, nargs="+", required=True, metavar="DIR",
                       help="one work folder per tier, smallest first")
    curve.add_argument("--dest", type=Path, required=True, help="markdown file to write")
    for name in ("build", "graph", "run", "judge", "report"):
        p = sub.add_parser(name)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--claude")
        if name == "build":
            p.add_argument("--ref", default="HEAD")
            p.add_argument("--tier", choices=sorted(TIERS), help="scale build: add this tier's synthetic content")
            p.add_argument("--seed", type=int, default=7)
        if name == "graph":
            p.add_argument("--cache-from", type=Path, metavar="PREV_DIR",
                           help="a smaller tier's work folder; its extraction cache makes this build incremental")
        if name in ("run", "judge"):
            p.add_argument("--tasks-file", type=Path,
                           help="default: DIR/tasks.yaml for a tier build, else evaluation/tasks.yaml")
        if name in ("run", "judge", "report"):
            p.add_argument("--conditions", nargs="+", choices=ALL_CONDITIONS,
                           help="default: every condition built under DIR/conditions/")
        if name in ("run", "judge"):
            p.add_argument("--workers", type=int, default=3)
            p.add_argument("--effort", default="high")
            p.add_argument("--timeout", type=int, default=1200)
        if name == "run":
            p.add_argument("--model", default="claude-sonnet-5-5")
            p.add_argument("--reps", type=int, default=3)
            p.add_argument("--tasks", type=int, nargs="*")
        if name == "judge":
            p.add_argument("--model", default="claude-opus-5-5")
        if name == "report":
            p.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "curve":
        return cmd_curve(args)
    {"build": cmd_build, "graph": cmd_graph, "run": cmd_run, "judge": cmd_judge,
     "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    main()
