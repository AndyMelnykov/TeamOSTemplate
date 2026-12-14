import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import eval_scale
from eval_conditions import build
from eval_scale import (
    AREAS,
    NEEDLE_HYPOTHESES,
    NEEDLE_KEYWORDS,
    NEEDLE_SIGNALS,
    TIERS,
    generate,
)
from hypotheses import hypothesis_files, parse
from signals import load

REPO = Path(__file__).resolve().parents[2]
HYP_ROOT = "product-development/product/PRDs/hypotheses/"
SIGNALS_CSV = "product-development/signals/signals.csv"


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    out = tmp_path_factory.mktemp("scale-base")
    build(REPO, out, "HEAD")
    return out / "product-os"


def _fresh_copy(base, tmp_path_factory, name):
    dest = tmp_path_factory.mktemp(name) / "copy"
    shutil.copytree(base, dest)
    return dest


def _snapshot(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


@pytest.fixture(scope="module")
def t0(base, tmp_path_factory):
    copy = _fresh_copy(base, tmp_path_factory, "t0")
    return copy, generate(copy, "t0")


@pytest.fixture(scope="module")
def t1(base, tmp_path_factory):
    copy = _fresh_copy(base, tmp_path_factory, "t1")
    return copy, generate(copy, "t1")


def _run(script, copy):
    return subprocess.run([sys.executable, str(REPO / "scripts" / "signals" / script),
                           *(["list"] if script == "hypotheses.py" else ["check"]),
                           "--repo-root", str(copy)],
                          capture_output=True, text=True)


def _generated_text(copy, manifest):
    return {rel: (copy / rel).read_text(encoding="utf-8") for rel in manifest["files"]}


def test_tiers_and_areas_are_the_planned_ones():
    assert TIERS == {"t0": (0, 0), "t1": (300, 1500), "t2": (1200, 6000), "t3": (4000, 20000)}
    assert AREAS == ("EXTRACT", "BILLING", "DEPLOY", "HOME", "PROTO", "TEMPLATES", "SSO", "WORKSPACE")


def test_t0_passes_repo_validators(t0):
    copy, manifest = t0
    checked = _run("signals.py", copy)
    assert checked.returncode == 0, checked.stderr
    listed = _run("hypotheses.py", copy)
    assert listed.returncode == 0, listed.stderr
    generated = [parse(copy / rel) for rel in manifest["files"] if rel.endswith("-hypothesis.md")]
    assert len(generated) == len(NEEDLE_HYPOTHESES)
    assert all(h.missing == [] for h in generated), [(h.hyp_id, h.missing) for h in generated if h.missing]


def test_t1_passes_repo_validators(t1):
    copy, manifest = t1
    assert _run("signals.py", copy).returncode == 0
    assert _run("hypotheses.py", copy).returncode == 0
    bad = [(h.hyp_id, h.missing) for h in map(parse, hypothesis_files(copy)) if h.missing]
    assert bad == []


def test_deterministic(base, t1, tmp_path_factory):
    copy_a, manifest_a = t1
    copy_b = _fresh_copy(base, tmp_path_factory, "t1-again")
    manifest_b = generate(copy_b, "t1")
    assert manifest_a == manifest_b
    assert _snapshot(copy_a) == _snapshot(copy_b)
    # one byte layout everywhere: LF only, so Windows and POSIX agree
    for rel in manifest_a["files"]:
        if rel != SIGNALS_CSV:
            assert b"\r" not in (copy_a / rel).read_bytes(), rel
    appended = (copy_a / SIGNALS_CSV).read_bytes()[len((base / SIGNALS_CSV).read_bytes()):]
    assert appended and b"\r" not in appended


def test_different_seed_changes_filler(base, t1, tmp_path_factory):
    other = _fresh_copy(base, tmp_path_factory, "t1-seed8")
    manifest = generate(other, "t1", seed=8)
    assert manifest["seed"] == 8
    assert (other / SIGNALS_CSV).read_bytes() != (t1[0] / SIGNALS_CSV).read_bytes()


def test_tiers_nested(t0, t1):
    (c0, m0), (c1, m1) = t0, t1
    hyp_files = [f for f in m0["files"] if f.endswith("-hypothesis.md")]
    assert hyp_files
    for rel in hyp_files:
        assert (c1 / rel).read_bytes() == (c0 / rel).read_bytes(), rel
    # signals: t0's store is a byte prefix of t1's, so t1's first rows equal t0's rows
    assert (c1 / SIGNALS_CSV).read_bytes().startswith((c0 / SIGNALS_CSV).read_bytes())
    rows0, rows1 = load(c0), load(c1)
    assert rows1[:len(rows0)] == rows0
    # needles keep their ids and text in every tier
    assert m0["needles"] == m1["needles"]
    assert m0["needle_signal_ids"] == m1["needle_signal_ids"]


def test_t1_sizes(base, t0, t1):
    copy, manifest = t1
    hyps = [f for f in manifest["files"] if f.endswith("-hypothesis.md")]
    assert len(hyps) == TIERS["t1"][0] + len(NEEDLE_HYPOTHESES)
    assert len(load(copy)) - len(load(base)) == TIERS["t1"][1] + len(NEEDLE_SIGNALS)
    assert len(manifest["hypotheses"]) == len(hyps)
    assert len(load(t0[0])) - len(load(base)) == len(NEEDLE_SIGNALS)


def test_filler_isolation(t1):
    copy, manifest = t1
    needle_signals = set(manifest["needle_signal_ids"])
    needle_hyps = set(manifest["needle_hypothesis_ids"])
    filler_hyps = {i: h for i, h in manifest["hypotheses"].items() if i not in needle_hyps}
    assert len(filler_hyps) == TIERS["t1"][0]
    for hyp_id, h in filler_hyps.items():
        assert not needle_signals & set(h["signal_ids"]), hyp_id
        assert h["replaces"] is None
    orphans = set(manifest["needles"]["110"]["orphans"])
    absent = manifest["needles"]["107"]["absent_topic"]
    tag = manifest["needles"]["110"]["tag"]
    needle_paths = {manifest["hypotheses"][i]["path"] for i in needle_hyps}
    for rel, text in _generated_text(copy, manifest).items():
        lowered = text.lower()
        assert "offline" not in lowered or rel in needle_paths, rel
    # nothing in the whole copy, filler or base repo, contains the absent topic
    for path in copy.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".csv", ".yaml", ".yml", ".txt"}:
            assert absent not in path.read_text(encoding="utf-8", errors="ignore").lower(), path
    for sig in load(copy):
        tags = sig.tags.split(";")
        if sig.signal_id in orphans or sig.signal_id in manifest["needles"]["110"]["cited"]:
            continue
        assert tag not in tags, sig.signal_id
        assert absent not in (sig.summary + sig.detail).lower()
    # filler never uses a needle tag
    needle_tags = {t for s in NEEDLE_SIGNALS for t in s["tags"].split(";") if t}
    for sig in load(copy):
        if sig.signal_id not in needle_signals and sig.signal_id in manifest["signals"]:
            assert not needle_tags & set(sig.tags.split(";")), sig.signal_id
    # filler uses the needle vocabulary in bodies, never in a title, and never with an account
    mentions = 0
    for h in filler_hyps.values():
        assert not any(k in h["title"].lower() for k in NEEDLE_KEYWORDS), h["title"]
    for sig_id, row in manifest["signals"].items():
        if sig_id in needle_signals:
            continue
        if any(k in (row["summary"] + row["detail"]).lower() for k in NEEDLE_KEYWORDS):
            mentions += 1
            assert row["account"] == "", sig_id
    assert mentions > 0


