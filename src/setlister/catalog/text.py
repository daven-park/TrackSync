from __future__ import annotations

import re
import unicodedata

_NON_TEXT = re.compile(
    r"[^a-z0-9\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]"
)


def norm(value: str) -> str:
    return _NON_TEXT.sub("", unicodedata.normalize("NFKC", value).lower())


def _tail_start(value: str) -> int | None:
    if not value or value[-1] not in ")]":
        return None
    closing = value[-1]
    opening = "(" if closing == ")" else "["
    depth = 0
    for index in range(len(value) - 1, -1, -1):
        if value[index] == closing:
            depth += 1
        elif value[index] == opening:
            depth -= 1
            if depth == 0:
                return index
    return None


def core_title(value: str) -> str:
    value = value.strip()
    while True:
        start = _tail_start(value)
        if start is not None and (value[start] == "[" or re.match(r"\(feat\.?\s", value[start:], re.I)):
            value = value[:start].rstrip()
        elif " - " in value:
            value = value.rsplit(" - ", 1)[0].rstrip()
        else:
            return norm(value)


def same_artist(a: str, b: str) -> bool:
    left, right = norm(a), norm(b)
    return bool(left and right and (left in right or right in left))
