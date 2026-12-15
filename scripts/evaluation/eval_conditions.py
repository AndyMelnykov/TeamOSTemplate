"""Build the three repo copies that evaluation/protocol.md compares.

product-os   - the repo at a git ref, minus the answer keys (evaluation/), the
               harness (scripts/evaluation/, tests/evaluation/),
               local-only plans and every Graphify file.
graphify     - product-os plus the Graphify files: the knowledge graph, its MCP
               config, project hook and how-to doc (GRAPHIFY_PATHS).
graphify-lean - the scale run's third arm: graphify minus the wiring (hooks, the always-on
               rules block, the how-to doc). It keeps the graph and its MCP config,
               so it separates the graph's cost from the cost of how Graphify is wired in.
traditional  - the same content as a team kept it before agents: requirements,
               designs, engineering and analytics docs, account notes and
               meeting docs. Routers, indexes, reference/, signals, workflow
               specs, transcripts, call summaries and repo tooling are removed.

Files are only deleted, never rewritten, so a kept document can still mention
a file the traditional copy no longer has.
"""
from __future__ import annotations

import fnmatch
import io
import shutil
import subprocess
import tarfile
from typing import Callable
from pathlib import Path, PurePosixPath

CONDITIONS = ("product-os", "graphify", "traditional")
# The scale run (docs/superpowers/plans/2026-12-14-graphify-scale-eval.md): no `traditional`, which has no signals or hypotheses.
SCALE_CONDITIONS = ("product-os", "graphify", "graphify-lean")

# Answer keys, local-only plans, and the harness's own code (which names tasks and features).
BOTH_REMOVED_PREFIXES = ("evaluation/", "docs/superpowers/", ".superpowers/",
                         "scripts/evaluation/", "tests/evaluation/")

# Files that exist only for the graphify arm (docs/agents/graphify.md, "For the
# eval harness"). Entries ending in "/" are folders.
GRAPHIFY_PATHS = (
    ".graphifyignore",
    ".mcp.json",
    ".claude/settings.json",
    ".claude/CLAUDE.md",
    ".claude/skills/graphify/",
    "graphify-out/",
    "docs/agents/graphify.md",
)

# What graphify-lean drops from graphify: the wiring. `.claude/CLAUDE.md` holds only Graphify's
# rules block and skill registration, so the whole file goes. The graph, `.mcp.json`,
# `.graphifyignore` and the `/graphify` skill stay.
LEAN_REMOVED = (
    ".claude/settings.json",
    ".claude/CLAUDE.md",
    "docs/agents/graphify.md",
)

ROUTER_NAMES = {"CLAUDE.md", "AGENTS.md", "README.md", "CONTEXT.md", "CONTEXT-MAP.md", ".gitkeep"}

# Relative to product-development/.
TRADITIONAL_REMOVED = (
    "feature-index.yaml",
    "signals/*",
    "analytics/snapshots/*",
    "analytics/data-catalog.yaml",
    "analytics/metric-watch.yaml",
    "analytics/dashboards.md",
    "product/workflows/*",
    "product/meetings/*/transcripts/*",
    "product/meetings/*/summaries/*",
    "product/customers/accounts/*/calls/*",
    "*-hypothesis.md",
)


def removed_from_both(path: str) -> bool:
    return path.startswith(BOTH_REMOVED_PREFIXES)


def is_graphify_file(path: str) -> bool:
    return any(path.startswith(g) if g.endswith("/") else path == g for g in GRAPHIFY_PATHS)


def removed_from_product_os(path: str) -> bool:
    return removed_from_both(path) or is_graphify_file(path)


def removed_from_graphify(path: str) -> bool:
    return removed_from_both(path)


def removed_from_graphify_lean(path: str) -> bool:
    return removed_from_graphify(path) or path in LEAN_REMOVED


def removed_from_traditional(path: str) -> bool:
    if removed_from_product_os(path):
        return True
    p = PurePosixPath(path)
    if p.name in ROUTER_NAMES:
        return True
    if p.parts[0] != "product-development":
        return True
    inner = PurePosixPath(*p.parts[1:]).as_posix()
    return any(fnmatch.fnmatch(inner, pattern) for pattern in TRADITIONAL_REMOVED)


REMOVERS: dict[str, Callable[[str], bool]] = {
    "product-os": removed_from_product_os,
    "graphify": removed_from_graphify,
    "traditional": removed_from_traditional,
}


# Every condition the harness can build. REMOVERS stays the original three.
ALL_REMOVERS: dict[str, Callable[[str], bool]] = {**REMOVERS, "graphify-lean": removed_from_graphify_lean}


def _extract(repo_root: Path, ref: str, dest: Path, keep) -> list[str]:
    # core.autocrlf=false: archive would otherwise convert to this machine's line endings,
    # so a Windows copy would differ byte for byte from a POSIX one (and from the commit).
    archive = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(repo_root), "archive", ref],
                             check=True, capture_output=True).stdout
    kept = []
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar.getmembers():
            if not member.isfile() or not keep(member.name):
                continue
            target = dest / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(member).read())
            kept.append(member.name)
    return sorted(kept)


def build(repo_root: Path, out_dir: Path, ref: str = "HEAD",
          conditions: tuple[str, ...] = CONDITIONS) -> dict[str, list[str]]:
    """Write out_dir/<condition>/ for each of `conditions`; return the files in each."""
    manifests = {}
    for condition in conditions:
        dest = out_dir / condition
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        remove = ALL_REMOVERS[condition]
        manifests[condition] = _extract(repo_root, ref, dest, lambda name: not remove(name))
    return manifests
