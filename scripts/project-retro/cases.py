"""Private labelled cases for scoring /project-retro reports: `<home>/evals/cases.yaml` and saved excerpts.

A case is a finding the person labelled `real` or `noise`, or a miss they remembered, with its
evidence location in the session logs. Each located case keeps a masked excerpt of those lines in
`evals/excerpts/<id>.txt`, so it survives Claude Code deleting the logs. Never written inside the repo.

Usage:
    python scripts/project-retro/cases.py add --label {real,noise} --category CAT --summary TEXT
        [--evidence SESSION:START-END ...] [--report PATH] [--project-root PATH] [--claude-dir PATH]
    python scripts/project-retro/cases.py validate [--project-root PATH] [--claude-dir PATH]

No `--evidence` makes an unlocated case. `validate` prints one line per problem; exit 1 if any.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import yaml

from collect import retro_home
from masking import mask_secrets
from transcripts import Record, content_blocks, project_log_dir, read_records

LABELS = ("real", "noise")
BLOCK_LIMIT = 2000  # characters kept per content block in an excerpt; tool output can be whole files
_EVIDENCE = re.compile(r"^(?P<session>[^:\s]+):(?P<start>\d+)(?:-(?P<end>\d+))?$")


@dataclass
class Evidence:
    session_id: str
    line_start: int
    line_end: int


@dataclass
class Case:
    id: str
    label: str
    category: str
    summary: str
    evidence: list[Evidence]
    located: bool
    excerpt_file: str | None  # relative to evals/
    added: str
    source_report: str | None


def cases_path(home: Path) -> Path:
    return Path(home) / "evals" / "cases.yaml"


# --- load / save / validate -------------------------------------------------


def _evidence(raw: dict) -> Evidence:
    start = int(raw["line_start"])
    end = raw.get("line_end")
    return Evidence(str(raw["session_id"]), start, int(end) if end is not None else start)


def load_cases(path: Path) -> list[Case]:
    path = Path(path)
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace")) or {}
    cases = []
    for raw in data.get("cases") or []:
        cases.append(Case(
            id=str(raw["id"]), label=str(raw.get("label")), category=str(raw.get("category")),
            summary=str(raw.get("summary", "")), evidence=[_evidence(e) for e in raw.get("evidence") or []],
            located=bool(raw.get("located")), excerpt_file=raw.get("excerpt_file"),
            added=str(raw.get("added")), source_report=raw.get("source_report")))
    return cases


def save_cases(path: Path, cases: list[Case]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump({"cases": [asdict(c) for c in cases]}, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")


def validate_cases(cases: list[Case]) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for c in cases:
        if c.label not in LABELS:
            problems.append(f"{c.id}: label must be real or noise")
        if c.located and not c.evidence:
            problems.append(f"{c.id}: located case has no evidence")
        if not c.located and c.evidence:
            problems.append(f"{c.id}: unlocated case has evidence")
        for e in c.evidence:
            if e.line_start < 1 or e.line_end < e.line_start:
                problems.append(f"{c.id}: evidence {e.session_id}:{e.line_start}-{e.line_end} ends before it starts")
        if c.id in seen:
            problems.append(f"{c.id}: duplicate id")
        seen.add(c.id)
    return problems


# --- excerpts ---------------------------------------------------------------


def session_file(log_dir: Path, session_id: str) -> Path:
    """`<id>.jsonl` for a main session; `<parent>/subagents/agent-x.jsonl` for `parent/agent-x`."""
    if "/" in session_id:
        parent, agent = session_id.split("/", 1)
        return Path(log_dir) / parent / "subagents" / f"{agent}.jsonl"
    return Path(log_dir) / f"{session_id}.jsonl"


def _clip(text: str) -> str:
    return text if len(text) <= BLOCK_LIMIT else text[:BLOCK_LIMIT - 1] + "…"


def _inputs(value: object) -> str:
    """Tool input as readable `key=value` pairs (masking happens on the whole excerpt afterwards)."""
    if not isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return " ".join(f"{k}={v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}" for k, v in value.items())


def _visible(record: Record) -> str:
    """A record reduced to its type and visible text: person/assistant text, tool name + input, tool result text."""
    parts: list[str] = []
    for block in content_blocks(record):
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text" and isinstance(block.get("text"), str):
            parts.append(_clip(block["text"]))
        elif kind == "tool_use":
            parts.append(_clip(f"[{block.get('name')}] {_inputs(block.get('input'))}"))
        elif kind == "tool_result":
            content = block.get("content")
            if isinstance(content, list):
                content = " ".join(p["text"] for p in content if isinstance(p, dict) and isinstance(p.get("text"), str))
            flag = " (error)" if block.get("is_error") else ""
            parts.append(_clip(f"[result{flag}] {content if isinstance(content, str) else ''}"))
    return f"{record.line} {record.data.get('type', '?')}: " + " | ".join(parts)


def build_excerpt(log_dir: Path, evidence: list[Evidence]) -> str:
    """Masked text of the evidence lines. Raises FileNotFoundError when a session file is gone."""
    chunks: list[str] = []
    for e in evidence:
        path = session_file(log_dir, e.session_id)
        if not path.exists():
            raise FileNotFoundError(f"session log not found for {e.session_id}: {path}")
        records, _bad = read_records(path)
        lines = [_visible(r) for r in records if e.line_start <= r.line <= e.line_end]
        chunks.append(f"== {e.session_id}:{e.line_start}-{e.line_end}\n" + "\n".join(lines))
    return mask_secrets("\n\n".join(chunks)) + "\n"


# --- add --------------------------------------------------------------------


def _next_id(cases: list[Case]) -> str:
    numbers = [int(c.id[1:]) for c in cases if re.fullmatch(r"C\d+", c.id)]
    return f"C{max(numbers, default=0) + 1:03d}"


def add_case(home: Path, log_dir: Path, *, label: str, category: str, summary: str, evidence: list[Evidence],
             source_report: str | None, today: date) -> Case:
    """Append a case to `cases.yaml`, saving a masked excerpt when it is located. Validates before writing."""
    path = cases_path(home)
    cases = load_cases(path)
    case_id = _next_id(cases)
    excerpt = build_excerpt(log_dir, evidence) if evidence else None  # before any write
    case = Case(case_id, label, category, summary, list(evidence), bool(evidence),
                f"excerpts/{case_id}.txt" if excerpt is not None else None, today.isoformat(), source_report)
    problems = validate_cases(cases + [case])
    if problems:
        raise ValueError("; ".join(problems))
    if excerpt is not None:
        target = Path(home) / "evals" / case.excerpt_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(excerpt, encoding="utf-8")
    save_cases(path, cases + [case])
    return case


# --- CLI --------------------------------------------------------------------


def parse_evidence(text: str) -> Evidence:
    match = _EVIDENCE.match(text)
    if not match:
        raise argparse.ArgumentTypeError(f"evidence must be SESSION:START-END or SESSION:LINE, got {text!r}")
    start = int(match["start"])
    return Evidence(match["session"], start, int(match["end"]) if match["end"] else start)


def _paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project-root", type=Path, default=None, help="default: current directory")
    parser.add_argument("--claude-dir", type=Path, default=None, help="default: ~/.claude")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Private labelled cases for scoring /project-retro reports.")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="add one labelled case")
    add.add_argument("--label", choices=LABELS, required=True)
    add.add_argument("--category", required=True)
    add.add_argument("--summary", required=True)
    add.add_argument("--evidence", type=parse_evidence, action="append", default=[], metavar="SESSION:START-END")
    add.add_argument("--report", default=None, help="report the finding came from")
    _paths(add)
    validate = sub.add_parser("validate", help="check cases.yaml")
    _paths(validate)
    args = parser.parse_args(argv)

    project_root = args.project_root if args.project_root is not None else Path.cwd()
    claude_dir = args.claude_dir if args.claude_dir is not None else Path.home() / ".claude"
    home = retro_home(claude_dir, project_root)

    if args.command == "validate":
        try:
            problems = validate_cases(load_cases(cases_path(home)))
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as e:
            print(f"error: {cases_path(home)}: {e}", file=sys.stderr)
            return 1
        for problem in problems:
            print(problem)
        return 1 if problems else 0

    try:
        case = add_case(home, project_log_dir(project_root, claude_dir), label=args.label, category=args.category,
                        summary=args.summary, evidence=args.evidence, source_report=args.report,
                        today=date.today())
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    where = "located" if case.located else "unlocated"
    print(f"added {case.id} ({case.label}, {case.category}, {where})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
