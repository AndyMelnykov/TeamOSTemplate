"""Synthetic Claude Code session-log records, shaped like the real ones.

Shared by the project-retro unit tests and the scenario fixtures. Nothing here is derived
from a real transcript.
"""
from __future__ import annotations

import json
from pathlib import Path

CWD = "c:\\r"


def _base(kind: str, *, session: str, ts: str | None, branch: str = "main",
          entrypoint: str = "claude-vscode", sidechain: bool = False) -> dict:
    rec: dict = {"type": kind, "sessionId": session}
    if ts is not None:
        rec["timestamp"] = ts
    rec.update({"cwd": CWD, "gitBranch": branch, "entrypoint": entrypoint, "isSidechain": sidechain})
    return rec


def user_text(text: str, *, ts: str, session: str, branch: str = "main",
              entrypoint: str = "claude-vscode", meta: bool = False) -> dict:
    rec = _base("user", session=session, ts=ts, branch=branch, entrypoint=entrypoint)
    if meta:
        rec["isMeta"] = True
    rec["message"] = {"role": "user", "content": [{"type": "text", "text": text}]}
    return rec


def assistant_tool_use(tool_id: str, name: str, input: dict, *, ts: str, session: str,
                       branch: str = "main") -> dict:
    rec = _base("assistant", session=session, ts=ts, branch=branch)
    rec["message"] = {"role": "assistant",
                      "content": [{"type": "tool_use", "id": tool_id, "name": name, "input": input}]}
    return rec


def tool_result(tool_id: str, content: str, *, ts: str, session: str, is_error: bool = False,
                permission: dict | None = None, branch: str = "main") -> dict:
    rec = _base("user", session=session, ts=ts, branch=branch)
    block = {"type": "tool_result", "tool_use_id": tool_id, "content": content}
    if is_error:
        block["is_error"] = True
    rec["message"] = {"role": "user", "content": [block]}
    if permission is not None:
        rec["permissionDecision"] = permission
    return rec


def ai_title(title: str, *, session: str) -> dict:
    return {"type": "ai-title", "aiTitle": title, "sessionId": session}


def interrupt(*, ts: str, session: str) -> dict:
    return user_text("[Request interrupted by user for tool use]", ts=ts, session=session)


def write_session(dir: Path, session_id: str, records: list[dict]) -> Path:
    path = Path(dir) / f"{session_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path


def write_subagent(dir: Path, parent_id: str, agent: str, records: list[dict]) -> Path:
    path = Path(dir) / parent_id / "subagents" / f"agent-{agent}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    marked = [{**r, "isSidechain": True} if "isSidechain" in r else r for r in records]
    path.write_text("".join(json.dumps(r) + "\n" for r in marked), encoding="utf-8")
    return path
