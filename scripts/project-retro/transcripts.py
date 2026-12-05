"""Read one project's Claude Code session logs for a time window.

Locates the project's log folder, reads session files line by line (skipping and counting
malformed lines), discovers sessions and their subagents, cuts a session at a retro
invocation, and builds a per-session context. No model calls, no network, read-only.

`project_folder_name` is adapted from BayramAnnakov/claude-reflect (MIT), scripts/lib/reflect_utils.py @ b6c42326903af3dd2bf3772b979730a44d8548ca
Copyright (c) Bayram Annakov, MIT License
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from masking import mask_secrets

FIRST_MESSAGE_MAX = 300
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit")
RETRO_COMMAND = re.compile(r"<command-name>/?(?:[\w.-]+:)?project-retro</command-name>")
RETRO_SKILL = re.compile(r"^(?:[\w.-]+:)?project-retro$")


@dataclass(frozen=True)
class Record:
    line: int  # 1-based line number in its file
    data: dict


@dataclass(frozen=True)
class SessionFile:
    session_id: str  # main session id; for a subagent, "<parent-id>/agent-<x>"
    path: Path
    is_subagent: bool
    parent_session_id: str | None


@dataclass
class LoadedSession:
    file: SessionFile
    records: list[Record]  # in-window records only, already cut at a retro invocation
    bad_lines: int
    truncated_at: int | None  # line of the retro invocation, if cut


@dataclass
class SessionContext:
    session_id: str
    file: str  # path relative to the project log folder, forward slashes
    is_subagent: bool
    parent_session_id: str | None
    title: str | None  # last `ai-title` record's aiTitle
    first_message: str | None  # first genuine person message, masked, max 300 chars
    branches: list[str]  # distinct gitBranch values, in order seen
    start: str | None  # first in-window timestamp (ISO, as in the log)
    end: str | None
    entrypoint: str | None
    files_edited: list[str]  # file_path inputs of Edit/Write/NotebookEdit, distinct, in order
    truncated_at: int | None


# --- locating ---------------------------------------------------------------


def project_folder_name(project_root: str) -> str:
    """Claude Code's folder name for a project: every non-ASCII-alphanumeric UTF-16 unit becomes `-`."""
    units = len(project_root.encode("utf-16-le", errors="surrogatepass")) // 2
    out: list[str] = []
    for ch in project_root:
        if ch.isascii() and ch.isalnum():
            out.append(ch)
        else:
            width = 2 if ord(ch) > 0xFFFF else 1
            out.append("-" * width)
    name = "".join(out)
    assert len(name) == units
    return name


def project_log_dir(project_root: Path, claude_dir: Path) -> Path:
    return Path(claude_dir) / "projects" / project_folder_name(str(project_root))


# --- reading ----------------------------------------------------------------


def read_records(path: Path) -> tuple[list[Record], int]:
    """Parse a JSONL session file. Malformed or non-object lines are skipped and counted."""
    records: list[Record] = []
    bad = 0
    with Path(path).open(encoding="utf-8", errors="replace", newline="\n") as handle:
        for number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                data = json.loads(raw)
            except ValueError:
                bad += 1
                continue
            if isinstance(data, dict):
                records.append(Record(number, data))
            else:
                bad += 1
    return records, bad


def _parse_ts(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def content_blocks(record: Record) -> list:
    message = record.data.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return content if isinstance(content, list) else []


def person_texts(record: Record) -> list[str]:
    """Text parts of a genuine person message, else []. Tool results, meta, sidechain and subagent records are not."""
    data = record.data
    if data.get("type") != "user" or data.get("isMeta") or data.get("isSidechain"):
        return []
    blocks = content_blocks(record)
    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks):
        return []
    return [b["text"] for b in blocks
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]


def is_retro_invocation(record: Record) -> bool:
    data = record.data
    if data.get("type") == "user":
        return any(RETRO_COMMAND.search(text) for text in person_texts(record))
    if data.get("type") == "assistant":
        for block in content_blocks(record):
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill":
                skill = (block.get("input") or {}).get("skill")
                if isinstance(skill, str) and RETRO_SKILL.match(skill):
                    return True
    return False


