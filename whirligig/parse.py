"""Turning pasted text into entries."""
from __future__ import annotations

import re

MAX_WEIGHT = 99
_BULLET = re.compile(r"^\s*(?:[-*•–]\s+|\[[ xX]?\]\s*|\d{1,3}[.)]\s+)+")
_AFTER = re.compile(r"^(.*?\S)\s*(?:\s[x×*]\s?|[|\t:=]\s*|,\s*)(\d{1,4})$")
_BEFORE = re.compile(r"^(\d{1,3})\s?[x×]\s+(\S.*)$")


def parse_line(line: str) -> "tuple[str, int] | None":
    s = _BULLET.sub("", line).strip()
    if not s:
        return None
    m = _AFTER.match(s)
    if m:
        return m[1].strip(), max(1, min(MAX_WEIGHT, int(m[2])))
    m = _BEFORE.match(s)
    if m:
        return m[2].strip(), max(1, min(MAX_WEIGHT, int(m[1])))
    return s, 1


def parse_list(text: str) -> list:
    """[(name, weight)].  One per line, or commas when it's all on one line."""
    lines = [x for x in text.splitlines() if x.strip()]
    if len(lines) == 1 and "," in lines[0]:
        bits = lines[0].split(",")
        if len(bits) > 2 or not bits[1].strip().isdigit():      # "Pizza, 3" is one entry with a weight
            lines = bits
    return [e for e in map(parse_line, lines) if e]
