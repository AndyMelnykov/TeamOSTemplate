import json
import os
import sys

import pytest

from eval_graph import GRAPH_TOOLS
from evaluate import agent_args, agent_env, expectation, judge_prompt

MCP = {"mcpServers": {"graphify": {"command": "python",
                                   "args": ["-m", "graphify.serve", "graphify-out/graph.json"]}}}


def test_control_arms_get_no_graph_tools(tmp_path):
    for c in ("product-os", "traditional"):
        args = agent_args(c, tmp_path)
        assert "--mcp-config" not in args and not any("graphify" in a for a in args)
        assert args[args.index("--tools") + 1] == "Read,Glob,Grep,Write"


def _write_copy(tmp_path):
    (tmp_path / ".mcp.json").write_text(json.dumps(MCP), encoding="utf-8")
    (tmp_path / "graphify-out").mkdir()
    (tmp_path / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")


def test_graphify_arm_gets_mcp_config_and_tools(tmp_path):
    _write_copy(tmp_path)
    args = agent_args("graphify", tmp_path)
    assert args[args.index("--mcp-config") + 1] == str(tmp_path / ".mcp.eval.json")
    assert all(t in args[args.index("--tools") + 1] for t in GRAPH_TOOLS)
    assert all(t in args[args.index("--allowedTools") + 1] for t in GRAPH_TOOLS)


def test_graphify_arm_allows_only_graphify_bash(tmp_path):
    _write_copy(tmp_path)
    args = agent_args("graphify", tmp_path)
    assert "Bash" in args[args.index("--tools") + 1].split(",")
    allowed = args[args.index("--allowedTools") + 1]
    assert "Bash(graphify:*)" in allowed
    assert "Bash," not in allowed + "," and "Bash" not in allowed.replace("Bash(graphify:*)", "")


def test_graphify_arm_writes_absolute_paths_into_eval_config(tmp_path):
    _write_copy(tmp_path)
    agent_args("graphify", tmp_path)
    server = json.loads((tmp_path / ".mcp.eval.json").read_text(encoding="utf-8"))["mcpServers"]["graphify"]
    assert server["args"][:2] == ["-m", "graphify.serve"]
    assert server["args"][2] == str(tmp_path / "graphify-out" / "graph.json")
    assert server["command"] == sys.executable
    # the copy's own config is untouched
    assert json.loads((tmp_path / ".mcp.json").read_text(encoding="utf-8")) == MCP


def test_graphify_arm_fails_loudly_when_the_graph_is_missing(tmp_path):
    (tmp_path / ".mcp.json").write_text(json.dumps(MCP), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        agent_args("graphify", tmp_path)


def test_graphify_is_graded_against_product_os():
    task = {"product-os": {"expected": "x", "sources": []}, "traditional": {"expected": "y", "sources": []}}
    assert expectation(task, "graphify") is task["product-os"]
    assert expectation(task, "traditional") is task["traditional"]
    assert expectation(task, "product-os") is task["product-os"]


def test_judge_prompt_uses_product_os_expectation_for_graphify(tmp_path):
    task = {"prompt": "q", "grading": "g",
            "product-os": {"expected": "PO-ANSWER", "sources": ["reference/m.md"]},
            "traditional": {"expected": "TRAD-ANSWER", "sources": []}}
    metrics = {"files_read": [], "cited": [], "missing_citations": [], "written": [], "answer": "a"}
    prompt = judge_prompt(task, "graphify", metrics, tmp_path)
    assert "PO-ANSWER" in prompt and "TRAD-ANSWER" not in prompt


def _copy_with_graph(tmp_path, sources, manifest_files=()):
    graph_dir = tmp_path / "conditions" / "graphify" / "graphify-out"
    graph_dir.mkdir(parents=True)
    (graph_dir / "graph.json").write_text(
        json.dumps({"nodes": [{"source_file": s} for s in sources]}), encoding="utf-8")
    return {"graphify": set(manifest_files)}


def test_preflight_exits_when_graph_leaks_answer_keys(tmp_path):
    from evaluate import preflight
    manifests = _copy_with_graph(tmp_path, ["evaluation/tasks.yaml", "a.md"], ["a.md"])
    try:
        preflight(tmp_path, manifests)
    except SystemExit as exc:
        assert "evaluation/tasks.yaml" in str(exc.code)
    else:
        raise AssertionError("preflight should exit on a leak")


def test_preflight_warns_with_stale_count_but_passes(tmp_path, capsys):
    from evaluate import preflight
    manifests = _copy_with_graph(tmp_path, ["a.md", "gone.md"], ["a.md"])
    preflight(tmp_path, manifests)
    out = capsys.readouterr().out
    assert "0 leaked" in out and "1 of 2" in out and "gone.md" in out


def test_preflight_skips_when_there_is_no_graph(tmp_path):
    from evaluate import preflight
    preflight(tmp_path, {"graphify": set()})


def test_eval_mcp_config_is_not_reported_as_an_agent_written_file(tmp_path):
    from evaluate import _written_files
    work, source = tmp_path / "work", tmp_path / "src"
    for d in (work, source):
        d.mkdir()
        (d / "a.md").write_text("x", encoding="utf-8")
    (work / ".mcp.eval.json").write_text("{}", encoding="utf-8")
    (work / "new.md").write_text("y", encoding="utf-8")
    assert _written_files(work, source, {"a.md"}) == ["new.md"]


def test_graphify_arm_gets_graphify_cli_on_path(tmp_path, monkeypatch):
    # The hooks and `Bash(graphify:*)` need the CLI; a --user pip install leaves it off PATH.
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / "graphify.exe").write_bytes(b"")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setattr("evaluate._script_dirs", lambda: [scripts])
    env = agent_env("graphify")
    assert env["PATH"].split(os.pathsep)[0] == str(scripts)


def test_control_arms_do_not_get_graphify_on_path(tmp_path, monkeypatch):
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / "graphify.exe").write_bytes(b"")
    monkeypatch.setattr("evaluate._script_dirs", lambda: [scripts])
    for c in ("product-os", "traditional"):
        assert str(scripts) not in agent_env(c).get("PATH", "")


