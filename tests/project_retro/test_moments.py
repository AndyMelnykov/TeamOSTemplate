from datetime import datetime, timezone

import pytest

from builders import (assistant_tool_use, interrupt, tool_result, user_text, write_session,
                      write_subagent)
from moments import (Moment, REDACTED, detect_turn_moments, is_correction, make_excerpt,
                     mask_secrets)
from transcripts import SessionFile, load_session

UTC = timezone.utc
SINCE = datetime(2026, 12, 1, tzinfo=UTC)
UNTIL = datetime(2026, 12, 8, tzinfo=UTC)


def ts(n: int) -> str:
    return f"2026-12-02T10:{n:02d}:00Z"


def loaded_main(tmp_path, records, session="s1"):
    path = write_session(tmp_path, session, records)
    return load_session(SessionFile(session, path, False, None), SINCE, UNTIL, None)


def loaded_subagent(tmp_path, records, parent="s1", agent="x1"):
    path = write_subagent(tmp_path, parent, agent, records)
    sf = SessionFile(f"{parent}/agent-{agent}", path, True, parent)
    return load_session(sf, SINCE, UNTIL, None)


def test_mask_secrets_is_available_from_moments():
    out = mask_secrets("password=hunter2")
    assert "hunter2" not in out and REDACTED in out


def test_make_excerpt_masks_collapses_whitespace_and_truncates():
    assert make_excerpt("a\n\n  b\tc") == "a b c"
    out = make_excerpt("token=abc123 " + "x" * 600)
    assert "abc123" not in out and out.startswith("token=[REDACTED]")
    assert len(out) == 400 and out.endswith("…")
    assert make_excerpt("short", limit=50) == "short"


def test_secret_straddling_the_limit_is_masked_before_truncation():
    text = "x" * 390 + " password=hunter2"
    assert "hunter" not in make_excerpt(text)


def test_tool_error_with_retry(tmp_path):
    loaded = loaded_main(tmp_path, [
        user_text("run the check", ts=ts(0), session="s1"),
        assistant_tool_use("t1", "Bash", {"command": "pwsh x.ps1"}, ts=ts(1), session="s1"),
        tool_result("t1", "running scripts is disabled", ts=ts(2), session="s1", is_error=True),
        assistant_tool_use("t2", "Bash", {"command": "pwsh -ExecutionPolicy Bypass x.ps1"}, ts=ts(3), session="s1"),
    ])
    [m] = detect_turn_moments(loaded)
    assert (m.kind, m.detail["tool"], m.detail["retried"]) == ("tool_error", "Bash", True)
    assert m.line == 3  # line of the tool_result record
    assert (m.session_id, m.file, m.timestamp) == ("s1", "s1.jsonl", ts(2))
    assert m.excerpt == "running scripts is disabled"


def test_tool_error_not_retried_when_next_call_uses_another_tool(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Read", {"file_path": "c:/r/x.md"}, ts=ts(0), session="s1"),
        tool_result("t1", "File does not exist", ts=ts(1), session="s1", is_error=True),
        assistant_tool_use("t2", "Glob", {"pattern": "**/x.md"}, ts=ts(2), session="s1"),
    ])
    [m] = detect_turn_moments(loaded)
    assert m.detail == {"tool": "Read", "retried": False}


def test_tool_error_with_no_later_call_is_not_retried(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "false"}, ts=ts(0), session="s1"),
        tool_result("t1", "exit 1", ts=ts(1), session="s1", is_error=True),
    ])
    [m] = detect_turn_moments(loaded)
    assert m.detail["retried"] is False


def test_tool_error_excerpt_is_masked(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "env"}, ts=ts(0), session="s1"),
        tool_result("t1", "boom password=hunter2", ts=ts(1), session="s1", is_error=True),
    ])
    [m] = detect_turn_moments(loaded)
    assert "hunter2" not in m.excerpt and REDACTED in m.excerpt


def test_tool_result_text_blocks_are_read(tmp_path):
    record = tool_result("t1", "", ts=ts(1), session="s1", is_error=True)
    record["message"]["content"][0]["content"] = [{"type": "text", "text": "list shaped error"}]
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "x"}, ts=ts(0), session="s1"), record])
    [m] = detect_turn_moments(loaded)
    assert m.excerpt == "list shaped error"


def test_successful_tool_results_produce_no_moments(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "ls"}, ts=ts(0), session="s1"),
        tool_result("t1", "a b c", ts=ts(1), session="s1"),
    ])
    assert detect_turn_moments(loaded) == []


