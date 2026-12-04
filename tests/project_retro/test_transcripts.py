from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from builders import (ai_title, assistant_tool_use, tool_result, user_text, write_session,
                      write_subagent)
from transcripts import (discover_sessions, is_retro_invocation, load_session, project_folder_name,
                         project_log_dir, read_records, session_context, Record)

UTC = timezone.utc
WIDE = dict(since=datetime(2026, 12, 1, tzinfo=UTC), until=datetime(2026, 12, 8, tzinfo=UTC))


def load(tmp_path, session_id, entrypoint=None, **window):
    [sf] = [s for s in discover_sessions(tmp_path, set()) if s.session_id == session_id]
    return load_session(sf, entrypoint=entrypoint, **(window or WIDE))


def test_folder_name_matches_claude_code():
    assert project_folder_name(r"c:\Projects\ProductTeamOS\TeamOSTemplate") == "c--Projects-ProductTeamOS-TeamOSTemplate"
    assert project_folder_name(r"C:\Projects\web form builder") == "C--Projects-web-form-builder"
    assert project_folder_name("/Users/bob/my_app") == "-Users-bob-my-app"


def test_folder_name_one_dash_per_utf16_unit():
    assert project_folder_name("/Users/zoë/app") == "-Users-zo--app"  # ë and the following / each become one dash
    assert project_folder_name("/p/😀") == "-p---"  # astral character is two UTF-16 code units


def test_project_log_dir(tmp_path):
    root = Path("/Users/bob/my_app")
    assert project_log_dir(root, tmp_path) == tmp_path / "projects" / project_folder_name(str(root))