# ---------------------------------------------------------------- scale arms

import argparse  # noqa: E402
from pathlib import Path  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import yaml  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def test_lean_is_graded_against_product_os():
    task = {"product-os": {"expected": "x", "sources": []}}
    assert expectation(task, "graphify-lean") is task["product-os"]


def test_agent_args_lean_no_bash(tmp_path):
    _write_copy(tmp_path)
    args = agent_args("graphify-lean", tmp_path)
    tools, allowed = args[args.index("--tools") + 1], args[args.index("--allowedTools") + 1]
    for listing in (tools, allowed):
        assert "Bash" not in listing
        assert all(t in listing.split(",") for t in GRAPH_TOOLS)
    assert "Bash" not in args
    assert args[args.index("--mcp-config") + 1] == str(tmp_path / ".mcp.eval.json")


def test_lean_gets_no_graphify_cli_on_path(tmp_path, monkeypatch):
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / "graphify.exe").write_bytes(b"")
    monkeypatch.setattr("evaluate._script_dirs", lambda: [scripts])
    assert str(scripts) not in agent_env("graphify-lean").get("PATH", "")


def test_build_with_tier_writes_tasks_and_manifest(tmp_path):
    from evaluate import cmd_build
    cmd_build(argparse.Namespace(out=tmp_path, ref="HEAD", tier="t0", seed=7))
    tasks = yaml.safe_load((tmp_path / "tasks.yaml").read_text(encoding="utf-8"))
    assert [t["id"] for t in tasks["tasks"]] == list(range(101, 111))
    assert sorted(p.name for p in (tmp_path / "conditions").iterdir()) == [
        "graphify", "graphify-lean", "product-os"]
    scale = json.loads((tmp_path / "scale-manifest.json").read_text(encoding="utf-8"))
    assert scale["tier"] == "t0" and scale["seed"] == 7
    manifests = json.loads((tmp_path / "manifests.json").read_text(encoding="utf-8"))
    hyp = next(iter(scale["hypotheses"].values()))["path"]
    for condition in ("product-os", "graphify", "graphify-lean"):
        assert hyp in manifests[condition]                     # generated files count as part of the copy
        assert (tmp_path / "conditions" / condition / hyp).exists()
    # signals.csv and the hypotheses are identical in every copy
    sig = "product-development/signals/signals.csv"
    assert len({(tmp_path / "conditions" / c / sig).read_bytes()
                for c in ("product-os", "graphify", "graphify-lean")}) == 1


