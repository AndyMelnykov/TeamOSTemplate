import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

import eval_scale
from eval_conditions import build
from eval_scale import (
    AREAS,
    NEEDLE_HYPOTHESES,
    NEEDLE_KEYWORDS,
    NEEDLE_SIGNALS,
    TIERS,
    generate,
    scale_tasks,
)
from hypotheses import hypothesis_files, parse
from signals import load, unassigned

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


# ---------------------------------------------------------------- Task 2: scale_tasks

SCALE_IDS = list(range(101, 111))


def _tasks(pair):
    return {t["id"]: t for t in scale_tasks(pair[1])["tasks"]}


def _expected(pair, task_id):
    return _tasks(pair)[task_id]["product-os"]["expected"]


def test_scale_tasks_shape(t1):
    tasks = scale_tasks(t1[1])
    shared = yaml.safe_load((REPO / "evaluation" / "tasks.yaml").read_text(encoding="utf-8"))
    assert tasks["prompt_suffix"] == shared["prompt_suffix"]
    assert [t["id"] for t in tasks["tasks"]] == SCALE_IDS
    for t in tasks["tasks"]:
        assert {"id", "name", "prompt", "product-os", "grading"} <= set(t), t["id"]
        assert not {"graphify", "graphify-lean", "traditional"} & set(t), t["id"]
        assert t["product-os"]["expected"].strip(), t["id"]
        # task 107 has no source: the judge is told the information is not documented
        assert bool(t["product-os"]["sources"]) == (t["id"] != 107), t["id"]
        assert t["grading"].strip() and t["prompt"].strip() and t["name"].strip()
        for source in t["product-os"]["sources"]:
            assert (t1[0] / source).exists(), (t["id"], source)
    # JSON/YAML round trip: the harness writes this to <out>/tasks.yaml
    assert yaml.safe_load(yaml.safe_dump(tasks)) == tasks


def test_prompts_name_no_ids_the_agent_could_not_know(t1):
    # prompts are what an agent sees; they carry the question, not the answer
    needles = t1[1]["needles"]
    answers = {needles["101"]["signal"], needles["105"]["current"], needles["106"]["hypothesis"],
               needles["104"]["hypothesis"], *needles["110"]["orphans"]}
    for t in scale_tasks(t1[1])["tasks"]:
        assert not any(a in t["prompt"] for a in answers), t["id"]


def test_answers_match_corpus_for_hypotheses_and_signals(t1):
    copy, manifest = t1
    signals = {s.signal_id: s for s in load(copy)}
    hyps = {h.hyp_id: h for h in map(parse, hypothesis_files(copy))}
    ids = lambda text, pattern: set(re.findall(pattern, text))  # noqa: E731

    # 101: exactly one volta-energy approval-routing signal in March 2026
    found = [s.signal_id for s in signals.values() if s.account == "volta-energy"
             and "approval routing" in s.summary.lower() and s.date.startswith("2026-03")]
    assert found == [manifest["needles"]["101"]["signal"]] and found[0] in _expected(t1, 101)

    # 102: the hypothesis' cited signals and their accounts
    h102 = hyps[manifest["needles"]["102"]["hypothesis"]]
    expected = _expected(t1, 102)
    assert ids(expected, r"SIG-\d+") == set(h102.signal_ids)
    for account in {signals[i].account for i in h102.signal_ids}:
        assert account in expected
    assert h102.hyp_id in expected

    # 103: every hypothesis file citing the needle signal, and no others
    needle = manifest["needles"]["103"]["signal"]
    citing = {h.hyp_id for h in hyps.values() if needle in h.signal_ids}
    assert ids(_expected(t1, 103), r"HYP-[A-Z]+-\d+") == citing and len(citing) == 3

    # 104: the one validated, TTP-targeting hypothesis on bulk re-signing
    titles = {h.hyp_id: manifest["hypotheses"][h.hyp_id]["title"].lower() for h in hyps.values()
              if h.hyp_id in manifest["hypotheses"]}
    matches = [h for h in hyps.values() if "bulk re-signing" in titles.get(h.hyp_id, "")
               and h.status == "validated" and h.target_metric.startswith("Time-to-Publish")]
    assert len(matches) == 1
    accounts = {signals[i].account for i in matches[0].signal_ids}
    expected = _expected(t1, 104)
    assert all(a in expected for a in accounts) and matches[0].hyp_id in expected

    # 105: one non-invalidated hypothesis on clause-level redlining, and it replaces the other
    live = [h for h in hyps.values() if "clause-level redlining" in titles.get(h.hyp_id, "")
            and h.status != "invalidated"]
    assert len(live) == 1 and live[0].hyp_id in _expected(t1, 105) and live[0].status in _expected(t1, 105)
    assert manifest["needles"]["105"]["superseded"] in live[0].path.read_text(encoding="utf-8")

    # 106: exactly one BILLING hypothesis on invoice-line extraction; its criteria are in the answer
    billing = [h for h in hyps.values() if "invoice-line extraction" in titles.get(h.hyp_id, "")
               and h.hyp_id.startswith("HYP-BILLING-")]
    assert len(billing) == 1
    for criterion in manifest["hypotheses"][billing[0].hyp_id]["success_criteria"]:
        assert criterion in _expected(t1, 106)
    twin = manifest["needles"]["106"]["twin_success_criteria"]
    assert not any(c in _expected(t1, 106) for c in twin)

    # 109: the later of helix-robotics' SSO enforcement signals
    helix = [s for s in signals.values() if s.account == "helix-robotics" and "sso enforcement" in s.summary.lower()]
    assert len(helix) == 2
    assert max(helix, key=lambda s: s.date).signal_id == manifest["needles"]["109"]["current_signal"]
    assert manifest["needles"]["109"]["current_signal"] in _expected(t1, 109)

    # 110: signals tagged escrow-holds that no hypothesis cites
    orphans = {s.signal_id for s in unassigned(copy) if "escrow-holds" in s.tags.split(";")}
    assert orphans == ids(_expected(t1, 110), r"SIG-\d+") and len(orphans) == 3


def test_answer_for_aggregation_counts_parsed_hypotheses(t1):
    copy, _ = t1
    count = sum(1 for h in map(parse, hypothesis_files(copy))
                if h.status == "testing" and h.target_metric == "Workflow Completion Rate (WCR)")
    expected = _expected(t1, 108)
    assert re.findall(r"\d+", expected) == [str(count)] and count > 1


def test_answer_for_absent_topic_says_none(t1):
    copy, manifest = t1
    expected = _expected(t1, 107).lower()
    assert "no hypothesis" in expected
    topic = manifest["needles"]["107"]["absent_topic"]
    assert topic in _tasks(t1)[107]["prompt"].lower()
    for rel in hypothesis_files(copy):
        assert topic not in rel.read_text(encoding="utf-8").lower()


def test_needle_answers_stable_across_tiers(t0, t1):
    a, b = _tasks(t0), _tasks(t1)
    for task_id in SCALE_IDS:
        if task_id == 108:
            continue
        assert a[task_id]["prompt"] == b[task_id]["prompt"], task_id
        assert a[task_id]["product-os"]["expected"] == b[task_id]["product-os"]["expected"], task_id
    # the aggregation is the one answer that grows with the haystack
    assert a[108]["product-os"]["expected"] != b[108]["product-os"]["expected"]
