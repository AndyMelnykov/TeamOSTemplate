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
