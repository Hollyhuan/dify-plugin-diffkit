from __future__ import annotations

import difflib
import json
from typing import Any

from diffkit_core.json_patch import JsonPatchError, get_pointer, make_patch, split_pointer


def parse_ignore_paths(raw: str | None) -> list[list[str]]:
    if not raw or not raw.strip():
        return []
    paths: list[list[str]] = []
    for line in raw.replace(",", "\n").splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if candidate == "/":
            paths.append([""])
            continue
        if not candidate.startswith("/"):
            candidate = "/" + candidate.lstrip(".")
        try:
            paths.append(split_pointer(candidate))
        except JsonPatchError as exc:
            raise ValueError(f"Invalid ignore path {line.strip()!r}: {exc}") from exc
    return paths


def _strip_ignored(value: Any, patterns: list[list[str]], prefix: tuple[str, ...] = ()) -> Any:
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            current = prefix + (key,)
            if any(pattern == list(current) for pattern in patterns):
                continue
            result[key] = _strip_ignored(item, patterns, current)
        return result
    if isinstance(value, list):
        result_list = []
        for index, item in enumerate(value):
            current = prefix + (str(index),)
            if any(pattern == list(current) for pattern in patterns):
                continue
            result_list.append(_strip_ignored(item, patterns, current))
        return result_list
    return value


def _read_before_value(document: Any, path: str) -> Any:
    try:
        return get_pointer(document, path)
    except JsonPatchError:
        return None


def _summarize(value: Any, limit: int = 80) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text


def compute_json_diff(
    original: Any,
    modified: Any,
    *,
    ignore_paths: list[list[str]] | None = None,
    output_format: str = "patch",
) -> dict[str, Any]:
    patterns = ignore_paths or []
    clean_a = _strip_ignored(original, patterns) if patterns else original
    clean_b = _strip_ignored(modified, patterns) if patterns else modified

    patch = make_patch(clean_a, clean_b)
    identical = len(patch) == 0

    changes: list[dict[str, Any]] = []
    for op in patch:
        pointer = op["path"] or "/"
        action = op["op"]
        before_val = _read_before_value(clean_a, op["path"]) if action in ("replace", "remove") else None
        after_val = op.get("value") if action in ("replace", "add") else None
        changes.append(
            {
                "path": pointer,
                "op": action,
                "before": before_val,
                "after": after_val,
            }
        )

    text_a = json.dumps(clean_a, ensure_ascii=False, sort_keys=True, indent=2)
    text_b = json.dumps(clean_b, ensure_ascii=False, sort_keys=True, indent=2)
    similarity = 1.0 if identical else round(
        difflib.SequenceMatcher(None, text_a.splitlines(), text_b.splitlines()).ratio(), 6
    )

    added = sum(1 for c in changes if c["op"] == "add")
    removed = sum(1 for c in changes if c["op"] == "remove")
    replaced = sum(1 for c in changes if c["op"] == "replace")

    if output_format == "markdown":
        if identical:
            formatted = "No differences found. The two JSON documents are identical."
        else:
            lines = [
                f"**{len(changes)} change(s)** (+{added} added, -{removed} removed, ~{replaced} replaced)\n",
                "| Path | Operation | Before | After |",
                "| --- | --- | --- | --- |",
            ]
            for change in changes[:200]:
                path_cell = f"`{change['path']}`"
                before_cell = _summarize(change["before"]) if change["op"] != "add" else "-"
                after_cell = _summarize(change["after"]) if change["op"] != "remove" else "-"
                lines.append(
                    f"| {path_cell} | {change['op']} | `{before_cell}` | `{after_cell}` |"
                )
            if len(changes) > 200:
                lines.append(f"\n_Only the first 200 of {len(changes)} changes are shown in this table._")
            formatted = "\n".join(lines)
    elif output_format == "tree":
        if identical:
            formatted = "No differences found."
        else:
            lines = []
            for change in changes[:500]:
                if change["op"] == "add":
                    lines.append(f"+ {change['path']}: {_summarize(change['after'], 120)}")
                elif change["op"] == "remove":
                    lines.append(f"- {change['path']}: was {_summarize(change['before'], 120)}")
                else:
                    lines.append(
                        f"~ {change['path']}: {_summarize(change['before'], 60)} -> {_summarize(change['after'], 60)}"
                    )
            formatted = "\n".join(lines)
    else:
        formatted = json.dumps(patch, ensure_ascii=False, indent=2)

    return {
        "identical": identical,
        "similarity": similarity,
        "change_count": len(changes),
        "added": added,
        "removed": removed,
        "replaced": replaced,
        "patch": patch,
        "changes": changes[:500],
        "formatted": formatted,
    }
