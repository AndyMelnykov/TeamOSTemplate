"""Graphify support for the evaluation harness (docs/agents/graphify.md, "For the eval harness").

The graphify arm gets the graph's MCP tools; the control arms get none. Before a
run, the graph is checked for answer-key leaks and for nodes whose source file is
not in the repo copy.
"""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath

# The nine tools the agent may use. The server also exposes import_cycles (code only)
# and three PR tools, which are out of scope for this benchmark.
GRAPH_TOOLS = tuple(f"mcp__graphify__{name}" for name in (
    "query_graph", "affected", "get_node", "get_section", "get_neighbors",
    "get_community", "god_nodes", "graph_stats", "shortest_path"))

GRAPH_MCP_PREFIX = "mcp__graphify__"

# Folders that hold answer keys or the eval's own plans; nothing from them may be in the graph.
LEAK_PREFIXES = ("evaluation/", "docs/superpowers/", ".superpowers/")


def _posix(path: str) -> str:
    path = path.replace("\\", "/")
    return path[2:] if path.startswith("./") else path


def _is_absolute(path: str) -> bool:
    return path.startswith("/") or (len(path) > 1 and path[1] == ":")


def _relative(path: str, build_root: str | None) -> str:
    path = _posix(path)
    if build_root and _is_absolute(path):
        root = _posix(build_root).rstrip("/") + "/"
        if path.lower().startswith(root.lower()):
            return path[len(root):]
    return path


def _source_files(graph: dict):
    for node in graph.get("nodes", []):
        yield node.get("source_file")
    for link in graph.get("links", []):
        yield link.get("source_file")
        for seen in link.get("also_seen") or []:
            yield seen.get("source_file")
    for hyperedge in graph.get("hyperedges", []):
        yield hyperedge.get("source_file")


def node_sources(graph_json: Path, build_root: str | None = None) -> set[str]:
    """Every source file the graph points at: POSIX separators, repo-relative.

    Covers nodes, edges (including `also_seen`) and hyperedges. Absolute paths are made
    relative to `build_root` when it is given; otherwise they are left absolute.
    """
    graph = json.loads(Path(graph_json).read_text(encoding="utf-8"))
    return {_relative(s, build_root) for s in _source_files(graph) if s}


def leaked(sources: set[str]) -> list[str]:
    """Sources under evaluation/, docs/superpowers/ or .superpowers/, sorted.

    An absolute path (a build-machine path that was not made relative) is flagged when
    any of those folders appears in it. A relative path must start with one.
    """
    found = []
    for source in sources:
        s = _posix(source)
        if _is_absolute(s):
            hit = any(f"/{prefix}" in s for prefix in LEAK_PREFIXES)
        else:
            hit = s.startswith(LEAK_PREFIXES)
        if hit:
            found.append(source)
    return sorted(found)


def stale(sources: set[str], manifest: set[str]) -> list[str]:
    """Sources that are missing from the repo copy, sorted: graph nodes built from a file the copy lacks."""
    return sorted(s for s in sources if str(PurePosixPath(_posix(s))) not in manifest)


def is_graph_call(tool_name: str) -> bool:
    return tool_name.startswith(GRAPH_MCP_PREFIX)


def is_graph_bash(command: str) -> bool:
    """The project hook steers the agent to `graphify query|explain|path ...` through Bash."""
    return command.strip().startswith("graphify")
