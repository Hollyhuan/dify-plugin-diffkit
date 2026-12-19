from __future__ import annotations

from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from diffkit_core.similarity import compute_similarity


class TextSimilarityTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        granularity = tool_parameters.get("granularity") or "character"
        result = compute_similarity(
            tool_parameters.get("text_a") or "",
            tool_parameters.get("text_b") or "",
            granularity=granularity,
            ignore_case=bool(tool_parameters.get("ignore_case", False)),
            ignore_whitespace=bool(tool_parameters.get("ignore_whitespace", False)),
        )
        yield self.create_text_message(result["formatted"])
        yield self.create_json_message({k: v for k, v in result.items() if k != "formatted"})
