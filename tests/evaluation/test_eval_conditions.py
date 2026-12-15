import pytest

from eval_conditions import (
    CONDITIONS,
    GRAPHIFY_PATHS,
    REMOVERS,
    is_graphify_file,
    removed_from_both,
    removed_from_graphify,
    removed_from_product_os,
    removed_from_traditional,
)


@pytest.mark.parametrize("path", [
    "evaluation/task-set.md",
    "evaluation/results/2026-12-07-project-retro.md",
    "docs/superpowers/plans/2026-11-03-plan2-hypotheses.md",
    # the harness's own code names tasks and features; agents must not find it
    "scripts/evaluation/evaluate.py",
    "tests/evaluation/test_eval_conditions.py",
])
def test_answer_keys_and_local_plans_leave_both_conditions(path):
    assert removed_from_both(path)


@pytest.mark.parametrize("path", [
    "CLAUDE.md",
    "reference/metrics.md",
    "product-development/feature-index.yaml",
    "docs/adr/0001-structured-navigation-over-embeddings.md",
])
def test_product_os_keeps_its_structure(path):
    assert not removed_from_both(path)


@pytest.mark.parametrize("path", [
    # maps and indexes
    "CLAUDE.md",
    "README.md",
    "CONTEXT-MAP.md",
    "product-development/CLAUDE.md",
    "product-development/product/PRDs/billing/CONTEXT.md",
    "product-development/feature-index.yaml",
    "product-development/analytics/data-catalog.yaml",
    "product-development/analytics/dashboards.md",
    "product-development/product/PRDs/plans/.gitkeep",
    # agent-era artifacts
    "reference/metrics.md",
    "product-development/signals/signals.csv",
    "product-development/analytics/snapshots/2026-03.md",
    "product-development/analytics/metric-watch.yaml",
    "product-development/product/workflows/bi-weekly-update/workflow-spec.md",
    "product-development/product/meetings/team-bi-weekly/transcripts/bi-weekly-transcript.md",
    "product-development/product/meetings/standup/summaries/2026-03-21.md",
    "product-development/product/customers/accounts/acme-corp/calls/summaries/2026-03-10.md",
    "product-development/product/PRDs/extraction-quality/extraction-confidence-scoring-hypothesis.md",
    # repo tooling
    ".claude/commands/prd.md",
    ".github/workflows/integrity.yml",
    "scripts/signals/signals.py",
    "tests/signals/test_signals.py",
    "templates/hypothesis.md",
    "docs/adr/0001-structured-navigation-over-embeddings.md",
    "team/onboarding-guides/onboarding-general.md",
    "ROADMAP.md",
    "LICENSE",
])
def test_traditional_drops_agent_era_files(path):
    assert removed_from_traditional(path)


@pytest.mark.parametrize("path", [
    "product-development/product/PRDs/team-workspaces-prd.md",
    "product-development/product/PRDs/billing/credit-usage-dashboard-prd.md",
    "product-development/product/strategy/roadmaps/q2-2026-roadmap.md",
    "product-development/product/competitive-research/competitors/competitive-matrix.md",
    "product-development/product/customers/accounts/acme-corp/account-context.md",
    "product-development/product/meetings/team-bi-weekly/docs/2026-03-04-bi-weekly-review.md",
    "product-development/product/product-context/example_product-platform-overview.md",
    "product-development/engineering/rfcs/billing/credit-usage-dashboard-rfc.md",
    "product-development/data-engineering/plans/billing/credit-ledger-model.md",
    "product-development/analytics/experiments/billing/low-balance-warning-03-05-2026-experiment-results.md",
    "product-development/analytics/queries/billing/credit-burn-rate.sql",
    "product-development/analytics/playbooks/funnel-analysis.md",
])
def test_traditional_keeps_human_documents(path):
    assert not removed_from_traditional(path)


GRAPHIFY = [
    "graphify-out/graph.json",
    "graphify-out/GRAPH_REPORT.md",
    "graphify-out/.graphify_labels.json",
    ".graphifyignore",
    ".mcp.json",
    ".claude/settings.json",
    ".claude/CLAUDE.md",
    ".claude/skills/graphify/SKILL.md",
    ".claude/skills/graphify/references/query.md",
    "docs/agents/graphify.md",
]


