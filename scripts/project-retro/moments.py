"""Candidate moments in a session: places where a retro might find something worth improving.

Per-turn detectors (tool error, rejection, rule denial, interrupt, correction, long search) and the
cross-session repeated-recipe detector. Every excerpt is masked before it is stored. No model calls, no network, read-only.

`is_correction` and its pattern lists are adapted from BayramAnnakov/claude-reflect (MIT), scripts/lib/reflect_utils.py @ b6c42326903af3dd2bf3772b979730a44d8548ca
Copyright (c) Bayram Annakov, MIT License
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from masking import REDACTED, mask_secrets
from transcripts import (EDIT_TOOLS, LoadedSession, Record, content_blocks, parse_ts, person_texts,
                         relative_file)

__all__ = ["Moment", "REDACTED", "mask_secrets", "make_excerpt", "is_correction", "detect_turn_moments",
           "step_signature", "detect_long_searches", "detect_repeated_recipes"]

EXCERPT_LIMIT = 400
CORRECTION_MAX_CHARS = 500
REJECTION_PREFIX = "The user doesn't want to proceed with this tool use"
INTERRUPT_PREFIX = "[Request interrupted by user"


@dataclass
class Moment:
    kind: str  # tool_error | rejection | denied_by_rule | interrupt | correction | long_search | repeated_recipe
    session_id: str
    file: str  # same convention as SessionContext.file
    line: int
    timestamp: str | None
    excerpt: str  # masked, max 400 chars
    detail: dict = field(default_factory=dict)


# --- excerpts ---------------------------------------------------------------


def make_excerpt(text: str, limit: int = EXCERPT_LIMIT) -> str:
    """Masked, whitespace-collapsed, truncated with an ellipsis. Masks first so a secret cut by the limit still goes."""
    collapsed = " ".join(mask_secrets(text).split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1] + "…"


# --- corrections ------------------------------------------------------------

_SLASH_COMMAND = re.compile(r"/[A-Za-z][\w.-]*(?::[\w.-]+)?(?:\s|$)")
_SHORT = 4

_CORRECTION_PATTERNS = [
    r"^no[,.!:;—–-]+\s*\S",
    r"^no\s+\S",
    r"^don't\b|^do not\b",
    r"^stop\b|^never\b",
    r"that's (wrong|incorrect)|that is (wrong|incorrect)",
    r"^actually[,. ]",
    r"^I meant\b|^I said\b",
    r"^I told you\b|^I already told\b",
    r"use .{1,30} not\b",
]

_FALSE_POSITIVE_PATTERNS = [
    r"[?？]$",
    r"^(please|can you|could you|would you|help me)\b",
    r"(help|fix|check|review|figure out|set up)\s+(this|that|it|the)\b",
    r"(error|failed|could not|cannot|can't|unable to)\s+\w+",
    r"(is|was|are|were)\s+(not|broken|failing)",
    r"^I (need|want|would like)\b",
    r"^(ok|okay|alright)[,.]?\s+(so|now|let)",
]

_NON_CORRECTION_PHRASES = [
    r"^no\s+problem",
    r"^no\s+worries",
    r"^no\s+need\b",
    r"^no\s+way\b",
    r"^don't\s+worry",
    r"^don't\s+mind",
    r"^don't\s+bother",
    r"^never\s+mind",
    r"^no\s+idea\b",
    r"^no\s+(?:it|that|this|we|i|you|they)\s+(?:works?|worked|looks?|seems?|sounds?|reads?)\b",
    r"^no\s+(?:it|that|this)\s+(?:'s|is|was)\s+(?:fine|good|ok|okay|right|correct)\b",
    r"^no\s+(?:i|we)\s+(?:think|guess|believe|reckon)\b",
    r"^no\s+(?:you|we|i)\s+(?:can|could|should)\s+go\s+ahead\b",
    r"^no\s+(?:i|we)(?:'m|'re| am| are)?\s+(?:all\s+)?(?:good|done|set|fine)\b",
    r"^no\s+[\w-]+\s+(?:appeared|happened|occurred|showed|showed\s+up|returned"
    r"|existed|came|come|changed|matched|was|were|has|have|had)\b",
    r"^no\s+(?:rush|hurry|pressure|problem|stress)\b",
    r"^stop\s+worrying",
]


def is_correction(text: str) -> bool:
    """True when a person message reads as telling the agent it did something wrong."""
    stripped = text.strip()
    if len(stripped) <= _SHORT or len(stripped) > CORRECTION_MAX_CHARS:
        return False
    if _SLASH_COMMAND.match(stripped):
        return False
    for group in (_FALSE_POSITIVE_PATTERNS, _NON_CORRECTION_PHRASES):
        if any(re.search(p, stripped, re.IGNORECASE) for p in group):
            return False
    return any(re.search(p, stripped, re.IGNORECASE) for p in _CORRECTION_PATTERNS)


# --- per-turn detectors -----------------------------------------------------


def _result_text(block: dict) -> str:
    content = block.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(part["text"] for part in content
                        if isinstance(part, dict) and isinstance(part.get("text"), str))
    return ""


def _tool_uses(records: list[Record]) -> list[tuple[int, str, str]]:
    """(line, tool_use id, tool name) in file order."""
    found = []
    for record in records:
        if record.data.get("type") != "assistant":
            continue
        for block in content_blocks(record):
            if isinstance(block, dict) and block.get("type") == "tool_use":
                found.append((record.line, block.get("id"), block.get("name") or "?"))
    return found


def _was_retried(uses: list[tuple[int, str, str]], after_line: int, tool: str) -> bool:
    """True when the next tool call after `after_line` uses the same tool."""
    return next((name == tool for line, _id, name in uses if line > after_line), False)


def _permission(record: Record) -> dict:
    decision = record.data.get("permissionDecision")
    return decision if isinstance(decision, dict) else {}


def detect_turn_moments(loaded: LoadedSession) -> list[Moment]:
    """Tool errors, rejections, rule denials, interrupts and corrections, in file order.

    Interrupts and corrections only come from main sessions: in a subagent file the "person"
    is the parent agent.
    """
    sf = loaded.file
    file = relative_file(sf)
    uses = _tool_uses(loaded.records)
    names = {tool_id: name for _line, tool_id, name in uses}
    moments: list[Moment] = []

    def add(kind: str, record: Record, text: str, detail: dict) -> None:
        moments.append(Moment(kind, sf.session_id, file, record.line, record.data.get("timestamp"),
                              make_excerpt(text), detail))

    for record in loaded.records:
        if record.data.get("type") != "user":
            continue
        permission = _permission(record)
        for block in content_blocks(record):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_result":
                text = _result_text(block)
                tool = names.get(block.get("tool_use_id"), "?")
                rejected = permission.get("decision") == "reject"
                if rejected and permission.get("source") == "config":
                    add("denied_by_rule", record, text, {
                        "tool": tool,
                        "reason_code": permission.get("reasonCode"),
                        "category": permission.get("classifierCategory"),
                    })
                elif rejected or text.startswith(REJECTION_PREFIX):
                    add("rejection", record, text, {"tool": tool})
                elif block.get("is_error"):
                    add("tool_error", record, text,
                        {"tool": tool, "retried": _was_retried(uses, record.line, tool)})
            elif (block.get("type") == "text" and not sf.is_subagent
                  and isinstance(block.get("text"), str)
                  and block["text"].startswith(INTERRUPT_PREFIX)):
                add("interrupt", record, block["text"], {})

        if sf.is_subagent:
            continue
        for text in person_texts(record):
            if text.lstrip().startswith(("<", "[")):
                continue
            if is_correction(text):
                add("correction", record, text, {})
    return moments


# --- steps ------------------------------------------------------------------

SEARCH_TOOLS = ("Read", "Grep", "Glob")
SEARCH_COMMANDS = frozenset("ls find grep rg cat head tail Get-ChildItem Select-String".split())
SCRIPT_RUNNERS = frozenset("python python3 py node npx powershell".split())
LONG_SEARCH_EXAMPLES = 3


@dataclass(frozen=True)
class _Step:
    line: int
    timestamp: str | None
    name: str
    input: dict


def _steps(records: list[Record]) -> list[_Step]:
    """Every tool call in file order."""
    found = []
    for record in records:
        if record.data.get("type") != "assistant":
            continue
        for block in content_blocks(record):
            if isinstance(block, dict) and block.get("type") == "tool_use":
                inp = block.get("input")
                found.append(_Step(record.line, record.data.get("timestamp"), block.get("name") or "?",
                                   inp if isinstance(inp, dict) else {}))
    return found


def step_signature(name: str, input: dict) -> str:
    """Stable label for a tool call, coarse enough that two runs of the same recipe match."""
    if name == "Skill":
        skill = input.get("skill") if isinstance(input, dict) else None
        return f"Skill:{skill}" if isinstance(skill, str) and skill else "Skill"
    if name != "Bash":
        return name
    command = input.get("command") if isinstance(input, dict) else None
    tokens = command.split() if isinstance(command, str) else []
    if not tokens:
        return "Bash"
    kept = tokens[: 3 if tokens[0] in SCRIPT_RUNNERS else 2]
    if len(kept) == 3 and kept[2].startswith("-"):
        kept = kept[:2]
    return "Bash:" + " ".join(kept)


def _is_search(step: _Step) -> bool:
    if step.name in SEARCH_TOOLS:
        return True
    if step.name == "Bash":
        command = step.input.get("command")
        tokens = command.split() if isinstance(command, str) else []
        return bool(tokens) and tokens[0] in SEARCH_COMMANDS
    return False


def _describe(step: _Step) -> str:
    target = (step.input.get("command") or step.input.get("pattern") or step.input.get("file_path")
              or step.input.get("path") or "")
    return f"{step.name} {target}".strip()


def _starts_turn(record: Record) -> bool:
    return any(not text.lstrip().startswith("<") for text in person_texts(record))


# --- long searches ----------------------------------------------------------


def detect_long_searches(loaded: LoadedSession, threshold: int = 8) -> list[Moment]:
    """Turns where the agent ran `threshold` or more searches before its first edit.

    A turn is the span between two genuine person messages. A turn with no edit is not reported,
    and neither is a subagent file (it has no turns, and searching is its job).
    """
    if loaded.file.is_subagent:
        return []
    turns: list[list[Record]] = [[]]
    for record in loaded.records:
        if _starts_turn(record):
            turns.append([])
        turns[-1].append(record)

    file = relative_file(loaded.file)
    moments: list[Moment] = []
    for turn in turns:
        steps = _steps(turn)
        first_edit = next((i for i, step in enumerate(steps) if step.name in EDIT_TOOLS), None)
        if first_edit is None:
            continue
        searches = [step for step in steps[:first_edit] if _is_search(step)]
        if len(searches) < threshold:
            continue
        examples = " | ".join(_describe(step) for step in searches[:LONG_SEARCH_EXAMPLES])
        moments.append(Moment("long_search", loaded.file.session_id, file, searches[0].line,
                              searches[0].timestamp, make_excerpt(examples),
                              {"count": len(searches), "first_edit_line": steps[first_edit].line}))
    return moments


# --- repeated recipes -------------------------------------------------------


def _session_start(loaded: LoadedSession) -> datetime:
    stamps = [t for t in (parse_ts(r.data.get("timestamp")) for r in loaded.records) if t is not None]
    return min(stamps) if stamps else datetime.max.replace(tzinfo=timezone.utc)


def _contains(longer: tuple, shorter: tuple) -> bool:
    n = len(shorter)
    return any(longer[i:i + n] == shorter for i in range(len(longer) - n + 1))


def detect_repeated_recipes(sessions: list[LoadedSession], min_len: int = 3, max_len: int = 6,
                            min_sessions: int = 2) -> list[Moment]:
    """Runs of consecutive tool calls that appear in at least `min_sessions` different main sessions.

    Consecutive identical steps collapse to one first. Only maximal runs are reported: a run is
    dropped when a longer reported run contains it and has the same session set. A run made only of
    bare tool names (Read, Edit, ...) says nothing about a recipe and is never reported.
    """
    mains = sorted((s for s in sessions if not s.file.is_subagent),
                   key=lambda s: (_session_start(s), s.file.session_id))
    collapsed: dict[str, list[tuple[str, _Step]]] = {}
    for loaded in mains:
        run: list[tuple[str, _Step]] = []
        for step in _steps(loaded.records):
            sig = step_signature(step.name, step.input)
            if not run or run[-1][0] != sig:
                run.append((sig, step))
        collapsed[loaded.file.session_id] = run
    order = [s.file.session_id for s in mains]  # earliest session first
    by_id = {s.file.session_id: s for s in mains}

    reported: list[tuple[tuple, frozenset]] = []
    moments: list[Moment] = []
    for n in range(max_len, min_len - 1, -1):
        found: dict[tuple, dict[str, int]] = {}
        for sid in order:
            sigs = [sig for sig, _ in collapsed[sid]]
            for i in range(len(sigs) - n + 1):
                found.setdefault(tuple(sigs[i:i + n]), {}).setdefault(sid, i)
        for gram, where in found.items():
            if len(where) < min_sessions or not any(":" in sig for sig in gram):
                continue
            members = frozenset(where)
            if any(members == other and _contains(longer, gram) for longer, other in reported):
                continue
            reported.append((gram, members))
            hits = [(sid, collapsed[sid][where[sid]][1]) for sid in order if sid in where]
            first_sid, first_step = hits[0]
            moments.append(Moment(
                "repeated_recipe", first_sid, relative_file(by_id[first_sid].file), first_step.line,
                first_step.timestamp, make_excerpt(" → ".join(gram)),
                {"steps": list(gram),
                 "sessions": [{"session_id": sid, "file": relative_file(by_id[sid].file), "line": step.line}
                              for sid, step in hits]}))
    rank = {sid: i for i, sid in enumerate(order)}
    moments.sort(key=lambda m: (rank[m.session_id], m.line, -len(m.detail["steps"])))
    return moments
