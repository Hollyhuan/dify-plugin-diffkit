from __future__ import annotations

import difflib
import re
from typing import Any

from diffkit_core.text_diff import validate_text

TOKEN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]|[a-zA-Z0-9_]+|[^\s]", re.UNICODE)
MAX_EXACT_DP_CELLS = 1_000_000


def _tokenize(text: str, granularity: str) -> list[str]:
    if granularity == "line":
        return text.splitlines()
    if granularity == "word":
        return TOKEN_RE.findall(text)
    return list(text)


def _levenshtein(a: list[str], b: list[str]) -> int | None:
    if len(a) * len(b) > MAX_EXACT_DP_CELLS:
        return None
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, item_a in enumerate(a, start=1):
        current = [i]
        for j, item_b in enumerate(b, start=1):
            cost = 0 if item_a == item_b else 1
            current.append(min(current[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1]


def compute_similarity(
    text_a: str,
    text_b: str,
    *,
    granularity: str = "character",
    ignore_case: bool = False,
    ignore_whitespace: bool = False,
) -> dict[str, Any]:
    a = validate_text(text_a, "text_a").replace("\r\n", "\n")
    b = validate_text(text_b, "text_b").replace("\r\n", "\n")

    if ignore_whitespace:
        a = re.sub(r"\s+", " ", a).strip()
        b = re.sub(r"\s+", " ", b).strip()
    if ignore_case:
        a = a.casefold()
        b = b.casefold()

    units_a = _tokenize(a, granularity)
    units_b = _tokenize(b, granularity)

    matcher = difflib.SequenceMatcher(
        None,
        units_a,
        units_b,
        autojunk=max(len(units_a), len(units_b)) > 5_000,
    )
    ratio = round(matcher.ratio(), 6)
    matching = sum(block.size for block in matcher.get_matching_blocks())

    inserted = deleted = replaced = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "insert":
            inserted += j2 - j1
        elif tag == "delete":
            deleted += i2 - i1
        elif tag == "replace":
            replaced += max(i2 - i1, j2 - j1)

    distance = _levenshtein(units_a, units_b)
    max_len = max(len(units_a), len(units_b))
    normalized_distance = round(distance / max_len, 6) if distance is not None and max_len else (0.0 if distance == 0 else None)

    return {
        "identical": units_a == units_b,
        "similarity": ratio,
        "granularity": granularity,
        "units_a": len(units_a),
        "units_b": len(units_b),
        "matching_units": matching,
        "inserted": inserted,
        "deleted": deleted,
        "replaced": replaced,
        "levenshtein_distance": distance,
        "normalized_levenshtein_distance": normalized_distance,
        "formatted": (
            f"Similarity ({granularity}): {ratio:.2%}"
            + (
                f" | Levenshtein distance: {distance} | +{inserted} / -{deleted} / ~{replaced} {granularity}(s)"
                if distance is not None
                else f" | +{inserted} / -{deleted} / ~{replaced} {granularity}(s)"
            )
        ),
    }
