"""Secret masking for anything derived from a session log before it is written to disk.

Pattern list as specified for project-retro (Task 2). `moments.py` re-exports `mask_secrets`.
"""
from __future__ import annotations

import re

REDACTED = "[REDACTED]"

_NOT_ALNUM_BEFORE = r"(?<![A-Za-z0-9])"

# Whole-match secrets: the entire match is replaced.
_WHOLE = [
    re.compile(r"Bearer\s+\S+"),
    re.compile(_NOT_ALNUM_BEFORE + r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(_NOT_ALNUM_BEFORE + r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(_NOT_ALNUM_BEFORE + r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(_NOT_ALNUM_BEFORE + r"AKIA[0-9A-Z]{16}"),
]

# `key = value` style: keep the key name and separator, mask the value.
_KEYED = re.compile(
    r"(" + _NOT_ALNUM_BEFORE + r"(?:api[_-]?key|token|secret|password)(?![A-Za-z0-9])[\"']?\s*[:=]\s*)\S+",
    re.IGNORECASE,
)


def mask_secrets(text: str) -> str:
    for pattern in _WHOLE:
        text = pattern.sub(REDACTED, text)
    return _KEYED.sub(lambda m: m.group(1) + REDACTED, text)
