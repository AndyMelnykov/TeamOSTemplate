import os
from datetime import date
from pathlib import Path

import pytest
import yaml

from builders import assistant_tool_use, tool_result, user_text, write_session, write_subagent
from cases import Case, Evidence, add_case, load_cases, main as cases_main, validate_cases
from score import Finding, Score, main as score_main, parse_findings, score
from transcripts import project_folder_name, project_log_dir

TODAY = date(2026, 12, 4)


def ts(n: int) -> str:
    return f"2026-12-02T10:{n:02d}:00Z"


def case(id, label, evidence=(), located=None, category="papercut"):
    evidence = list(evidence)
    return Case(id, label, category, "s", evidence, bool(evidence) if located is None else located,
                None, "2026-12-04", None)


def finding(id, *evidence):
    return Finding(id, "papercut", "major", "team", "s", "PAPERCUTS.md", list(evidence))


@pytest.fixture
def logs(tmp_path):
    log_dir = tmp_path / "logs"
    write_session(log_dir, "a", [
        user_text("Run the checks", ts=ts(0), session="a"),
        assistant_tool_use("t1", "Bash", {"command": "pytest"}, ts=ts(1), session="a"),
        tool_result("t1", "failed: token=abc123 rejected", ts=ts(2), session="a", is_error=True),
        user_text("no, use the script", ts=ts(3), session="a"),
        user_text("later", ts=ts(4), session="a"),
    ])
    write_subagent(log_dir, "a", "x1", [
        user_text("Find it", ts=ts(5), session="a"),
        assistant_tool_use("r1", "Read", {"file_path": "c:/r/x.md"}, ts=ts(6), session="a"),
    ])
    return log_dir


def test_add_case_saves_masked_excerpt_and_ids(tmp_path, logs):
    home = tmp_path / "home"
    c1 = add_case(home, logs, label="real", category="papercut", summary="x", evidence=[Evidence("a", 2, 4)],
                  source_report=None, today=TODAY)
    c2 = add_case(home, logs, label="noise", category="navigation", summary="y", evidence=[],
                  source_report="reports/2026-12-04.md", today=TODAY)
    assert (c1.id, c2.id, c1.located, c2.located) == ("C001", "C002", True, False)
    assert (c1.excerpt_file, c2.excerpt_file, c1.added) == ("excerpts/C001.txt", None, "2026-12-04")
    text = (home / "evals" / c1.excerpt_file).read_text(encoding="utf-8")
    assert "abc123" not in text and "[REDACTED]" in text
    assert "Bash" in text and "no, use the script" in text
    assert "Run the checks" not in text and "later" not in text  # only lines 2-4
    loaded = load_cases(home / "evals" / "cases.yaml")
    assert [c.id for c in loaded] == ["C001", "C002"]
    assert loaded[0].evidence == [Evidence("a", 2, 4)] and loaded[1].source_report == "reports/2026-12-04.md"


def test_add_case_reads_subagent_evidence(tmp_path, logs):
    c = add_case(tmp_path / "home", logs, label="real", category="navigation", summary="x",
                 evidence=[Evidence("a/agent-x1", 1, 2)], source_report=None, today=TODAY)
    assert "c:/r/x.md" in (tmp_path / "home" / "evals" / c.excerpt_file).read_text(encoding="utf-8")


def test_add_case_masks_secrets_in_tool_inputs(tmp_path):
    log_dir = tmp_path / "logs"
    write_session(log_dir, "s", [
        assistant_tool_use("t1", "Bash", {"command": "curl -H 'Authorization: Bearer zz.yy'", "api_key": "k9k9k9"},
                           ts=ts(0), session="s"),
    ])
    c = add_case(tmp_path / "home", log_dir, label="real", category="papercut", summary="x",
                 evidence=[Evidence("s", 1, 1)], source_report=None, today=TODAY)
    text = (tmp_path / "home" / "evals" / c.excerpt_file).read_text(encoding="utf-8")
    assert "zz.yy" not in text and "k9k9k9" not in text and "curl" in text


def test_add_case_with_missing_session_fails_and_saves_nothing(tmp_path, logs):
    with pytest.raises(FileNotFoundError):
        add_case(tmp_path / "home", logs, label="real", category="papercut", summary="x",
                 evidence=[Evidence("gone", 1, 2)], source_report=None, today=TODAY)
    assert not (tmp_path / "home" / "evals" / "cases.yaml").exists()


def test_load_cases_missing_file_is_empty(tmp_path):
    assert load_cases(tmp_path / "none.yaml") == []


def test_validate_flags_bad_label_and_located_without_evidence():
    assert validate_cases([case("C1", "maybe", [Evidence("a", 1, 1)]), case("C2", "real", located=True)]) == [
        "C1: label must be real or noise", "C2: located case has no evidence"]


def test_validate_flags_bad_ranges_and_duplicate_ids():
    assert validate_cases([case("C1", "real", [Evidence("a", 9, 3)]), case("C1", "noise", [Evidence("a", 1, 1)])]) == [
        "C1: evidence a:9-3 ends before it starts", "C1: duplicate id"]


def test_validate_clean_cases():
    assert validate_cases([case("C1", "real", [Evidence("a", 1, 2)]), case("C2", "real")]) == []


REPORT = """# Retro 2026-12-04

Some prose.

```yaml retro-findings
findings:
  - id: F1
    category: papercut
    severity: major
    scope: team
    summary: "Script policy blocks the reference check."
    lands_in: PAPERCUTS.md
    evidence:
      - {session_id: a, line_start: 412, line_end: 431}
      - {session_id: a/agent-x1, line_start: 7}
```
"""