@pytest.mark.parametrize("path", GRAPHIFY)
def test_graphify_files_leave_product_os_and_traditional(path):
    assert is_graphify_file(path)
    assert removed_from_product_os(path) and removed_from_traditional(path)


@pytest.mark.parametrize("path", GRAPHIFY + ["CLAUDE.md", "reference/metrics.md"])
def test_graphify_keeps_product_os_plus_graph(path):
    assert not removed_from_graphify(path)


@pytest.mark.parametrize("path", ["evaluation/tasks.yaml", "docs/superpowers/specs/x.md"])
def test_answer_keys_leave_graphify(path):
    assert removed_from_graphify(path)


def test_product_os_keeps_other_claude_config():
    assert not removed_from_product_os(".claude/commands/prd.md")
    assert not removed_from_product_os("docs/agents/capabilities.md")
    assert not removed_from_product_os("CLAUDE.md")


@pytest.mark.parametrize("path", [
    ".claude/commands/prd.md",
    ".claude/skills/graphifyish/SKILL.md",
    "docs/agents/graphify.md.bak",
    "graphify-outside/x.md",
])
def test_is_graphify_file_does_not_overmatch(path):
    assert not is_graphify_file(path)


def test_graphify_paths_folder_entries_end_in_slash():
    assert ".mcp.json" in GRAPHIFY_PATHS
    assert "graphify-out/" in GRAPHIFY_PATHS
    assert ".claude/skills/graphify/" in GRAPHIFY_PATHS


def test_conditions_order():
    assert CONDITIONS == ("product-os", "graphify", "traditional")
    assert set(REMOVERS) == set(CONDITIONS)


def test_build_copies_committed_bytes_regardless_of_autocrlf(tmp_path):
    """`git archive` applies the machine's core.autocrlf; a copy must hold the committed bytes."""
    import subprocess
    from pathlib import Path

    from eval_conditions import build

    repo = Path(__file__).resolve().parents[2]
    rel = "product-development/signals/signals.csv"
    build(repo, tmp_path, "HEAD")
    committed = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                               check=True, capture_output=True).stdout
    assert (tmp_path / "product-os" / rel).read_bytes() == committed


# ---------------------------------------------------------------- scale arms

def test_scale_conditions_are_three_and_original_conditions_unchanged():
    from eval_conditions import SCALE_CONDITIONS
    assert SCALE_CONDITIONS == ("product-os", "graphify", "graphify-lean")
    assert CONDITIONS == ("product-os", "graphify", "traditional")


@pytest.mark.parametrize("path", [
    ".claude/settings.json", ".claude/CLAUDE.md", "docs/agents/graphify.md",
])
def test_lean_drops_wiring(path):
    from eval_conditions import removed_from_graphify_lean
    assert removed_from_graphify_lean(path)
    assert not removed_from_graphify(path)


@pytest.mark.parametrize("path", [
    "graphify-out/graph.json", ".mcp.json", ".graphifyignore", "CLAUDE.md", "reference/metrics.md",
])
def test_lean_keeps_graph_and_product_os(path):
    from eval_conditions import removed_from_graphify_lean
    assert not removed_from_graphify_lean(path)


def test_lean_still_loses_answer_keys():
    from eval_conditions import removed_from_graphify_lean
    assert removed_from_graphify_lean("evaluation/tasks.yaml")


def test_lean_copy_has_no_hooks_or_rules(tmp_path):
    from pathlib import Path

    from eval_conditions import build
    repo = Path(__file__).resolve().parents[2]
    manifests = build(repo, tmp_path, "HEAD", conditions=("graphify", "graphify-lean"))
    lean = set(manifests["graphify-lean"])
    assert "graphify-out/graph.json" in lean
    assert ".claude/settings.json" not in lean and "docs/agents/graphify.md" not in lean
    claude_md = tmp_path / "graphify-lean" / ".claude" / "CLAUDE.md"
    assert not claude_md.exists() or "graphify" not in claude_md.read_text(encoding="utf-8").lower()
    # the graphify arm keeps its wiring
    assert ".claude/settings.json" in manifests["graphify"]
    # nothing but the wiring differs
    assert set(manifests["graphify"]) - lean == {
        ".claude/settings.json", ".claude/CLAUDE.md", "docs/agents/graphify.md"}
