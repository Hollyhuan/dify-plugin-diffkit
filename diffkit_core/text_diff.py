from __future__ import annotations

import difflib
from typing import Any

MAX_INPUT_CHARS = 500_000
MAX_OUTPUT_CHARS = 200_000


def validate_text(value: Any, field_name: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    if len(value) > MAX_INPUT_CHARS:
        raise ValueError(
            f"{field_name} exceeds the {MAX_INPUT_CHARS:,} character limit "
            f"(got {len(value):,})."
        )
    return value


def _split_lines(text: str, ignore_whitespace: bool) -> tuple[list[str], list[str]]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = normalized.splitlines(keepends=True)
    if not raw_lines and normalized == "":
        return [], []
    if ignore_whitespace:
        cmp_lines = [line.rstrip(" \t\r\n") + "\n" for line in raw_lines]
    else:
        cmp_lines = raw_lines
    return raw_lines, cmp_lines


def _truncate(text: str) -> tuple[str, bool]:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text, False
    return (
        text[:MAX_OUTPUT_CHARS]
        + f"\n... [truncated at {MAX_OUTPUT_CHARS:,} characters; use the JSON line statistics for exact counts]\n",
        True,
    )


def compute_text_diff(
    original: str,
    modified: str,
    *,
    output_format: str = "unified",
    context_lines: int = 3,
    ignore_whitespace: bool = False,
    from_label: str = "original",
    to_label: str = "modified",
) -> dict[str, Any]:
    raw_a, cmp_a = _split_lines(original, ignore_whitespace)
    raw_b, cmp_b = _split_lines(modified, ignore_whitespace)

    context_lines = max(0, min(int(context_lines), 20))
    matcher = difflib.SequenceMatcher(None, cmp_a, cmp_b, autojunk=max(len(cmp_a), len(cmp_b)) < 10_000)
    opcodes = matcher.get_opcodes()

    added_lines = 0
    removed_lines = 0
    unchanged_lines = 0
    changes: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            unchanged_lines += i2 - i1
            continue
        removed_lines += i2 - i1
        added_lines += j2 - j1
        if len(changes) < 500:
            changes.append(
                {
                    "op": tag,
                    "original_start": i1 + 1,
                    "original_end": i2,
                    "modified_start": j1 + 1,
                    "modified_end": j2,
                    "original_text": "".join(raw_a[i1:i2]),
                    "modified_text": "".join(raw_b[j1:j2]),
                }
            )

    unified_lines = list(
        difflib.unified_diff(
            raw_a,
            raw_b,
            fromfile=from_label or "original",
            tofile=to_label or "modified",
            n=context_lines,
        )
    )
    unified_text = "".join(unified_lines)
    if unified_text and not unified_text.endswith("\n"):
        unified_text += "\n"

    if len(original) + len(modified) <= 100_000:
        char_a = original.replace("\r\n", "\n")
        char_b = modified.replace("\r\n", "\n")
        if ignore_whitespace:
            char_a = "\n".join(line.rstrip(" \t") for line in char_a.split("\n"))
            char_b = "\n".join(line.rstrip(" \t") for line in char_b.split("\n"))
        similarity = round(difflib.SequenceMatcher(None, char_a, char_b).ratio(), 6)
    else:
        similarity = round(matcher.ratio(), 6)

    identical = cmp_a == cmp_b
    hunk_count = sum(1 for line in unified_lines if line.startswith("@@"))

    truncated = False
    if output_format == "markdown":
        if identical:
            formatted = "No differences found. The two texts are identical."
        else:
            lang = "diff"
            body, truncated = _truncate(unified_text)
            formatted = (
                f"**Similarity:** {similarity:.2%} | "
                f"**+{added_lines} / -{removed_lines} lines** | "
                f"**{hunk_count} hunk(s)**\n\n"
                f"```{lang}\n{body}```\n"
            )
    elif output_format == "html":
        html_diff = difflib.HtmlDiff(wrapcolumn=80)
        formatted = html_diff.make_table(
            raw_a,
            raw_b,
            fromdesc=from_label or "original",
            todesc=to_label or "modified",
            context=context_lines > 0,
            numlines=context_lines,
        )
        formatted, truncated = _truncate(formatted)
    elif output_format == "ndiff":
        formatted, truncated = _truncate("".join(difflib.ndiff(raw_a, raw_b)))
    else:
        if identical and not unified_text:
            formatted = ""
        else:
            formatted, truncated = _truncate(unified_text)

    diff_out, diff_truncated = _truncate(unified_text)
    truncated = truncated or diff_truncated

    return {
        "identical": identical,
        "similarity": similarity,
        "added_lines": added_lines,
        "removed_lines": removed_lines,
        "unchanged_lines": unchanged_lines,
        "hunks": hunk_count,
        "diff": diff_out,
        "changes": changes,
        "changes_truncated": len(changes) >= 500 or truncated,
        "formatted": formatted,
    }