def test_build_without_tier_is_unchanged(tmp_path, monkeypatch):
    from evaluate import cmd_build
    monkeypatch.setattr("evaluate.build", lambda repo, out, ref, conditions=CONDITIONS_: {
        c: [] for c in conditions})
    cmd_build(argparse.Namespace(out=tmp_path, ref="HEAD", tier=None, seed=7))
    assert not (tmp_path / "tasks.yaml").exists() and not (tmp_path / "scale-manifest.json").exists()
    assert set(json.loads((tmp_path / "manifests.json").read_text(encoding="utf-8"))) == set(CONDITIONS_)


from eval_conditions import CONDITIONS as CONDITIONS_  # noqa: E402


def _fake_tier_out(tmp_path, *, tier="t1", stamp=None, hyp_count=100, lean=True):
    """A minimal tier build: copies hold the MCP config, a committed (stale) graph and the generated hypotheses."""
    out = tmp_path / "out"
    hyps = {f"HYP-X-{i:03d}": {"path": f"product-development/product/PRDs/hypotheses/x/HYP-X-{i:03d}-s-hypothesis.md"}
            for i in range(hyp_count)}
    out.mkdir(parents=True)
    (out / "scale-manifest.json").write_text(json.dumps({"tier": tier, "seed": 7, "hypotheses": hyps}),
                                             encoding="utf-8")
    manifests = {}
    for condition in ("product-os", "graphify") + (("graphify-lean",) if lean else ()):
        copy = out / "conditions" / condition
        for h in hyps.values():
            (copy / h["path"]).parent.mkdir(parents=True, exist_ok=True)
            (copy / h["path"]).write_text("x", encoding="utf-8")
        manifests[condition] = sorted(h["path"] for h in hyps.values())
        if condition != "product-os":
            graph = {"nodes": []}
            if stamp:
                graph["scale_tier"] = stamp
            (copy / "graphify-out").mkdir()
            (copy / "graphify-out" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
            (copy / ".mcp.json").write_text(json.dumps(MCP), encoding="utf-8")
    (out / "manifests.json").write_text(json.dumps(manifests), encoding="utf-8")
    return out, hyps


def _run_args(out, **kw):
    base = dict(out=out, claude="claude", reps=1, tasks=None, workers=1, effort="high", timeout=5,
                model="m", tasks_file=None, conditions=None)
    return argparse.Namespace(**{**base, **kw})


@pytest.mark.parametrize("stamp", [None, "t0"])
def test_run_refuses_stale_graph(tmp_path, stamp):
    from evaluate import cmd_run
    out, _ = _fake_tier_out(tmp_path, tier="t1", stamp=stamp)
    with pytest.raises(SystemExit) as exc:
        cmd_run(_run_args(out))
    assert "evaluate.py graph" in str(exc.value.code)


def test_run_refuses_when_only_lean_graph_is_stale(tmp_path):
    from evaluate import cmd_run
    out, _ = _fake_tier_out(tmp_path, tier="t1", stamp="t1")
    (out / "conditions" / "graphify-lean" / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        cmd_run(_run_args(out))
    assert "graphify-lean" in str(exc.value.code)


def test_stale_check_ignores_graphs_of_conditions_not_selected(tmp_path):
    from evaluate import check_graph_fresh
    out, _ = _fake_tier_out(tmp_path, tier="t1", stamp=None)
    check_graph_fresh(out, ["product-os"])             # no graph arm selected: nothing to be stale
    with pytest.raises(SystemExit):
        check_graph_fresh(out, ["product-os", "graphify"])


def test_stale_check_passes_for_matching_stamp_and_for_non_tier_builds(tmp_path):
    from evaluate import check_graph_fresh
    out, _ = _fake_tier_out(tmp_path, tier="t1", stamp="t1")
    check_graph_fresh(out, ["product-os", "graphify", "graphify-lean"])
    (out / "scale-manifest.json").unlink()             # a build without --tier has no stamp to match
    check_graph_fresh(out, ["graphify"])


def _fake_extract(hyps, *, drop=0, tokens="1,500 in / 250 out", seen=None):
    """subprocess.run stand-in: `extract` writes a graph with a node for every hypothesis file but `drop`."""
    paths = [h["path"] for h in hyps.values()]
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        cwd = Path(kw["cwd"])
        if "extract" in cmd:
            if seen is not None:
                seen["cache_present"] = (cwd / "graphify-out" / "cache" / "prev.json").exists()
            graph = cwd / "graphify-out" / "graph.json"
            graph.parent.mkdir(parents=True, exist_ok=True)
            graph.write_text(json.dumps({"nodes": [{"source_file": p} for p in paths[drop:]]}), encoding="utf-8")
            (cwd / "graphify-out" / "cache").mkdir(exist_ok=True)
            (cwd / "graphify-out" / "cache" / "new.json").write_text("{}", encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout=f"[graphify extract] tokens: {tokens}, est. cost: $1\n",
                                   stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    run.calls = calls
    return run


def test_graph_fails_on_missing_nodes(tmp_path, monkeypatch):
    from evaluate import cmd_graph
    out, hyps = _fake_tier_out(tmp_path, stamp=None, hyp_count=100)
    monkeypatch.setattr("evaluate.subprocess.run", _fake_extract(hyps, drop=3))   # 3% have no node
    with pytest.raises(SystemExit) as exc:
        cmd_graph(argparse.Namespace(out=out, cache_from=None))
    assert exc.value.code not in (0, None)
    assert "3 of 100" in str(exc.value.code)
    build = json.loads((out / "graph-build.json").read_text(encoding="utf-8"))
    assert build["files_without_nodes"] == 3                     # recorded even though the step failed


def test_graph_passes_at_exactly_two_percent_missing(tmp_path, monkeypatch):
    from evaluate import cmd_graph
    out, hyps = _fake_tier_out(tmp_path, stamp=None, hyp_count=100)
    monkeypatch.setattr("evaluate.subprocess.run", _fake_extract(hyps, drop=2))
    cmd_graph(argparse.Namespace(out=out, cache_from=None))
    assert json.loads((out / "graph-build.json").read_text(encoding="utf-8"))["files_without_nodes"] == 2


def test_graph_stamps_tier_copies_cache_and_feeds_lean(tmp_path, monkeypatch):
    from evaluate import cmd_graph, check_graph_fresh
    out, hyps = _fake_tier_out(tmp_path / "t1", tier="t1", stamp=None)
    prev, _ = _fake_tier_out(tmp_path / "t0", tier="t0", stamp="t0", hyp_count=1)
    cache = prev / "conditions" / "graphify" / "graphify-out" / "cache"
    cache.mkdir()
    (cache / "prev.json").write_text("{}", encoding="utf-8")
    seen = {}
    fake = _fake_extract(hyps, tokens="1,500 in / 250 out", seen=seen)
    monkeypatch.setattr("evaluate.subprocess.run", fake)
    cmd_graph(argparse.Namespace(out=out, cache_from=prev))

    assert seen["cache_present"]                                  # the previous tier's cache was in place before extract
    extract_cmd, kw = fake.calls[0]
    assert extract_cmd[1:] == ["extract", ".", "--backend", "claude-cli", "--token-budget", "15000"]
    assert Path(kw["cwd"]) == out / "conditions" / "graphify"
    assert kw["env"]["GRAPHIFY_CLAUDE_CLI_MODEL"] == "claude-sonnet-5-5"
    assert fake.calls[1][0][1:] == ["cluster-only", ".", "--no-viz", "--backend=claude-cli"]

    for condition in ("graphify", "graphify-lean"):
        graph = json.loads((out / "conditions" / condition / "graphify-out" / "graph.json").read_text(encoding="utf-8"))
        assert graph["scale_tier"] == "t1" and len(graph["nodes"]) == 100
    assert not (out / "conditions" / "graphify-lean" / "graphify-out" / "cache").exists()
    assert (out / "conditions" / "graphify" / "graphify-out" / "cache" / "new.json").exists()
    check_graph_fresh(out, ["graphify", "graphify-lean"])         # and cmd_run's gate now lets it through

    build = json.loads((out / "graph-build.json").read_text(encoding="utf-8"))
    assert build["input_tokens"] == 1500 and build["output_tokens"] == 250
    assert build["files_without_nodes"] == 0 and build["wall_s"] >= 0

    # the copies' manifests now list graphify-out (so the agent's reads of it are not "written" files), minus the cache
    manifests = json.loads((out / "manifests.json").read_text(encoding="utf-8"))
    for condition in ("graphify", "graphify-lean"):
        assert "graphify-out/graph.json" in manifests[condition]
        assert not any("/cache/" in f for f in manifests[condition])


def test_graph_records_null_tokens_when_graphify_prints_none(tmp_path, monkeypatch):
    from evaluate import cmd_graph
    out, hyps = _fake_tier_out(tmp_path, stamp=None)
    fake = _fake_extract(hyps)
    inner = fake

    def quiet(cmd, **kw):
        result = inner(cmd, **kw)
        result.stdout = ""
        return result

    monkeypatch.setattr("evaluate.subprocess.run", quiet)
    cmd_graph(argparse.Namespace(out=out, cache_from=None))
    build = json.loads((out / "graph-build.json").read_text(encoding="utf-8"))
    assert build["input_tokens"] is None and build["output_tokens"] is None


def test_graph_fails_when_graphify_exits_non_zero(tmp_path, monkeypatch):
    from evaluate import cmd_graph
    out, _ = _fake_tier_out(tmp_path, stamp=None)
    monkeypatch.setattr("evaluate.subprocess.run",
                        lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="", stderr="boom"))
    with pytest.raises(SystemExit) as exc:
        cmd_graph(argparse.Namespace(out=out, cache_from=None))
    assert "boom" in str(exc.value.code)


def test_graph_refuses_a_build_without_tier(tmp_path):
    from evaluate import cmd_graph
    out, _ = _fake_tier_out(tmp_path, stamp=None)
    (out / "scale-manifest.json").unlink()
    with pytest.raises(SystemExit) as exc:
        cmd_graph(argparse.Namespace(out=out, cache_from=None))
    assert "--tier" in str(exc.value.code)


def test_default_tasks_file_and_conditions(tmp_path):
    from evaluate import TASKS_FILE, present_conditions, resolve_tasks_file
    out, _ = _fake_tier_out(tmp_path, stamp="t1")
    assert resolve_tasks_file(out, None) == TASKS_FILE           # no tasks.yaml in the out dir
    (out / "tasks.yaml").write_text("tasks: []", encoding="utf-8")
    assert resolve_tasks_file(out, None) == out / "tasks.yaml"
    assert resolve_tasks_file(out, Path("elsewhere.yaml")) == Path("elsewhere.yaml")
    assert present_conditions(out, None) == ["product-os", "graphify", "graphify-lean"]
    assert present_conditions(out, ["graphify-lean", "product-os"]) == ["product-os", "graphify-lean"]
    with pytest.raises(SystemExit):
        present_conditions(out, ["traditional"])                  # not built in this out dir


def test_preflight_checks_the_lean_graph_too(tmp_path):
    from evaluate import preflight
    out, _ = _fake_tier_out(tmp_path, stamp="t1")
    leak = out / "conditions" / "graphify-lean" / "graphify-out" / "graph.json"
    leak.write_text(json.dumps({"nodes": [{"source_file": "evaluation/tasks.yaml"}]}), encoding="utf-8")
    manifests = {c: set(v) for c, v in json.loads((out / "manifests.json").read_text(encoding="utf-8")).items()}
    with pytest.raises(SystemExit) as exc:
        preflight(out, manifests)
    assert "evaluation/tasks.yaml" in str(exc.value.code)


def test_run_copy_leaves_out_the_graph_cache(tmp_path):
    from evaluate import copy_for_run
    src = tmp_path / "src"
    (src / "graphify-out" / "cache").mkdir(parents=True)
    (src / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
    (src / "graphify-out" / "cache" / "a.json").write_text("{}", encoding="utf-8")
    (src / "other" / "cache").mkdir(parents=True)
    (src / "other" / "cache" / "keep.md").write_text("k", encoding="utf-8")
    copy_for_run(src, tmp_path / "work")
    assert (tmp_path / "work" / "graphify-out" / "graph.json").exists()
    assert not (tmp_path / "work" / "graphify-out" / "cache").exists()
    assert (tmp_path / "work" / "other" / "cache" / "keep.md").exists()   # only graphify-out's cache is skipped