def test_parse_findings_reads_fenced_block():
    [f] = parse_findings(REPORT)
    assert (f.id, f.category, f.severity, f.scope, f.lands_in) == ("F1", "papercut", "major", "team", "PAPERCUTS.md")
    assert f.evidence == [Evidence("a", 412, 431), Evidence("a/agent-x1", 7, 7)]


def test_parse_findings_without_block_returns_empty():
    assert parse_findings("# Retro\nno block") == []


def test_parse_findings_bad_yaml_raises():
    with pytest.raises(ValueError):
        parse_findings("```yaml retro-findings\nfindings: [\n```\n")


def test_score_counts():
    cases = [case("C1", "real", [Evidence("a", 100, 110)]), case("C2", "real", [Evidence("b", 50, 50)]),
             case("C3", "noise", [Evidence("a", 300, 305)]), case("C4", "real")]
    findings = [finding("F1", Evidence("a", 104, 108)), finding("F2", Evidence("a", 303, 303)),
                finding("F3", Evidence("c", 1, 2))]
    assert score(findings, cases) == Score(real_found=1, noise_reported=1, real_missed=1, unlabelled=1, unlocated=1)


def test_score_tolerance():
    cases = [case("C1", "real", [Evidence("a", 100, 110)])]
    assert score([finding("F1", Evidence("a", 116, 120))], cases).real_found == 0
    assert score([finding("F1", Evidence("a", 115, 120))], cases).real_found == 1
    assert score([finding("F1", Evidence("b", 100, 110))], cases).real_found == 0  # other session


def test_score_real_wins_over_noise_and_cases_count_once():
    cases = [case("C1", "real", [Evidence("a", 100, 110)]), case("C2", "noise", [Evidence("a", 108, 112)])]
    findings = [finding("F1", Evidence("a", 109, 109)), finding("F2", Evidence("a", 101, 101))]
    assert score(findings, cases) == Score(real_found=1, noise_reported=0, real_missed=0, unlabelled=0, unlocated=0)


# --- CLIs -------------------------------------------------------------------


@pytest.fixture
def project(tmp_path, logs):
    claude = tmp_path / "claude"
    root = tmp_path / "repo"
    log_dir = project_log_dir(root, claude)
    log_dir.parent.mkdir(parents=True)
    logs.rename(log_dir)
    home = claude / "project-retro" / project_folder_name(str(root))
    return ["--project-root", str(root), "--claude-dir", str(claude)], home


def test_cases_cli_add_and_validate(project, capsys):
    paths, home = project
    assert cases_main(["add", "--label", "real", "--category", "papercut", "--summary", "x",
                       "--evidence", "a:2-4", "--evidence", "a/agent-x1:2", *paths]) == 0
    assert cases_main(["add", "--label", "noise", "--category", "navigation", "--summary", "y", *paths]) == 0
    out = capsys.readouterr().out
    assert "added C001" in out and "added C002" in out
    [c1, c2] = load_cases(home / "evals" / "cases.yaml")
    assert c1.evidence == [Evidence("a", 2, 4), Evidence("a/agent-x1", 2, 2)] and not c2.located
    assert cases_main(["validate", *paths]) == 0
    assert capsys.readouterr().out == ""


def test_cases_cli_validate_reports_problems(project, capsys):
    paths, home = project
    (home / "evals").mkdir(parents=True)
    (home / "evals" / "cases.yaml").write_text(yaml.safe_dump({"cases": [
        {"id": "C1", "label": "maybe", "category": "papercut", "summary": "s", "evidence": [],
         "located": False, "excerpt_file": None, "added": "2026-12-04", "source_report": None}]}),
        encoding="utf-8")
    assert cases_main(["validate", *paths]) == 1
    assert "C1: label must be real or noise" in capsys.readouterr().out


def test_cases_cli_rejects_bad_evidence(project, capsys):
    paths, _ = project
    with pytest.raises(SystemExit):
        cases_main(["add", "--label", "real", "--category", "papercut", "--summary", "x", "--evidence", "a:x-y", *paths])


def test_score_cli_uses_newest_report(project, capsys):
    paths, home = project
    cases_main(["add", "--label", "real", "--category", "papercut", "--summary", "x", "--evidence", "a:2-4", *paths])
    reports = home / "reports"
    reports.mkdir()
    old, new = reports / "2026-12-04.md", reports / "2026-12-04-2.md"
    old.write_text("# no findings\n", encoding="utf-8")
    new.write_text("```yaml retro-findings\nfindings:\n  - id: F1\n    category: papercut\n    severity: minor\n"
                   "    scope: team\n    summary: s\n    lands_in: PAPERCUTS.md\n    evidence:\n"
                   "      - {session_id: a, line_start: 3, line_end: 3}\n```\n", encoding="utf-8")
    os.utime(old, (1_000_000, 1_000_000))
    capsys.readouterr()
    assert score_main(paths) == 0
    assert capsys.readouterr().out.strip() == (
        "real found: 1, noise reported: 0, real missed: 0, unlabelled findings: 0, unlocated misses: 0 (not scored)")
    assert score_main([str(old), *paths]) == 0
    assert "real found: 0" in capsys.readouterr().out


def test_score_cli_without_reports_exits_1(project, capsys):
    paths, _ = project
    assert score_main(paths) == 1
    assert "no report" in capsys.readouterr().err