def discover_sessions(log_dir: Path, exclude_session_ids: set[str]) -> list[SessionFile]:
    """Main sessions and their subagents. Excluding a session id also excludes its subagents."""
    log_dir = Path(log_dir)
    found: list[SessionFile] = []
    for path in sorted(log_dir.glob("*.jsonl")):
        if path.stem not in exclude_session_ids:
            found.append(SessionFile(path.stem, path, False, None))
    for path in sorted(log_dir.glob("*/subagents/agent-*.jsonl")):
        parent = path.parent.parent.name
        if parent not in exclude_session_ids:
            found.append(SessionFile(f"{parent}/{path.stem}", path, True, parent))
    return found


def load_session(sf: SessionFile, since: datetime, until: datetime,
                 entrypoint: str | None) -> LoadedSession | None:
    """In-window records (since <= ts < until, UTC), cut at a retro invocation.

    Records without a timestamp are kept when the session has in-window records.
    Returns None when nothing is in the window or the entrypoint does not match.
    """
    records, bad = read_records(sf.path)
    truncated_at = None
    for index, record in enumerate(records):
        if is_retro_invocation(record):
            truncated_at = record.line
            records = records[:index]
            break

    stamped = [(r, _parse_ts(r.data.get("timestamp"))) for r in records]
    in_window = {r.line for r, ts in stamped if ts is not None and since <= ts < until}
    if not in_window:
        return None
    kept = [r for r, ts in stamped if r.line in in_window or ts is None]

    if entrypoint is not None:
        seen = next((r.data["entrypoint"] for r in kept if r.data.get("entrypoint")), None)
        if seen != entrypoint:
            return None
    return LoadedSession(sf, kept, bad, truncated_at)


# --- per-session context ----------------------------------------------------


def relative_file(sf: SessionFile) -> str:
    """Path of a session file relative to the project log folder, forward slashes."""
    return f"{sf.parent_session_id}/subagents/{sf.path.name}" if sf.is_subagent else sf.path.name


def session_context(loaded: LoadedSession) -> SessionContext:
    sf = loaded.file
    title = None
    first_message = None
    branches: list[str] = []
    entrypoint = None
    edited: list[str] = []
    stamps: list[tuple[datetime, str]] = []

    for record in loaded.records:
        data = record.data
        if data.get("type") == "ai-title" and isinstance(data.get("aiTitle"), str):
            title = data["aiTitle"]
        branch = data.get("gitBranch")
        if isinstance(branch, str) and branch and branch not in branches:
            branches.append(branch)
        if entrypoint is None and data.get("entrypoint"):
            entrypoint = data["entrypoint"]
        parsed = _parse_ts(data.get("timestamp"))
        if parsed is not None:
            stamps.append((parsed, data["timestamp"]))
        if first_message is None and not sf.is_subagent:
            text = next((t for t in person_texts(record) if not t.lstrip().startswith("<") and t.strip()), None)
            if text is not None:
                masked = " ".join(mask_secrets(text).split())
                first_message = masked[:FIRST_MESSAGE_MAX]
        if data.get("type") == "assistant":
            for block in content_blocks(record):
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in EDIT_TOOLS:
                    inp = block.get("input") or {}
                    target = inp.get("file_path") or inp.get("notebook_path")
                    if isinstance(target, str) and target not in edited:
                        edited.append(target)

    return SessionContext(
        session_id=sf.session_id,
        file=relative_file(sf),
        is_subagent=sf.is_subagent,
        parent_session_id=sf.parent_session_id,
        title=title,
        first_message=first_message,
        branches=branches,
        start=min(stamps)[1] if stamps else None,
        end=max(stamps)[1] if stamps else None,
        entrypoint=entrypoint,
        files_edited=edited,
        truncated_at=loaded.truncated_at,
    )
