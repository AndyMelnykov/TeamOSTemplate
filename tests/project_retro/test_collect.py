import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from builders import (ai_title, assistant_tool_use, interrupt, tool_result, user_text, write_session,
                      write_subagent)
from collect import build_parser, main, prune, resolve_window, retention_days, retro_home
from transcripts import project_folder_name, project_log_dir

UTC = timezone.utc
DENIAL = {"decision": "reject", "source": "config", "reasonCode": "classifier:auto-mode",
          "classifierCategory": "destructive_or_unwanted_actions"}


def ts(day: int, minute: int) -> str:
    return f"2026-12-0{day}T10:{minute:02d}:00Z"


@pytest.fixture(autouse=True)
def no_current_session(monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)


def fake_claude_dir(tmp_path: Path) -> tuple[Path, Path]:
    """A project log dir with 2 main sessions and 1 subagent: one moment of four kinds."""
    claude = tmp_path / "claude"
    root = tmp_path / "my repo"
    log_dir = project_log_dir(root, claude)
    write_session(log_dir, "a", [
        user_text("Build the sweep", ts=ts(2, 0), session="a"),
        assistant_tool_use("t1", "Bash", {"command": "pytest"}, ts=ts(2, 1), session="a"),
        tool_result("t1", "exit 1", ts=ts(2, 2), session="a", is_error=True),
        assistant_tool_use("t2", "Bash", {"command": "git push --force"}, ts=ts(2, 3), session="a"),
        tool_result("t2", "Permission denied by auto mode", ts=ts(2, 4), session="a", is_error=True,
                    permission=DENIAL),
        ai_title("Signals sweep", session="a"),
    ])
    write_subagent(log_dir, "a", "x1", [
        user_text("Find the template", ts=ts(2, 5), session="a"),
        assistant_tool_use("r1", "Read", {"file_path": "c:/r/x.md"}, ts=ts(2, 6), session="a"),
        tool_result("r1", "ok", ts=ts(2, 7), session="a"),
    ])
    write_session(log_dir, "b", [
        user_text("Write the email", ts=ts(3, 0), session="b"),
        interrupt(ts=ts(3, 1), session="b"),
        user_text("no, use the signals script instead", ts=ts(3, 2), session="b"),
    ])
    return claude, root


def home_of(claude: Path, root: Path) -> Path:
    return claude / "project-retro" / project_folder_name(str(root))


def run(claude: Path, root: Path, *extra: str) -> int:
    return main(["--project-root", str(root), "--claude-dir", str(claude), *extra])


def test_digest_shape_and_count_line(tmp_path, capsys):
    claude, root = fake_claude_dir(tmp_path)
    assert run(claude, root, "--since", "2026-12-01") == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == ("3 sessions (1 subagent), 4 moments: tool_error=1 rejection=0 denied_by_rule=1 "
                      "interrupt=1 correction=1 long_search=0 repeated_recipe=0, 0 bad lines")
    digest_path = home_of(claude, root) / "digests" / f"{date.today()}.json"
    assert out[1] == f"digest: {digest_path}"
    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    assert digest["schema"] == 1
    assert digest["project_folder"] == project_folder_name(str(root))
    assert digest["project_root"] == str(root)
    assert digest["window"]["since"] == "2026-12-01T00:00:00Z"
    assert digest["window"]["until"].endswith("Z")
    assert [m["id"] for m in digest["moments"]] == ["M001", "M002", "M003", "M004"]
    assert [(m["session_id"], m["kind"]) for m in digest["moments"]] == [
        ("a", "tool_error"), ("a", "denied_by_rule"), ("b", "interrupt"), ("b", "correction")]
    assert [s["session_id"] for s in digest["sessions"]] == ["a", "a/agent-x1", "b"]
    assert digest["sessions"][0]["title"] == "Signals sweep"
    assert digest["counts"] == {"sessions": 3, "subagents": 1, "bad_lines": 0, "moments": {
        "tool_error": 1, "rejection": 0, "denied_by_rule": 1, "interrupt": 1, "correction": 1,
        "long_search": 0, "repeated_recipe": 0}}


def test_window_and_entrypoint_flags_reach_the_reader(tmp_path, capsys):
    claude, root = fake_claude_dir(tmp_path)
    assert run(claude, root, "--since", "2026-12-03") == 0
    assert capsys.readouterr().out.startswith("1 sessions (0 subagents), 2 moments")
    assert run(claude, root, "--since", "2026-12-01", "--entrypoint", "claude-desktop") == 0
    assert capsys.readouterr().out.startswith("0 sessions (0 subagents), 0 moments")


