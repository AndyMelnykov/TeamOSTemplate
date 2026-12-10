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
