from __future__ import annotations

from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from diffkit_core.json_diff import compute_json_diff, parse_ignore_paths
from diffkit_core.json_patch import load_bounded_json


class JsonDiffTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        original = load_bounded_json(tool_parameters.get("original_json"), "original_json")
        modified = load_bounded_json(tool_parameters.get("modified_json"), "modified_json")
        ignore_paths = parse_ignore_paths(tool_parameters.get("ignore_paths"))
        output_format = tool_parameters.get("output_format") or "patch"

        result = compute_json_diff(
            original,
            modified,
            ignore_paths=ignore_paths,
            output_format=output_format,
        )
        yield self.create_text_message(result["formatted"])
        yield self.create_json_message({k: v for k, v in result.items() if k != "formatted"})