def test_bad_lines_are_counted(tmp_path, capsys):
    claude, root = fake_claude_dir(tmp_path)
    with (project_log_dir(root, claude) / "b.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"type":"assist')
    assert run(claude, root, "--since", "2026-12-01") == 0
    assert capsys.readouterr().out.splitlines()[0].endswith(", 1 bad lines")


def test_missing_project_log_dir_exits_2(tmp_path, capsys):
    assert main(["--project-root", str(tmp_path / "nowhere"), "--claude-dir", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "no Claude Code sessions found for" in err
    assert not (tmp_path / "project-retro").exists()


def test_since_last_run_uses_state_and_falls_back_to_7_days(tmp_path, capsys):
    home = tmp_path / "home"
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    args = build_parser().parse_args(["--since-last-run"])
    assert resolve_window(args, home, now) == (now - timedelta(days=7), now)
    assert "no previous run, using last 7 days" in capsys.readouterr().err
    home.mkdir()
    (home / "state.json").write_text('{"last_until": "2026-12-04T15:02:11Z"}', encoding="utf-8")
    assert resolve_window(args, home, now) == (datetime(2026, 12, 4, 15, 2, 11, tzinfo=UTC), now)


def test_window_defaults_days_and_since_are_utc(tmp_path):
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    parser = build_parser()
    assert resolve_window(parser.parse_args([]), tmp_path, now) == (now - timedelta(days=7), now)
    assert resolve_window(parser.parse_args(["--days", "2"]), tmp_path, now) == (now - timedelta(days=2), now)
    assert resolve_window(parser.parse_args(["--since", "2026-12-01"]), tmp_path, now) == (
        datetime(2026, 12, 1, tzinfo=UTC), now)
    with pytest.raises(SystemExit):
        parser.parse_args(["--days", "2", "--since", "2026-12-01"])


def test_run_writes_state_and_since_last_run_reads_it(tmp_path, capsys):
    claude, root = fake_claude_dir(tmp_path)
    assert run(claude, root, "--since", "2026-12-01") == 0
    home = home_of(claude, root)
    state = json.loads((home / "state.json").read_text(encoding="utf-8"))
    digest = json.loads(next((home / "digests").glob("*.json")).read_text(encoding="utf-8"))
    assert state == {"last_until": digest["window"]["until"]}
    capsys.readouterr()
    assert run(claude, root, "--since-last-run") == 0
    assert capsys.readouterr().out.startswith("0 sessions (0 subagents), 0 moments")


def test_same_day_rerun_overwrites_digest(tmp_path, capsys):
    claude, root = fake_claude_dir(tmp_path)
    assert run(claude, root, "--since", "2026-12-01") == 0
    assert run(claude, root, "--since", "2026-12-01") == 0
    assert len(list((home_of(claude, root) / "digests").glob("*.json"))) == 1


def test_prune_keeps_evals(tmp_path):
    home = tmp_path / "home"
    for rel in ["digests/2026-10-01.json", "reports/2026-10-01.md", "reports/2026-10-01-2.md",
                "digests/2026-11-20.json", "evals/cases.yaml", "evals/excerpts/2026-10-01.txt"]:
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text("x", encoding="utf-8")
    removed = prune(home, 30, date(2026, 12, 4))
    assert sorted(p.name for p in removed) == ["2026-10-01-2.md", "2026-10-01.json", "2026-10-01.md"]
    assert (home / "evals" / "cases.yaml").exists() and (home / "evals" / "excerpts" / "2026-10-01.txt").exists()
    assert (home / "digests" / "2026-11-20.json").exists()


def test_prune_without_home_is_a_no_op(tmp_path):
    assert prune(tmp_path / "missing", 30, date(2026, 12, 4)) == []


def test_retention_days_reads_settings(tmp_path):
    (tmp_path / "settings.json").write_text('{"cleanupPeriodDays": 14}', encoding="utf-8")
    assert retention_days(tmp_path) == 14 and retention_days(tmp_path / "none") == 30
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    assert retention_days(tmp_path) == 30


def test_retro_home(tmp_path):
    root = Path(r"C:\Projects\web form builder")
    assert retro_home(tmp_path, root) == tmp_path / "project-retro" / "C--Projects-web-form-builder"


def test_current_session_excluded_via_env(tmp_path, capsys, monkeypatch):
    claude, root = fake_claude_dir(tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "a")
    assert run(claude, root, "--since", "2026-12-01") == 0
    digest = json.loads(next((home_of(claude, root) / "digests").glob("*.json")).read_text(encoding="utf-8"))
    assert {s["session_id"] for s in digest["sessions"]} == {"b"}
    assert run(claude, root, "--since", "2026-12-01", "--exclude-session", "none") == 0
    digest = json.loads(next((home_of(claude, root) / "digests").glob("*.json")).read_text(encoding="utf-8"))
    assert {s["session_id"] for s in digest["sessions"]} == {"a", "a/agent-x1", "b"}