def test_rejection_vs_rule_denial(tmp_path):
    denial = {"decision": "reject", "source": "config", "reasonCode": "classifier:auto-mode",
              "classifierCategory": "destructive_or_unwanted_actions"}
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Edit", {"file_path": "c:/r/a.py"}, ts=ts(0), session="s1"),
        tool_result("t1", "The user doesn't want to proceed with this tool use. The tool use was rejected.",
                    ts=ts(1), session="s1", is_error=True),
        assistant_tool_use("t2", "Bash", {"command": "git push --force"}, ts=ts(2), session="s1"),
        tool_result("t2", "Permission denied by auto mode", ts=ts(3), session="s1", is_error=True,
                    permission=denial),
    ])
    moments = detect_turn_moments(loaded)
    assert [m.kind for m in moments] == ["rejection", "denied_by_rule"]  # neither also tool_error
    assert moments[0].detail == {"tool": "Edit"}
    assert moments[1].detail == {"tool": "Bash", "reason_code": "classifier:auto-mode",
                                 "category": "destructive_or_unwanted_actions"}
    assert [m.line for m in moments] == [2, 4]


def test_user_reject_decision_without_config_source_is_a_rejection(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "rm x"}, ts=ts(0), session="s1"),
        tool_result("t1", "denied", ts=ts(1), session="s1", is_error=True,
                    permission={"decision": "reject", "source": "user"}),
    ])
    assert [m.kind for m in detect_turn_moments(loaded)] == ["rejection"]


def test_interrupt(tmp_path):
    loaded = loaded_main(tmp_path, [
        user_text("start", ts=ts(0), session="s1"),
        interrupt(ts=ts(1), session="s1"),
    ])
    [m] = detect_turn_moments(loaded)
    assert (m.kind, m.line) == ("interrupt", 2)
    assert m.excerpt == "[Request interrupted by user for tool use]"


@pytest.mark.parametrize("text,expected", [
    ("no, use the signals script instead", True),
    ("don't edit signals.csv directly", True),
    ("that's wrong, the PRD is in PRDs/", True),
    ("I meant the analytics folder", True),
    ("no problem, carry on", False),
    ("no need", False),
    ("can you check the PRD?", False),
    ("ok, so now let's write the plan", False),
    ("no", False),
    ("/project-retro --days 7", False),
    ("don't " + "x" * 600, False),
])
def test_is_correction(text, expected):
    assert is_correction(text) is expected


def test_correction_moment_from_person_message(tmp_path):
    loaded = loaded_main(tmp_path, [
        user_text("Build the sweep", ts=ts(0), session="s1"),
        user_text("don't edit signals.csv directly, use the script", ts=ts(1), session="s1"),
        user_text("no problem, carry on", ts=ts(2), session="s1"),
        user_text("no, do it", ts=ts(3), session="s1", meta=True),
        user_text("<command-name>/no</command-name>", ts=ts(4), session="s1"),
    ])
    [m] = detect_turn_moments(loaded)
    assert (m.kind, m.line) == ("correction", 2)
    assert m.excerpt == "don't edit signals.csv directly, use the script"


def test_tool_results_are_not_corrections(tmp_path):
    loaded = loaded_main(tmp_path, [
        assistant_tool_use("t1", "Bash", {"command": "x"}, ts=ts(0), session="s1"),
        tool_result("t1", "no, that failed", ts=ts(1), session="s1"),
    ])
    assert detect_turn_moments(loaded) == []


def test_corrections_and_interrupts_only_from_main_sessions(tmp_path):
    records = [
        user_text("don't edit signals.csv directly", ts=ts(0), session="s1"),
        interrupt(ts=ts(1), session="s1"),
        assistant_tool_use("t1", "Bash", {"command": "x"}, ts=ts(2), session="s1"),
        tool_result("t1", "failed", ts=ts(3), session="s1", is_error=True),
    ]
    loaded = loaded_subagent(tmp_path, records)
    [m] = detect_turn_moments(loaded)
    assert m.kind == "tool_error"
    assert (m.session_id, m.file) == ("s1/agent-x1", "s1/subagents/agent-x1.jsonl")


def test_moment_is_a_plain_dataclass():
    m = Moment("tool_error", "s1", "s1.jsonl", 3, None, "x", {})
    assert m.detail == {} and m.timestamp is None
