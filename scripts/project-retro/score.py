"""Score a /project-retro report against the person's labelled cases. Prints counts, never percentages.

Reads the report's ```yaml retro-findings``` block and `<home>/evals/cases.yaml`. A finding matches a
case when they cite the same session with line ranges that overlap, allowing `tolerance` lines of slack.

Counts:
  real found      located `real` cases that at least one finding matches
  noise reported  `noise` cases matched only by findings that match no `real` case
  real missed     located `real` cases no finding matches
  unlabelled      findings that match no case
  unlocated       `real` cases with no location, not scored

Usage:
    python scripts/project-retro/score.py [REPORT] [--project-root PATH] [--claude-dir PATH]
REPORT defaults to the newest file in `<home>/reports/`.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

from cases import Case, Evidence, cases_path, load_cases
from collect import retro_home

DEFAULT_TOLERANCE = 5
_BLOCK = re.compile(r"^```ya?ml[ \t]+retro-findings[ \t]*\r?\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)


@dataclass
class Finding:
    id: str
    category: str
    severity: str
    scope: str
    summary: str
    lands_in: str
    evidence: list[Evidence]


@dataclass
class Score:
    real_found: int
    noise_reported: int
    real_missed: int
    unlabelled: int
    unlocated: int


def parse_findings(report_text: str) -> list[Finding]:
    """Findings from the report's `retro-findings` block; [] when there is none. Raises ValueError on bad YAML."""
    match = _BLOCK.search(report_text)
    if not match:
        return []
    try:
        data = yaml.safe_load(match.group(1)) or {}
        findings = []
        for raw in data.get("findings") or []:
            evidence = []
            for e in raw.get("evidence") or []:
                start = int(e["line_start"])
                end = e.get("line_end")
                evidence.append(Evidence(str(e["session_id"]), start, int(end) if end is not None else start))
            findings.append(Finding(str(raw.get("id")), str(raw.get("category")), str(raw.get("severity")),
                                    str(raw.get("scope")), str(raw.get("summary", "")), str(raw.get("lands_in")),
                                    evidence))
    except (yaml.YAMLError, AttributeError, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"retro-findings block is not valid: {e}") from e
    return findings


def overlaps(a: Evidence, b: Evidence, tolerance: int) -> bool:
    return (a.session_id == b.session_id
            and a.line_start - tolerance <= b.line_end
            and b.line_start <= a.line_end + tolerance)


def _matches(f: Finding, c: Case, tolerance: int) -> bool:
    return any(overlaps(fe, ce, tolerance) for fe in f.evidence for ce in c.evidence)


def score(findings: list[Finding], cases: list[Case], tolerance: int = DEFAULT_TOLERANCE) -> Score:
    located = [c for c in cases if c.located and c.evidence]
    real = [c for c in located if c.label == "real"]
    noise = [c for c in located if c.label == "noise"]

    real_hit: set[str] = set()
    noise_hit: set[str] = set()
    unlabelled = 0
    for f in findings:
        hits_real = [c.id for c in real if _matches(f, c, tolerance)]
        hits_noise = [c.id for c in noise if _matches(f, c, tolerance)]
        if hits_real:
            real_hit.update(hits_real)  # a finding matching both real and noise counts as real
        elif hits_noise:
            noise_hit.update(hits_noise)
        else:
            unlabelled += 1
    return Score(
        real_found=len(real_hit),
        noise_reported=len(noise_hit),
        real_missed=len(real) - len(real_hit),
        unlabelled=unlabelled,
        unlocated=sum(1 for c in cases if c.label == "real" and not c.located),
    )


def format_score(s: Score) -> str:
    return (f"real found: {s.real_found}, noise reported: {s.noise_reported}, real missed: {s.real_missed}, "
            f"unlabelled findings: {s.unlabelled}, unlocated misses: {s.unlocated} (not scored)")


def newest_report(home: Path) -> Path | None:
    reports = [p for p in (Path(home) / "reports").glob("*.md") if p.is_file()]
    return max(reports, key=lambda p: (p.stat().st_mtime, p.name)) if reports else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score a /project-retro report against labelled cases.")
    parser.add_argument("report", nargs="?", type=Path, default=None, help="default: newest file in reports/")
    parser.add_argument("--project-root", type=Path, default=None, help="default: current directory")
    parser.add_argument("--claude-dir", type=Path, default=None, help="default: ~/.claude")
    args = parser.parse_args(argv)

    project_root = args.project_root if args.project_root is not None else Path.cwd()
    claude_dir = args.claude_dir if args.claude_dir is not None else Path.home() / ".claude"
    home = retro_home(claude_dir, project_root)
    report = args.report if args.report is not None else newest_report(home)
    if report is None:
        print(f"error: no report found in {home / 'reports'}", file=sys.stderr)
        return 1
    try:
        findings = parse_findings(Path(report).read_text(encoding="utf-8", errors="replace"))
        cases = load_cases(cases_path(home))
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(format_score(score(findings, cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
