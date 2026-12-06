import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from collect import main as collect_main
from scenarios import main as scenarios_main, write_scenarios


def run_collect(tmp_path) -> dict:
    assert collect_main(["--project-root", str(tmp_path / "repo"), "--claude-dir", str(tmp_path / "claude"),
                         "--since", "2026-12-01", "--exclude-session", "none"]) == 0
    [digest_path] = (tmp_path / "claude" / "project-retro").glob("*/digests/*.json")
    return json.loads(digest_path.read_text(encoding="utf-8"))


def test_scenarios_produce_expected_moments(tmp_path, capsys):
    write_scenarios(tmp_path / "claude", tmp_path / "repo")
    digest = run_collect(tmp_path)
    kinds = Counter(m["kind"] for m in digest["moments"])
    assert kinds["tool_error"] == 3          # S3 x2, S7 x1
    assert kinds["denied_by_rule"] == 1      # S6
    assert kinds["correction"] == 1          # S8 only; S7 phrase is not a correction
    assert kinds["long_search"] == 1         # S5
    assert kinds["repeated_recipe"] >= 1     # S4
    assert {s["title"] for s in digest["sessions"]} == {"Signals sweep part 1", "Signals sweep part 2", "Launch email copy"}


def test_scenario_moments_land_in_the_right_sessions(tmp_path):
    write_scenarios(tmp_path / "claude", tmp_path / "repo")
    digest = run_collect(tmp_path)
    where = {(m["kind"], m["session_id"]) for m in digest["moments"]}
    assert ("denied_by_rule", "s3") in where and ("correction", "s2") in where and ("long_search", "s2") in where
    assert {sid for kind, sid in where if kind == "tool_error"} == {"s1", "s2"}
    [error_in_s1] = [m for m in digest["moments"] if m["kind"] == "tool_error" and m["session_id"] == "s1"]
    assert error_in_s1["detail"] == {"tool": "Bash", "retried": True}
    s7 = [m for m in digest["moments"] if m["kind"] == "tool_error" and m["detail"]["tool"] == "Read"]
    assert [m["detail"]["retried"] for m in s7] == [False]    # S7: fixed by the next call, no retry
    recipe = next(m for m in digest["moments"] if m["kind"] == "repeated_recipe"
                  and m["detail"]["steps"][0].endswith("signals.py add"))
    assert sorted(s["session_id"] for s in recipe["detail"]["sessions"]) == ["s1", "s3"]  # S4
    assert recipe["detail"]["steps"][-1] == "Bash:git add"


def test_scenario_sessions_share_a_file_and_a_branch(tmp_path):
    write_scenarios(tmp_path / "claude", tmp_path / "repo")
    sessions = {s["session_id"]: s for s in run_collect(tmp_path)["sessions"]}
    shared = set(sessions["s1"]["files_edited"]) & set(sessions["s2"]["files_edited"])
    assert [Path(p).name for p in shared] == ["signals.py"]                   # S1
    assert not set(sessions["s3"]["files_edited"]) & set(sessions["s1"]["files_edited"])  # S2
    assert all(s["branches"] == ["docs/big-branch"] for s in sessions.values())


def test_scenarios_cli_writes_fixtures_and_prints_commands(tmp_path, capsys):
    assert scenarios_main(["--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "collect.py" in out and "/project-retro" in out and "--since 2026-12-01" in out
    assert len(list((tmp_path / "out" / "claude" / "projects").glob("*/s*.jsonl"))) == 3


def test_scenarios_script_runs_standalone(tmp_path):
    script = Path(__file__).with_name("scenarios.py")
    done = subprocess.run([sys.executable, "-I", str(script), "--out", str(tmp_path / "out")],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    assert "wrote scenarios under" in done.stdout
