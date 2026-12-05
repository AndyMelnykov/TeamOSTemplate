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


# --- Task 3: long searches and repeated recipes ------------------------------

from moments import detect_long_searches, detect_repeated_recipes, step_signature  # noqa: E402


@pytest.mark.parametrize("name,inp,sig", [
    ("Bash", {"command": "python scripts/signals/signals.py check --strict"}, "Bash:python scripts/signals/signals.py check"),
    ("Bash", {"command": "python scripts/integrity-checks/run_checks.py"}, "Bash:python scripts/integrity-checks/run_checks.py"),
    ("Bash", {"command": "git status --short"}, "Bash:git status"),
    ("Skill", {"skill": "superpowers:writing-plans"}, "Skill:superpowers:writing-plans"),
    ("Read", {"file_path": "c:/r/x.md"}, "Read"),
    ("Bash", {"command": "python scripts/x.py --flag"}, "Bash:python scripts/x.py"),
    ("Bash", {"command": "python3 -m pytest tests"}, "Bash:python3 -m pytest"),
    ("Bash", {"command": "powershell -File scripts/check.ps1"}, "Bash:powershell -File scripts/check.ps1"),
    ("Bash", {"command": "git"}, "Bash:git"),
    ("Bash", {"command": ""}, "Bash"),
    ("Bash", {}, "Bash"),
    ("Skill", {}, "Skill"),
])
def test_step_signature(name, inp, sig):
    assert step_signature(name, inp) == sig


def steps(session, day, calls, start=0):
    """Assistant tool_use records, one per (name, input) call, a minute apart."""
    return [assistant_tool_use(f"{session}-{start + i}", name, inp,
                               ts=f"2026-12-0{day}T10:{start + i:02d}:00Z", session=session)
            for i, (name, inp) in enumerate(calls)]


SEARCHES = [("Grep", {"pattern": "hypothesis"}), ("Glob", {"pattern": "**/*.md"}),
            ("Read", {"file_path": "c:/r/a.md"}), ("Bash", {"command": "ls docs"})]
EDIT = ("Edit", {"file_path": "c:/r/a.md"})


def nine_searches():
    return [SEARCHES[i % 4] for i in range(9)]


def test_long_search_before_first_edit(tmp_path):
    calls = nine_searches()
    calls.insert(4, ("Bash", {"command": "git status"}))  # not a search: neither counted nor a reset
    loaded = loaded_main(tmp_path, [user_text("find the template", ts=ts(0), session="s1"),
                                    *steps("s1", 2, calls + [EDIT], start=1)])
    [m] = detect_long_searches(loaded)
    assert m.kind == "long_search" and m.detail["count"] == 9
    assert (m.session_id, m.file, m.line) == ("s1", "s1.jsonl", 2)  # first search
    assert m.detail["first_edit_line"] == 12
    assert m.excerpt.startswith("Grep hypothesis")


def test_long_search_threshold_is_inclusive_and_defaults_to_8(tmp_path):
    def run(count):
        return detect_long_searches(loaded_main(tmp_path, [
            user_text("go", ts=ts(0), session="s1"),
            *steps("s1", 2, [SEARCHES[i % 4] for i in range(count)] + [EDIT], start=1)]))
    assert run(7) == [] and len(run(8)) == 1


def test_long_search_not_reported_after_edit_or_without_one(tmp_path):
    after_edit = loaded_main(tmp_path, [user_text("go", ts=ts(0), session="s1"),
                                        *steps("s1", 2, [EDIT] + [("Read", {"file_path": "x"})] * 12, start=1)])
    no_edit = loaded_main(tmp_path, [user_text("go", ts=ts(0), session="s2"),
                                     *steps("s2", 2, nine_searches(), start=1)], session="s2")
    assert detect_long_searches(after_edit) == [] and detect_long_searches(no_edit) == []


def test_long_search_counts_each_turn_separately(tmp_path):
    loaded = loaded_main(tmp_path, [
        user_text("first", ts=ts(0), session="s1"),
        *steps("s1", 2, nine_searches() + [EDIT], start=1),
        user_text("second", ts=ts(20), session="s1"),
        *steps("s1", 2, nine_searches()[:5] + [EDIT], start=21),   # 5 here, not 14 across the boundary
        user_text("third", ts=ts(40), session="s1"),
        *steps("s1", 2, nine_searches() + [EDIT], start=41),
    ])
    assert [m.detail["count"] for m in detect_long_searches(loaded)] == [9, 9]


def test_long_search_ignores_subagents(tmp_path):
    loaded = loaded_subagent(tmp_path, steps("s1", 2, nine_searches() + [EDIT]))
    assert detect_long_searches(loaded) == []


