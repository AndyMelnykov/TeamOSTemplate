"""Turn one headless run's stream-json output into the protocol's metrics."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import PureWindowsPath, PurePath


@dataclass
class RunMetrics:
    files_read: list[str] = field(default_factory=list)
    tool_calls: dict[str, int] = field(default_factory=dict)
    context_tokens: int = 0   # input + cache write + cache read, summed over turns
    output_tokens: int = 0
    cost_usd: float = 0.0
    duration_ms: int = 0
    turns: int = 0
    answer: str = ""
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _relative(file_path: str, root: str) -> str:
    path, base = PureWindowsPath(file_path), PureWindowsPath(root)
    if str(path).lower().startswith(str(base).lower().rstrip("\\") + "\\"):
        return PurePath(*path.parts[len(base.parts):]).as_posix()
    return path.as_posix()


_PATH = re.compile(r"[\w.\-]+(?:/[\w.\-]+)*(?:\.(?:md|ya?ml|sql|csv|py|json)|/)")


def cited_paths(answer: str) -> list[str]:
    """Paths in the answer's final "Sources:" section, in order, without duplicates."""
    parts = re.split(r"(?im)^\W*sources\W*:?\W*$|sources:", answer)
    if len(parts) < 2:
        return []
    seen = []
    for match in _PATH.findall(parts[-1].replace("\\", "/")):
        path = match.removeprefix("./")
        if path not in seen:
            seen.append(path)
    return seen


def missing_citations(cited: list[str], manifest: set[str]) -> list[str]:
    """Cited paths that match no file (or folder) in the condition's copy."""
    missing = []
    for path in cited:
        p = path.rstrip("/")
        if p in manifest or any(f.startswith(p + "/") or f.endswith("/" + p) for f in manifest):
            continue
        missing.append(path)
    return missing


def parse_stream(lines, root: str) -> RunMetrics:
    run = RunMetrics()
    reads, calls, result = set(), Counter(), None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                calls[block["name"]] += 1
                if block["name"] == "Read" and "file_path" in block.get("input", {}):
                    reads.add(_relative(block["input"]["file_path"], root))
        elif event.get("type") == "result":
            result = event
    run.files_read = sorted(reads)
    run.tool_calls = dict(calls)
    if result is None:
        run.error = "no result event"
        return run
    usage = result.get("usage") or {}
    run.context_tokens = sum(usage.get(k, 0) for k in
                             ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    run.output_tokens = usage.get("output_tokens", 0)
    run.cost_usd = result.get("total_cost_usd", 0.0)
    run.duration_ms = result.get("duration_ms", 0)
    run.turns = result.get("num_turns", 0)
    run.answer = result.get("result", "") or ""
    if result.get("is_error") or result.get("subtype") != "success":
        run.error = result.get("subtype") or "error"
    return run