def test_bad_lines_are_skipped_and_counted(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"type":"user"}\nnot json\n{"type":"assist', encoding="utf-8")  # last line half-written
    records, bad = read_records(p)
    assert [r.line for r in records] == [1] and bad == 2


def test_non_object_json_line_counts_as_bad(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"type":"user"}\n[1,2]\n\n', encoding="utf-8")
    records, bad = read_records(p)
    assert [r.line for r in records] == [1] and bad == 1  # blank line is neither a record nor bad


def test_invalid_utf8_does_not_crash(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_bytes(b'{"type":"user","x":"\xff\xfe"}\n')
    records, bad = read_records(p)
    assert len(records) == 1 and bad == 0


def test_discover_includes_subagents_and_excludes_ids(tmp_path):
    ts = "2026-12-01T10:00:00Z"
    write_session(tmp_path, "a", [user_text("hi", ts=ts, session="a")])
    write_session(tmp_path, "b", [user_text("hi", ts=ts, session="b")])
    write_subagent(tmp_path, "a", "x1", [user_text("hi", ts=ts, session="a")])
    found = discover_sessions(tmp_path, exclude_session_ids={"b"})
    assert {sf.session_id for sf in found} == {"a", "a/agent-x1"}
    sub = next(sf for sf in found if sf.is_subagent)
    assert sub.parent_session_id == "a" and not next(sf for sf in found if not sf.is_subagent).is_subagent


def test_excluding_a_session_excludes_its_subagents(tmp_path):
    ts = "2026-12-01T10:00:00Z"
    write_session(tmp_path, "a", [user_text("hi", ts=ts, session="a")])
    write_subagent(tmp_path, "a", "x1", [user_text("hi", ts=ts, session="a")])
    assert discover_sessions(tmp_path, exclude_session_ids={"a"}) == []


def test_window_is_utc_and_keeps_only_in_window_records(tmp_path):
    write_session(tmp_path, "s", [
        user_text("before", ts="2026-11-30T23:59:00Z", session="s"),
        user_text("after", ts="2026-12-01T00:00:00Z", session="s"),
    ])
    loaded = load(tmp_path, "s", since=datetime(2026, 12, 1, tzinfo=UTC), until=datetime(2026, 12, 8, tzinfo=UTC))
    assert [r.data["timestamp"] for r in loaded.records] == ["2026-12-01T00:00:00Z"]


def test_window_handles_millisecond_timestamps_and_until_is_exclusive(tmp_path):
    write_session(tmp_path, "s", [
        user_text("in", ts="2026-12-07T23:59:59.999Z", session="s"),
        user_text("out", ts="2026-12-08T00:00:00.000Z", session="s"),
    ])
    loaded = load(tmp_path, "s")
    assert [r.line for r in loaded.records] == [1]


def test_untimestamped_records_kept_only_when_session_has_in_window_records(tmp_path):
    write_session(tmp_path, "in", [ai_title("T", session="in"), user_text("x", ts="2026-12-02T00:00:00Z", session="in")])
    write_session(tmp_path, "out", [ai_title("T", session="out"), user_text("x", ts="2026-11-01T00:00:00Z", session="out")])
    assert [r.line for r in load(tmp_path, "in").records] == [1, 2]
    assert load(tmp_path, "out") is None


def test_session_outside_window_returns_none(tmp_path):
    write_session(tmp_path, "s", [user_text("old", ts="2026-10-01T00:00:00Z", session="s")])
    assert load(tmp_path, "s") is None


def test_entrypoint_filter(tmp_path):
    write_session(tmp_path, "s", [user_text("x", ts="2026-12-02T00:00:00Z", session="s", entrypoint="claude-desktop")])
    assert load(tmp_path, "s", entrypoint="claude-vscode") is None
    assert load(tmp_path, "s", entrypoint="claude-desktop") is not None


def test_bad_lines_reported_on_loaded_session(tmp_path):
    p = write_session(tmp_path, "s", [user_text("x", ts="2026-12-02T00:00:00Z", session="s")])
    with p.open("a", encoding="utf-8") as f:
        f.write('{"type":"assist')
    assert load(tmp_path, "s").bad_lines == 1


def test_cut_at_retro_invocation(tmp_path):
    write_session(tmp_path, "s", [
        user_text("Build the sweep", ts="2026-12-02T10:00:00Z", session="s"),
        assistant_tool_use("t1", "Read", {"file_path": "c:/r/a.py"}, ts="2026-12-02T10:01:00Z", session="s"),
        user_text("<command-name>/project-retro</command-name>", ts="2026-12-02T10:02:00Z", session="s"),
        assistant_tool_use("t2", "Read", {"file_path": "c:/r/b.py"}, ts="2026-12-02T10:03:00Z", session="s"),
    ])
    loaded = load(tmp_path, "s")
    assert loaded.truncated_at == 3 and max(r.line for r in loaded.records) == 2


def test_cut_at_skill_tool_use_invocation(tmp_path):
    write_session(tmp_path, "s", [
        user_text("go", ts="2026-12-02T10:00:00Z", session="s"),
        assistant_tool_use("t1", "Skill", {"skill": "project-retro"}, ts="2026-12-02T10:01:00Z", session="s"),
        assistant_tool_use("t2", "Read", {"file_path": "c:/r/b.py"}, ts="2026-12-02T10:02:00Z", session="s"),
    ])
    loaded = load(tmp_path, "s")
    assert loaded.truncated_at == 2 and [r.line for r in loaded.records] == [1]


def test_mentioning_the_command_in_a_tool_result_is_not_an_invocation():
    quoted = tool_result("t1", "docs say <command-name>/project-retro</command-name>", ts="2026-12-02T10:00:00Z", session="s")
    assert not is_retro_invocation(Record(1, quoted))
    assert not is_retro_invocation(Record(2, {"type": "api-request-shape", "shape": "<command-name>/project-retro</command-name>"}))
    typed = user_text("<command-name>/project-retro</command-name>", ts="2026-12-02T10:00:00Z", session="s")
    assert is_retro_invocation(Record(3, typed))


def test_session_context(tmp_path):
    s = "s1"
    write_session(tmp_path, s, [
        ai_title("Old title", session=s),
        user_text("<command-message>init</command-message>", ts="2026-12-02T09:00:00Z", session=s, branch="docs/x"),
        user_text("meta caveat text", ts="2026-12-02T09:00:01Z", session=s, branch="docs/x", meta=True),
        user_text("Build the sweep", ts="2026-12-02T09:01:00Z", session=s, branch="docs/x"),
        assistant_tool_use("t1", "Edit", {"file_path": "c:/r/a.py"}, ts="2026-12-02T09:02:00Z", session=s, branch="docs/x"),
        tool_result("t1", "ok", ts="2026-12-02T09:02:30Z", session=s, branch="docs/x"),
        assistant_tool_use("t2", "Write", {"file_path": "c:/r/b.md"}, ts="2026-12-02T09:03:00Z", session=s, branch="docs/x"),
        assistant_tool_use("t3", "Edit", {"file_path": "c:/r/a.py"}, ts="2026-12-02T09:04:00Z", session=s, branch="docs/y"),
        assistant_tool_use("t4", "Read", {"file_path": "c:/r/z.py"}, ts="2026-12-02T09:04:30Z", session=s, branch="docs/y"),
        user_text("continue", ts="2026-12-02T09:05:00Z", session=s, branch="docs/y"),
        ai_title("Plan4 analytics", session=s),
    ])
    ctx = session_context(load(tmp_path, s))
    assert ctx.title == "Plan4 analytics"            # last ai-title wins
    assert ctx.first_message == "Build the sweep"   # skips isMeta and "<command-..." records
    assert ctx.branches == ["docs/x", "docs/y"]
    assert ctx.files_edited == ["c:/r/a.py", "c:/r/b.md"]
    assert ctx.file == "s1.jsonl"
    assert (ctx.session_id, ctx.is_subagent, ctx.parent_session_id, ctx.entrypoint) == ("s1", False, None, "claude-vscode")
    assert (ctx.start, ctx.end) == ("2026-12-02T09:00:00Z", "2026-12-02T09:05:00Z")
    assert ctx.truncated_at is None


def test_session_context_first_message_is_masked_truncated_and_skips_ide_tags(tmp_path):
    s = "s"
    first = {**user_text("<ide_opened_file>x</ide_opened_file>", ts="2026-12-02T09:00:00Z", session=s)}
    first["message"]["content"].append({"type": "text", "text": "use token=abc123 " + "y" * 400})
    write_session(tmp_path, s, [first])
    msg = session_context(load(tmp_path, s)).first_message
    assert "abc123" not in msg and len(msg) <= 300 and msg.startswith("use token=")


def test_session_context_subagent_paths(tmp_path):
    write_subagent(tmp_path, "a", "x1", [user_text("hi", ts="2026-12-02T09:00:00Z", session="a")])
    loaded = load(tmp_path, "a/agent-x1")
    ctx = session_context(loaded)
    assert ctx.file == "a/subagents/agent-x1.jsonl" and ctx.is_subagent and ctx.parent_session_id == "a"
    assert ctx.first_message is None  # subagent prompts are not person messages