def test_long_search_excerpt_is_masked(tmp_path):
    calls = [("Bash", {"command": "grep -r password=hunter2 ."})] + nine_searches()[1:]
    loaded = loaded_main(tmp_path, [user_text("go", ts=ts(0), session="s1"),
                                    *steps("s1", 2, calls + [EDIT], start=1)])
    [m] = detect_long_searches(loaded)
    assert "hunter2" not in m.excerpt


ADD = ("Bash", {"command": "python scripts/signals/signals.py add --kind x"})
CHECK = ("Bash", {"command": "python scripts/signals/signals.py check"})
GIT_ADD = ("Bash", {"command": "git add signals.csv"})
GIT_COMMIT = ("Bash", {"command": "git commit -m x"})
READ = ("Read", {"file_path": "c:/r/x.md"})
GREP = ("Grep", {"pattern": "x"})
EDIT_B = ("Edit", {"file_path": "c:/r/b.md"})

SIG_ADD = "Bash:python scripts/signals/signals.py add"
SIG_CHECK = "Bash:python scripts/signals/signals.py check"


def session_with(tmp_path, session, day, calls):
    return loaded_main(tmp_path, [user_text("go", ts=f"2026-12-0{day}T09:00:00Z", session=session),
                                  *steps(session, day, calls, start=1)], session=session)


def test_repeated_recipe_across_sessions(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, ADD, CHECK, GIT_ADD, GREP])
    b = session_with(tmp_path, "b", 2, [GREP, GREP, ADD, ADD, CHECK, GIT_ADD, READ])
    [m] = detect_repeated_recipes([a, b])
    assert m.kind == "repeated_recipe"
    assert m.detail["steps"] == [SIG_ADD, SIG_CHECK, "Bash:git add"]
    assert sorted(s["session_id"] for s in m.detail["sessions"]) == ["a", "b"]
    assert (m.session_id, m.file, m.line, m.timestamp) == ("a", "a.jsonl", 3, "2026-12-01T10:02:00Z")
    assert {s["session_id"]: s["line"] for s in m.detail["sessions"]} == {"a": 3, "b": 4}
    assert m.excerpt == f"{SIG_ADD} → {SIG_CHECK} → Bash:git add"


def test_repeated_recipe_reports_only_maximal(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, ADD, CHECK, GIT_ADD, GIT_COMMIT, GREP])
    b = session_with(tmp_path, "b", 2, [GREP, ADD, CHECK, GIT_ADD, GIT_COMMIT, READ])
    [m] = detect_repeated_recipes([a, b])
    assert len(m.detail["steps"]) == 4  # not also its two 3-step parts


def test_repeated_recipe_shorter_part_in_more_sessions_is_reported_too(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, ADD, CHECK, GIT_ADD, GIT_COMMIT, GREP])
    b = session_with(tmp_path, "b", 2, [GREP, ADD, CHECK, GIT_ADD, GIT_COMMIT, READ])
    c = session_with(tmp_path, "c", 3, [READ, ADD, CHECK, GIT_ADD, EDIT_B])
    moments = detect_repeated_recipes([a, b, c])
    by_len = {len(m.detail["steps"]): sorted(s["session_id"] for s in m.detail["sessions"]) for m in moments}
    assert by_len == {4: ["a", "b"], 3: ["a", "b", "c"]}


def test_repeated_recipe_ignores_single_session(tmp_path):
    a = session_with(tmp_path, "a", 1, [ADD, CHECK, GIT_ADD, READ, ADD, CHECK, GIT_ADD])
    b = session_with(tmp_path, "b", 2, [READ, GREP, EDIT_B])
    assert detect_repeated_recipes([a, b]) == []


def test_repeated_recipe_ignores_runs_shorter_than_min_len(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, ADD, CHECK, GREP])
    b = session_with(tmp_path, "b", 2, [GREP, ADD, CHECK, READ])
    assert detect_repeated_recipes([a, b]) == []


def test_repeated_recipe_ignores_runs_of_only_bare_tool_names(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, EDIT_B, GREP, EDIT_B, ADD])
    b = session_with(tmp_path, "b", 2, [READ, EDIT_B, GREP, EDIT_B, CHECK])
    assert detect_repeated_recipes([a, b]) == []


def test_repeated_recipe_uses_main_sessions_only(tmp_path):
    a = session_with(tmp_path, "a", 1, [READ, ADD, CHECK, GIT_ADD])
    agent = loaded_subagent(tmp_path, steps("a", 2, [ADD, CHECK, GIT_ADD, READ]))
    assert detect_repeated_recipes([a, agent]) == []


def test_repeated_recipe_is_located_in_the_earliest_session_whatever_the_input_order(tmp_path):
    a = session_with(tmp_path, "a", 1, [ADD, CHECK, GIT_ADD])
    b = session_with(tmp_path, "b", 2, [ADD, CHECK, GIT_ADD])
    [m] = detect_repeated_recipes([b, a])
    assert m.session_id == "a"