def test_writes_only_allowed_paths(base, tmp_path_factory):
    copy = _fresh_copy(base, tmp_path_factory, "t1-paths")
    before = _snapshot(copy)
    manifest = generate(copy, "t1")
    after = _snapshot(copy)
    changed = {p for p in after if before.get(p) != after[p]}
    assert changed == set(manifest["files"])
    for rel in manifest["files"]:
        assert rel == SIGNALS_CSV or rel.startswith(HYP_ROOT), rel
    assert set(before) - set(after) == set()


def test_csv_hostile_detail_survives(t1):
    copy, manifest = t1
    needles = set(manifest["needle_signal_ids"])
    hostile = {sid: row for sid, row in manifest["signals"].items()
               if sid not in needles and "," in row["detail"] and '"' in row["detail"] and "\n" in row["detail"]}
    assert hostile, "no filler row exercises commas, quotes and newlines together"
    loaded = {s.signal_id: s for s in load(copy)}
    for sid, row in hostile.items():
        assert loaded[sid].detail == row["detail"]
        assert loaded[sid].summary == row["summary"]


def test_pools_match_repo_references():
    metrics = (REPO / "reference" / "metrics.md").read_text(encoding="utf-8")
    for name in eval_scale.METRICS:
        assert f"**{name}**" in metrics, name
    accounts = sorted(p.name for p in (REPO / "product-development/product/customers/accounts").iterdir() if p.is_dir())
    assert sorted(eval_scale.ACCOUNTS) == accounts
