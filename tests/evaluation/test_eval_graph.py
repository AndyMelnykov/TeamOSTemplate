import json

from eval_graph import GRAPH_TOOLS, is_graph_call, leaked, node_sources, stale


def _graph(tmp_path, **parts):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps({"nodes": [], "links": [], "hyperedges": [], **parts}), encoding="utf-8")
    return path


def test_node_sources_normalises_windows_and_absolute_paths(tmp_path):
    graph = _graph(tmp_path, nodes=[{"source_file": "product-development\\a.md"},
                                    {"source_file": "C:/build/repo/reference/m.md"},
                                    {"source_file": "C:\\build\\repo\\reference\\n.md"}])
    assert node_sources(graph, build_root="C:/build/repo") == {
        "product-development/a.md", "reference/m.md", "reference/n.md"}


def test_node_sources_reads_nodes_links_also_seen_and_hyperedges(tmp_path):
    graph = _graph(
        tmp_path,
        nodes=[{"source_file": "n.md"}, {"id": "no-source"}],
        links=[{"source_file": "l.md", "also_seen": [{"source_file": "seen.md"}, {"confidence": "x"}]}],
        hyperedges=[{"source_file": "h.md"}],
    )
    assert node_sources(graph) == {"n.md", "l.md", "seen.md", "h.md"}


def test_node_sources_strips_dot_slash(tmp_path):
    assert node_sources(_graph(tmp_path, nodes=[{"source_file": "./a.md"}])) == {"a.md"}


def test_leaked_flags_answer_keys():
    assert leaked({"evaluation/tasks.yaml", "reference/m.md"}) == ["evaluation/tasks.yaml"]


def test_leaked_covers_every_excluded_folder_and_both_separators():
    sources = {"docs/superpowers/plans/x.md", ".superpowers/sdd/p.md", "evaluation/results/r.md",
               "product-development/ok.md"}
    assert leaked(sources) == [".superpowers/sdd/p.md", "docs/superpowers/plans/x.md", "evaluation/results/r.md"]


def test_leaked_catches_absolute_build_machine_paths():
    assert leaked({"C:/build/repo/evaluation/tasks.yaml", "C:/build/repo/reference/m.md"}) == [
        "C:/build/repo/evaluation/tasks.yaml"]


def test_leaked_does_not_flag_similarly_named_nested_folders():
    assert leaked({"product-development/evaluation/notes.md"}) == []


def test_stale_flags_sources_missing_from_copy():
    assert stale({"a.md", "gone.md"}, {"a.md"}) == ["gone.md"]


def test_is_graph_call():
    assert is_graph_call("mcp__graphify__query_graph") and not is_graph_call("Grep")
    assert not is_graph_call("mcp__other__query_graph")


def test_graph_tools_are_the_nine_recorded_in_graphify_md():
    assert len(GRAPH_TOOLS) == 9
    assert all(t.startswith("mcp__graphify__") for t in GRAPH_TOOLS)
    assert "mcp__graphify__query_graph" in GRAPH_TOOLS
    for left_off in ("list_prs", "get_pr_impact", "triage_prs", "import_cycles"):
        assert f"mcp__graphify__{left_off}" not in GRAPH_TOOLS
