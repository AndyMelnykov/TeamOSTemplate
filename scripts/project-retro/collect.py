"""Collect one project's recent Claude Code sessions into a private JSON digest for /project-retro.

Reads `<claude-dir>/projects/<project-folder>/` for a time window, extracts per-session context and
candidate moments, and writes `<claude-dir>/project-retro/<project-folder>/digests/YYYY-MM-DD.json`.
Nothing is written inside the repo. No model calls, no network.

Usage:
    python scripts/project-retro/collect.py [--project-root PATH] [--claude-dir PATH]
        [--days N | --since YYYY-MM-DD | --since-last-run] [--entrypoint NAME] [--exclude-session ID ...]

Prints the count line, then `digest: <path>`. Exit 2 when the project has no session log folder.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from moments import Moment, detect_long_searches, detect_repeated_recipes, detect_turn_moments
from transcripts import (LoadedSession, discover_sessions, load_session, parse_ts, project_folder_name,
                         project_log_dir, session_context)

SCHEMA = 1
DEFAULT_DAYS = 7
DEFAULT_RETENTION_DAYS = 30
MOMENT_KINDS = ("tool_error", "rejection", "denied_by_rule", "interrupt", "correction", "long_search",
                "repeated_recipe")
PRUNED_DIRS = ("digests", "reports")  # evals/ is never pruned
UTC = timezone.utc


def iso_z(moment: datetime) -> str:
    return moment.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def retro_home(claude_dir: Path, project_root: Path) -> Path:
    return Path(claude_dir) / "project-retro" / project_folder_name(str(project_root))


# --- window -----------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect recent Claude Code sessions into a private digest.")
    parser.add_argument("--project-root", type=Path, default=None,
                        help="project the sessions belong to (default: current directory)")
    parser.add_argument("--claude-dir", type=Path, default=None, help="Claude Code config folder (default: ~/.claude)")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--days", type=int, default=None, help=f"last N days (default {DEFAULT_DAYS})")
    window.add_argument("--since", type=date.fromisoformat, default=None,
                        help="from YYYY-MM-DD, 00:00 UTC")
    window.add_argument("--since-last-run", action="store_true", help="from the end of the previous run's window")
    parser.add_argument("--entrypoint", default=None, help="only sessions from this entrypoint, e.g. claude-vscode")
    parser.add_argument("--exclude-session", action="append", default=None, metavar="ID",
                        help="session id to leave out (default: $CLAUDE_CODE_SESSION_ID, the current session)")
    return parser


def resolve_window(args: argparse.Namespace, home: Path, now: datetime) -> tuple[datetime, datetime]:
    """[since, until) in UTC. `until` is always `now`."""
    if args.since is not None:
        return datetime(args.since.year, args.since.month, args.since.day, tzinfo=UTC), now
    if args.since_last_run:
        last = None
        try:
            state = json.loads((Path(home) / "state.json").read_text(encoding="utf-8", errors="replace"))
            last = parse_ts(state.get("last_until")) if isinstance(state, dict) else None
        except (OSError, ValueError):
            pass
        if last is not None:
            return last, now
        print(f"no previous run, using last {DEFAULT_DAYS} days", file=sys.stderr)
        return now - timedelta(days=DEFAULT_DAYS), now
    days = args.days if args.days is not None else DEFAULT_DAYS
    return now - timedelta(days=days), now


# --- retention --------------------------------------------------------------


def retention_days(claude_dir: Path) -> int:
    """`cleanupPeriodDays` from `<claude-dir>/settings.json`, else 30."""
    try:
        settings = json.loads((Path(claude_dir) / "settings.json").read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return DEFAULT_RETENTION_DAYS
    value = settings.get("cleanupPeriodDays") if isinstance(settings, dict) else None
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return DEFAULT_RETENTION_DAYS


def prune(home: Path, keep_days: int, today: date) -> list[Path]:
    """Delete digests and reports dated more than `keep_days` before `today`. `evals/` is left alone."""
    cutoff = today - timedelta(days=keep_days)
    removed: list[Path] = []
    for sub in PRUNED_DIRS:
        folder = Path(home) / sub
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            try:
                dated = date.fromisoformat(path.name[:10])
            except ValueError:
                continue
            if path.is_file() and dated < cutoff:
                path.unlink()
                removed.append(path)
    return removed


# --- digest -----------------------------------------------------------------


def _start(loaded: LoadedSession) -> datetime:
    stamps = [t for t in (parse_ts(r.data.get("timestamp")) for r in loaded.records) if t is not None]
    return min(stamps) if stamps else datetime.max.replace(tzinfo=UTC)


def build_digest(project_root: Path, claude_dir: Path, since: datetime, until: datetime,
                 entrypoint: str | None, exclude: set[str]) -> dict:
    log_dir = project_log_dir(project_root, claude_dir)
    loaded: list[LoadedSession] = []
    for sf in discover_sessions(log_dir, exclude):
        session = load_session(sf, since, until, entrypoint)
        if session is not None:
            loaded.append(session)
    loaded.sort(key=lambda s: (_start(s), s.file.session_id))
    rank = {s.file.session_id: i for i, s in enumerate(loaded)}

    moments: list[Moment] = []
    for session in loaded:
        moments.extend(detect_turn_moments(session))
        moments.extend(detect_long_searches(session))
    moments.extend(detect_repeated_recipes(loaded))
    moments.sort(key=lambda m: (rank[m.session_id], m.file, m.line))

    counts = {kind: 0 for kind in MOMENT_KINDS}
    for moment in moments:
        counts[moment.kind] = counts.get(moment.kind, 0) + 1

    return {
        "schema": SCHEMA,
        "project_folder": project_folder_name(str(project_root)),
        "project_root": str(project_root),
        "window": {"since": iso_z(since), "until": iso_z(until)},
        "generated_at": iso_z(datetime.now(UTC)),
        "sessions": [asdict(session_context(s)) for s in loaded],
        "moments": [{"id": f"M{i:03d}", **asdict(m)} for i, m in enumerate(moments, 1)],
        "counts": {
            "sessions": len(loaded),
            "subagents": sum(1 for s in loaded if s.file.is_subagent),
            "bad_lines": sum(s.bad_lines for s in loaded),
            "moments": counts,
        },
    }


def count_line(digest: dict) -> str:
    counts = digest["counts"]
    subagents = counts["subagents"]
    kinds = " ".join(f"{kind}={n}" for kind, n in counts["moments"].items())
    return (f"{counts['sessions']} sessions ({subagents} subagent{'' if subagents == 1 else 's'}), "
            f"{len(digest['moments'])} moments: {kinds}, {counts['bad_lines']} bad lines")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = args.project_root if args.project_root is not None else Path.cwd()
    claude_dir = args.claude_dir if args.claude_dir is not None else Path.home() / ".claude"
    exclude = set(args.exclude_session) if args.exclude_session is not None else (
        {os.environ["CLAUDE_CODE_SESSION_ID"]} if os.environ.get("CLAUDE_CODE_SESSION_ID") else set())

    log_dir = project_log_dir(project_root, claude_dir)
    if not log_dir.is_dir():
        print(f"no Claude Code sessions found for {project_root} (looked in {log_dir})", file=sys.stderr)
        return 2

    now = datetime.now(UTC).replace(microsecond=0)  # so state.json's last_until is exactly the window end
    home = retro_home(claude_dir, project_root)
    prune(home, retention_days(claude_dir), now.astimezone().date())
    since, until = resolve_window(args, home, now)

    try:
        digest = build_digest(project_root, claude_dir, since, until, args.entrypoint, exclude)
        digests = home / "digests"
        digests.mkdir(parents=True, exist_ok=True)
        path = digests / f"{now.astimezone().date().isoformat()}.json"
        path.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (home / "state.json").write_text(json.dumps({"last_until": digest["window"]["until"]}) + "\n",
                                         encoding="utf-8")
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(count_line(digest))
    print(f"digest: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
