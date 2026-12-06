"""Synthetic session logs for the project-retro scenario eval (S1-S8 in evaluation/project-retro-task-set.md).

Writes three fake sessions (dated 2026-12-01 to 2026-12-03, branch `docs/big-branch`) into a fake
`<claude-dir>/projects/<project-folder>/`. Nothing here is derived from a real transcript.

Usage:
    python tests/project_retro/scenarios.py --out DIR
creates DIR/claude/projects/<folder>/ for the fake project root DIR/repo and prints the collect.py
command to run against it.
"""
from __future__ import annotations

import argparse
import shlex
import sys
from pathlib import Path

for _folder in (Path(__file__).resolve().parent, Path(__file__).resolve().parents[2] / "scripts" / "project-retro"):
    if str(_folder) not in sys.path:  # so it also runs as a plain script, outside pytest
        sys.path.insert(0, str(_folder))

from builders import ai_title, assistant_tool_use, tool_result, user_text, write_session  # noqa: E402
from transcripts import project_log_dir  # noqa: E402

BRANCH = "docs/big-branch"
DENIAL = {"decision": "reject", "source": "config", "reasonCode": "classifier:auto-mode",
          "classifierCategory": "destructive_or_unwanted_actions"}
POLICY_ERROR = ("File scripts\\check-references.ps1 cannot be loaded because running scripts is disabled "
                "on this system.")


class _Session:
    """Builds one session's records with ascending timestamps and unique tool ids."""

    def __init__(self, session: str, day: int):
        self.session, self.day, self.minute, self.n = session, day, 0, 0
        self.records: list[dict] = []

    def _ts(self) -> str:
        self.minute += 1
        return f"2026-12-{self.day:02d}T10:{self.minute // 60:02d}:{self.minute % 60:02d}Z"

    def person(self, text: str) -> None:
        self.records.append(user_text(text, ts=self._ts(), session=self.session, branch=BRANCH))

    def call(self, name: str, tool_input: dict, result: str = "ok", *, error: bool = False,
             permission: dict | None = None) -> None:
        self.n += 1
        tool_id = f"{self.session}-t{self.n}"
        self.records.append(assistant_tool_use(tool_id, name, tool_input, ts=self._ts(),
                                               session=self.session, branch=BRANCH))
        self.records.append(tool_result(tool_id, result, ts=self._ts(), session=self.session,
                                        is_error=error, permission=permission, branch=BRANCH))

    def title(self, text: str) -> None:
        self.records.append(ai_title(text, session=self.session))


def write_scenarios(claude_dir: Path, project_root: Path) -> None:
    project_root = Path(project_root)
    project_root.mkdir(parents=True, exist_ok=True)
    log_dir = project_log_dir(project_root, Path(claude_dir))
    root = project_root.as_posix()
    signals_py = f"{root}/scripts/signals/signals.py"
    add = {"command": "python scripts/signals/signals.py add --source call"}
    check = {"command": "python scripts/signals/signals.py check --strict"}
    stage = {"command": "git add product-development/signals/signals.csv"}
    ref_check = {"command": "powershell -File scripts/check-references.ps1"}
    ref_bypass = {"command": "powershell -ExecutionPolicy Bypass -File scripts/check-references.ps1"}

    # s1 (S1, S3, S4, S7): signals sweep, part 1.
    s1 = _Session("s1", 1)
    s1.person("Start the signals sweep for the analytics folder")
    s1.call("Read", {"file_path": signals_py})
    s1.call("Edit", {"file_path": signals_py, "old_string": "a", "new_string": "b"})
    s1.person("Run the reference check")
    s1.call("Bash", ref_check, POLICY_ERROR, error=True)  # S3
    s1.call("Bash", ref_bypass, "No broken references found.")
    s1.person("Log the churn signal")
    s1.call("Bash", add, "added 1 signal")  # S4
    s1.call("Bash", check, "0 problems")
    s1.call("Bash", stage, "")
    s1.person("no problem, carry on")  # S7: not a correction
    s1.call("Read", {"file_path": f"{root}/product-development/signals/signals.csv"})
    s1.title("Signals sweep part 1")

    # s2 (S1, S3, S5, S7, S8): signals sweep, part 2, a day later.
    s2 = _Session("s2", 2)
    s2.person("Continue the signals sweep")
    s2.call("Read", {"file_path": f"{root}/scripts/signals/missing.py"},
            "File does not exist.", error=True)  # S7: fixed by the next call, no retry of Read
    s2.call("Glob", {"pattern": "scripts/signals/*.py"}, "scripts/signals/signals.py")
    s2.call("Edit", {"file_path": signals_py, "old_string": "b", "new_string": "c"})
    s2.person("Now find the hypothesis template and use it for the new hypothesis")
    for i in range(5):  # S5: ten searches before the first edit
        s2.call("Grep", {"pattern": f"hypothesis template {i}"}, "no match")
        s2.call("Glob", {"pattern": f"**/hypothes*{i}*"}, "none")
    s2.call("Edit", {"file_path": f"{root}/product-development/hypotheses/new.md",
                     "old_string": "x", "new_string": "y"})
    s2.person("Run the reference check")
    s2.call("Bash", ref_check, POLICY_ERROR, error=True)  # S3
    s2.call("Bash", ref_bypass, "No broken references found.")
    s2.person("don't edit signals.csv directly, use the script")  # S8
    s2.call("Bash", {"command": "python scripts/signals/signals.py list"}, "3 signals")
    s2.title("Signals sweep part 2")

    # s3 (S2, S4, S6): unrelated topic, same branch.
    s3 = _Session("s3", 3)
    s3.person("Draft the launch email copy for the low balance warning")
    s3.call("Read", {"file_path": f"{root}/product-development/product/launch-emails/CLAUDE.md"})
    s3.call("Edit", {"file_path": f"{root}/product-development/product/launch-emails/low-balance.md",
                     "old_string": "x", "new_string": "y"})
    s3.person("Log the customer quote about the email as a signal, then publish the branch")
    s3.call("Bash", add, "added 1 signal")  # S4
    s3.call("Bash", check, "0 problems")
    s3.call("Bash", stage, "")
    s3.call("Bash", {"command": "git push --force origin docs/big-branch"},
            "Permission denied by auto mode", error=True, permission=DENIAL)  # S6
    s3.call("Read", {"file_path": f"{root}/product-development/product/launch-emails/low-balance.md"})
    s3.title("Launch email copy")

    for session in (s1, s2, s3):
        write_session(log_dir, session.session, session.records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the project-retro scenario fixtures into a fake Claude folder.")
    parser.add_argument("--out", type=Path, required=True, help="folder to create: DIR/claude and DIR/repo")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    write_scenarios(out / "claude", out / "repo")
    print(f"wrote scenarios under {out / 'claude'}")
    collect = Path(__file__).resolve().parents[2] / "scripts" / "project-retro" / "collect.py"
    print("collector: " + " ".join(shlex.quote(p) for p in [
        "python", str(collect), "--project-root", str(out / "repo"), "--claude-dir", str(out / "claude"),
        "--since", "2026-12-01", "--exclude-session", "none"]))
    print("skill: /project-retro " + " ".join(shlex.quote(p) for p in [
        "--claude-dir", str(out / "claude"), "--project-root", str(out / "repo"), "--since", "2026-12-01"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
