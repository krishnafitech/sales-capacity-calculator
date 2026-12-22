"""Month helpers. A month is held as an integer count: year * 12 + (month - 1)."""
from __future__ import annotations

import re

_PAT = re.compile(r"^(\d{4})-(\d{2})$")


def parse_month(text: str) -> int:
    m = _PAT.match(text.strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ValueError(f"month must be YYYY-MM, got '{text}'")
    return int(m.group(1)) * 12 + int(m.group(2)) - 1


def fmt_month(n: int) -> str:
    return f"{n // 12:04d}-{n % 12 + 1:02d}"
