from __future__ import annotations

import copy
import difflib
import json
from typing import Any


MAX_INPUT_CHARS = 500_000


class JsonPatchError(ValueError):
    """Raised when a JSON Pointer or JSON Patch operation is invalid."""


def load_bounded_json(raw: Any, field_name: str) -> Any:
    if isinstance(raw, str) and len(raw) > MAX_INPUT_CHARS:
        raise ValueError(f"{field_name} exceeds the {MAX_INPUT_CHARS:,} character limit.")
    return parse_json_value(raw, field_name)


def parse_json_value(raw: Any, field_name: str) -> Any:
    if isinstance(raw, (dict, list, int, float, bool)) or raw is None:
        return copy.deepcopy(raw)
    if not isinstance(raw, str):
        return copy.deepcopy(raw)
    text = raw.strip()
    if not text:
        raise ValueError(f"{field_name} is empty; provide a valid JSON value.")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{field_name} is not valid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}."
        ) from exc


def escape_pointer_segment(segment: str) -> str:
    return segment.replace("~", "~0").replace("/", "~1")


def split_pointer(pointer: str) -> list[str]:
    if pointer == "":
        return []
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise JsonPatchError(f"Invalid JSON Pointer {pointer!r}: must be empty or start with '/'.")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def _resolve_index(segment: str, length: int, *, allow_end: bool) -> int:
    if segment == "-":
        if allow_end:
            return length
        raise JsonPatchError("'-' is only valid for 'add' operations on arrays.")
    if not segment.isdigit() or (len(segment) > 1 and segment.startswith("0")):
        raise JsonPatchError(f"Invalid array index {segment!r}.")
    index = int(segment)
    limit = length if allow_end else length - 1
    if index > limit or index < 0:
        raise JsonPatchError(f"Array index {index} is out of bounds (length {length}).")
    return index


def get_pointer(document: Any, pointer: str) -> Any:
    current = document
    for segment in split_pointer(pointer):
        if isinstance(current, dict):
            if segment not in current:
                raise JsonPatchError(f"Path {pointer!r} does not exist (missing key {segment!r}).")
            current = current[segment]
        elif isinstance(current, list):
            index = _resolve_index(segment, len(current), allow_end=False)
            current = current[index]
        else:
            raise JsonPatchError(f"Cannot traverse into scalar value at segment {segment!r} of {pointer!r}.")
    return current


def _get_parent(document: Any, pointer: str) -> tuple[Any, str]:
    segments = split_pointer(pointer)
    if not segments:
        raise JsonPatchError("Operation targets the document root.")
    parent = document
    for segment in segments[:-1]:
        if isinstance(parent, dict):
            if segment not in parent:
                raise JsonPatchError(f"Parent path of {pointer!r} does not exist (missing key {segment!r}).")
            parent = parent[segment]
        elif isinstance(parent, list):
            parent = parent[_resolve_index(segment, len(parent), allow_end=False)]
        else:
            raise JsonPatchError(f"Cannot traverse into scalar value at segment {segment!r} of {pointer!r}.")
    return parent, segments[-1]


def _add(document: Any, pointer: str, value: Any) -> Any:
    if pointer == "":
        return copy.deepcopy(value)
    parent, segment = _get_parent(document, pointer)
    if isinstance(parent, dict):
        parent[segment] = copy.deepcopy(value)
    elif isinstance(parent, list):
        index = _resolve_index(segment, len(parent), allow_end=True)
        parent.insert(index, copy.deepcopy(value))
    else:
        raise JsonPatchError(f"Cannot add at {pointer!r}: parent is not an object or array.")
    return document


def _remove(document: Any, pointer: str) -> Any:
    if pointer == "":
        raise JsonPatchError("Removing the entire document root is not supported; use 'replace'.")
    parent, segment = _get_parent(document, pointer)
    if isinstance(parent, dict):
        if segment not in parent:
            raise JsonPatchError(f"Cannot remove {pointer!r}: key {segment!r} does not exist.")
        del parent[segment]
    elif isinstance(parent, list):
        index = _resolve_index(segment, len(parent), allow_end=False)
        parent.pop(index)
    else:
        raise JsonPatchError(f"Cannot remove at {pointer!r}: parent is not an object or array.")
    return document


def _replace(document: Any, pointer: str, value: Any) -> Any:
    if pointer == "":
        return copy.deepcopy(value)
    parent, segment = _get_parent(document, pointer)
    if isinstance(parent, dict):
        if segment not in parent:
            raise JsonPatchError(f"Cannot replace {pointer!r}: key {segment!r} does not exist.")
        parent[segment] = copy.deepcopy(value)
    elif isinstance(parent, list):
        index = _resolve_index(segment, len(parent), allow_end=False)
        parent[index] = copy.deepcopy(value)
    else:
        raise JsonPatchError(f"Cannot replace at {pointer!r}: parent is not an object or array.")
    return document


