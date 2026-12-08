"""Build the two repo copies that evaluation/protocol.md compares.

product-os   - the repo at a git ref, minus the answer keys (evaluation/) and
               local-only plans.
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
from pathlib import Path, PurePosixPath

CONDITIONS = ("product-os", "traditional")

BOTH_REMOVED_PREFIXES = ("evaluation/", "docs/superpowers/", ".superpowers/")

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


def removed_from_traditional(path: str) -> bool:
    if removed_from_both(path):
        return True
    p = PurePosixPath(path)
    if p.name in ROUTER_NAMES:
        return True
    if p.parts[0] != "product-development":
        return True
    inner = PurePosixPath(*p.parts[1:]).as_posix()
    return any(fnmatch.fnmatch(inner, pattern) for pattern in TRADITIONAL_REMOVED)


def _extract(repo_root: Path, ref: str, dest: Path, keep) -> list[str]:
    archive = subprocess.run(["git", "-C", str(repo_root), "archive", ref],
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


def build(repo_root: Path, out_dir: Path, ref: str = "HEAD") -> dict[str, list[str]]:
    """Write out_dir/<condition>/ for both conditions; return the files in each."""
    manifests = {}
    for condition in CONDITIONS:
        dest = out_dir / condition
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        remove = removed_from_both if condition == "product-os" else removed_from_traditional
        manifests[condition] = _extract(repo_root, ref, dest, lambda name: not remove(name))
    return manifests
