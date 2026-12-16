import csv
import json
from types import SimpleNamespace

from eval_conditions import CONDITIONS
from evaluate import cmd_report, summarize


def _row(condition, task, rep, accuracy, **kw):
    return {"run_id": f"{condition}-t{task}-r{rep}", "condition": condition, "task": task, "rep": rep,
            "accuracy": accuracy, "accuracy_v1": None, "wrong_source": False, "cites_expected_source": True,
            "files_read": ["a.md"], "tool_calls": {"Grep": 1}, "context_tokens": 1000, "wall_ms": 10_000,
            "cost_usd": 0.1, **kw}


def test_three_conditions_render_three_columns():
    out = summarize([_row(c, 1, 1, "correct") for c in CONDITIONS])
    assert out.splitlines()[0] == "| Metric | Product OS | Graphify | Traditional |"
    assert "| Task | Product OS accuracy | Graphify accuracy | Traditional accuracy " in out


def test_two_condition_workdir_still_reports():
    out = summarize([_row("product-os", 1, 1, "correct"), _row("traditional", 1, 1, "partial")])
    assert out.splitlines()[0] == "| Metric | Product OS | Traditional |"
    assert "| 1 | ✓ | ½ | 1 / 1 | 1,000 / 1,000 | 10 / 10 |" in out


def test_graph_calls_row_uses_median_and_tolerates_old_rows():
    rows = [_row("graphify", 1, r, "correct", graph_calls=n) for r, n in ((1, 2), (2, 4), (3, 9))]
    rows.append(_row("product-os", 1, 1, "correct"))  # no graph_calls key
    assert "| Graph calls (median) | 0 | 4 |" in summarize(rows)


def test_denied_calls_row_is_a_total():
    rows = [_row("graphify", 1, r, "correct", denied_calls=n) for r, n in ((1, 1), (2, 2))]
    rows.append(_row("traditional", 1, 1, "correct"))
    assert "| Denied tool calls (total) | 3 | 0 |" in summarize(rows)


def test_regrade_block_has_a_column_per_condition():
    rows = [_row(c, 2, 1, "correct", accuracy_v1="partial") for c in CONDITIONS]
    out = summarize(rows)
    assert "| Task | Product OS | Graphify | Traditional |" in out
    assert "| 2 | partial->correct | partial->correct | partial->correct |" in out
    assert "- Accuracy with original grades: Product OS 50%, Graphify 50%, Traditional 50%" in out


def test_runs_csv_has_graph_and_denied_calls(tmp_path):
    out = tmp_path / "work"
    for row in (_row("graphify", 1, 1, "correct", graph_calls=3, denied_calls=1),
                _row("product-os", 1, 1, "correct")):  # an old row with neither key
        run_dir = out / "runs" / row["run_id"]
        run_dir.mkdir(parents=True)
        metrics = {k: v for k, v in row.items() if k not in ("accuracy", "accuracy_v1", "wrong_source",
                                                             "cites_expected_source")}
        metrics.update(output_tokens=10, error=None, answer="", cited=[], missing_citations=[], written=[])
        (run_dir / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
        (run_dir / "judgment.json").write_text(json.dumps(
            {"accuracy": "correct", "wrong_source": False, "cites_expected_source": True, "rationale": "ok"}),
            encoding="utf-8")
    dest = tmp_path / "dest"
    cmd_report(SimpleNamespace(out=out, dest=dest))
    with open(dest / "runs.csv", encoding="utf-8") as f:
        by_id = {r["run_id"]: r for r in csv.DictReader(f)}
    assert (by_id["graphify-t1-r1"]["graph_calls"], by_id["graphify-t1-r1"]["denied_calls"]) == ("3", "1")
    assert (by_id["product-os-t1-r1"]["graph_calls"], by_id["product-os-t1-r1"]["denied_calls"]) == ("0", "0")


# ---------------------------------------------------------------- curve

def _tier(po_tokens, lean_tokens, build, wrong=False):
    rows = []
    for task in (101, 102, 103, 104, 110):
        for c, tokens in (("product-os", po_tokens), ("graphify", lean_tokens + 6000), ("graphify-lean", lean_tokens)):
            rows.append(_row(c, task, 1, "correct" if c != "graphify" or task == 101 else "incorrect",
                             context_tokens=tokens, turns=5, wrong_source=wrong and c == "graphify"))
    return {"rows": rows, "build": build}


def test_curve_table_and_break_even():
    from evaluate import curve_markdown
    tiers = {"t0": _tier(50_000, 55_000, {"input_tokens": 100_000, "output_tokens": 20_000, "wall_s": 60}),
             "t1": _tier(80_000, 70_000, {"input_tokens": 1_900_000, "output_tokens": 100_000, "wall_s": 3600})}
    out = curve_markdown(tiers)
    assert "| t0 | t1 |" in out
    assert "t1 — break-even: 200 queries" in out           # 2,000,000 / (80,000 - 70,000)
    assert "t0 — break-even: never" in out                  # lean costs more than Product OS: no saving
    assert "| Product OS | 50,000 | 80,000 |" in out        # median context tokens
    assert "| Graphify (graph tools only) | 55,000 | 70,000 |" in out
    assert "| Product OS | 5 | 5 |" in out                  # median model calls
    assert "3,600" in out and "120,000" in out              # build wall time and tokens


def test_curve_tolerates_unrecorded_build_tokens_and_missing_conditions():
    from evaluate import curve_markdown
    t = _tier(80_000, 70_000, {"input_tokens": None, "output_tokens": None, "wall_s": 12})
    t["rows"] = [r for r in t["rows"] if r["condition"] != "graphify"]
    out = curve_markdown({"t0": _tier(50_000, 55_000, None), "t1": t})
    assert "t1 — break-even: unknown (build tokens not recorded)" in out
    assert "| Graphify | 61,000 | n/a |" in out


def test_curve_cmd_reads_work_dirs(tmp_path):
    from evaluate import cmd_curve
    runs = []
    for tier in ("t0", "t1"):
        out = tmp_path / tier
        for row in _tier(80_000, 70_000, None)["rows"]:
            d = out / "runs" / row["run_id"]
            d.mkdir(parents=True, exist_ok=True)
            metrics = {k: v for k, v in row.items() if k not in ("accuracy", "accuracy_v1", "wrong_source",
                                                                 "cites_expected_source")}
            (d / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
            (d / "judgment.json").write_text(json.dumps(
                {"accuracy": row["accuracy"], "wrong_source": False, "cites_expected_source": True}), encoding="utf-8")
        (out / "scale-manifest.json").write_text(json.dumps({"tier": tier}), encoding="utf-8")
        (out / "graph-build.json").write_text(json.dumps(
            {"tier": tier, "input_tokens": 2_000_000, "output_tokens": 0, "wall_s": 1}), encoding="utf-8")
        runs.append(out)
    dest = tmp_path / "res" / "scale.md"
    cmd_curve(SimpleNamespace(runs=runs, dest=dest))
    assert "| t0 | t1 |" in dest.read_text(encoding="utf-8")