def apply_patch(document: Any, patch: Any) -> Any:
    if not isinstance(patch, list):
        raise JsonPatchError("JSON Patch must be a JSON array of operation objects.")

    result = copy.deepcopy(document)
    for index, op in enumerate(patch):
        try:
            if not isinstance(op, dict):
                raise JsonPatchError("Each patch operation must be an object.")
            action = op.get("op")
            path = op.get("path")
            if not isinstance(path, str):
                raise JsonPatchError("Operation 'path' must be a string.")

            if action == "add":
                if "value" not in op:
                    raise JsonPatchError("'add' requires a 'value' field.")
                result = _add(result, path, op["value"])
            elif action == "remove":
                result = _remove(result, path)
            elif action == "replace":
                if "value" not in op:
                    raise JsonPatchError("'replace' requires a 'value' field.")
                result = _replace(result, path, op["value"])
            elif action == "move":
                from_path = op.get("from")
                if not isinstance(from_path, str):
                    raise JsonPatchError("'move' requires a string 'from' field.")
                if path.startswith(from_path + "/"):
                    raise JsonPatchError("Cannot 'move' a location into one of its own children.")
                value = get_pointer(result, from_path)
                result = _remove(result, from_path)
                result = _add(result, path, value)
            elif action == "copy":
                from_path = op.get("from")
                if not isinstance(from_path, str):
                    raise JsonPatchError("'copy' requires a string 'from' field.")
                value = get_pointer(result, from_path)
                result = _add(result, path, value)
            elif action == "test":
                if "value" not in op:
                    raise JsonPatchError("'test' requires a 'value' field.")
                actual = get_pointer(result, path)
                if not _values_equal(actual, op["value"]):
                    raise JsonPatchError(f"'test' failed at {path!r}: value does not match.")
            else:
                raise JsonPatchError(f"Unsupported operation {action!r}.")
        except JsonPatchError as exc:
            raise JsonPatchError(f"Patch operation #{index} failed: {exc}") from exc
    return result


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _values_equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def make_patch(before: Any, after: Any, _path: str = "", _depth: int = 0) -> list[dict[str, Any]]:
    if _depth > 64:
        if not _values_equal(before, after):
            return [{"op": "replace", "path": _path, "value": copy.deepcopy(after)}]
        return []

    if _values_equal(before, after):
        return []

    if isinstance(before, dict) and isinstance(after, dict):
        ops: list[dict[str, Any]] = []
        for key in sorted(before.keys() - after.keys()):
            ops.append({"op": "remove", "path": f"{_path}/{escape_pointer_segment(key)}"})
        for key in sorted(after.keys() - before.keys()):
            ops.append(
                {
                    "op": "add",
                    "path": f"{_path}/{escape_pointer_segment(key)}",
                    "value": copy.deepcopy(after[key]),
                }
            )
        for key in sorted(before.keys() & after.keys()):
            ops.extend(make_patch(before[key], after[key], f"{_path}/{escape_pointer_segment(key)}", _depth + 1))
        return ops

    if isinstance(before, list) and isinstance(after, list) and len(before) <= 2_000 and len(after) <= 2_000:
        matcher = difflib.SequenceMatcher(
            None,
            [_canonical(item) for item in before],
            [_canonical(item) for item in after],
            autojunk=False,
        )
        ops = []
        for tag, i1, i2, j1, j2 in reversed(matcher.get_opcodes()):
            if tag == "equal":
                continue
            if tag == "replace":
                del_len = i2 - i1
                ins_len = j2 - j1
                paired = min(del_len, ins_len)
                if del_len > paired:
                    for idx in reversed(range(i1 + paired, i2)):
                        ops.append({"op": "remove", "path": f"{_path}/{idx}"})
                for offset in reversed(range(paired)):
                    idx = i1 + offset
                    ops.extend(make_patch(before[idx], after[j1 + offset], f"{_path}/{idx}", _depth + 1))
                if ins_len > paired:
                    for idx in reversed(range(j1 + paired, j2)):
                        ops.append({"op": "add", "path": f"{_path}/{i1 + paired}", "value": copy.deepcopy(after[idx])})
            elif tag == "delete":
                for idx in reversed(range(i1, i2)):
                    ops.append({"op": "remove", "path": f"{_path}/{idx}"})
            elif tag == "insert":
                for idx in reversed(range(j1, j2)):
                    ops.append({"op": "add", "path": f"{_path}/{i1}", "value": copy.deepcopy(after[idx])})
        return ops

    return [{"op": "replace", "path": _path, "value": copy.deepcopy(after)}]
