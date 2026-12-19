from __future__ import annotations

from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from diffkit_core.text_diff import compute_text_diff, validate_text


class TextDiffTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        original = validate_text(tool_parameters.get("original"), "original")
        modified = validate_text(tool_parameters.get("modified"), "modified")
        output_format = tool_parameters.get("output_format") or "unified"
        context_raw = tool_parameters.get("context_lines")
        context_lines = int(context_raw) if context_raw is not None and str(context_raw) != "" else 3
        ignore_whitespace = bool(tool_parameters.get("ignore_whitespace", False))
        from_label = str(tool_parameters.get("from_label") or "original")[:120]
        to_label = str(tool_parameters.get("to_label") or "modified")[:120]

        result = compute_text_diff(
            original,
            modified,
            output_format=output_format,
            context_lines=context_lines,
            ignore_whitespace=ignore_whitespace,
            from_label=from_label,
            to_label=to_label,
        )
        summary = result["formatted"]
        if not summary:
            summary = "No differences found. The two texts are identical."
        yield self.create_text_message(summary)
        yield self.create_json_message({k: v for k, v in result.items() if k != "formatted"})
