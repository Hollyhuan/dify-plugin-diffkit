from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from diffkit_core.json_patch import apply_patch, load_bounded_json


class JsonPatchTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        document = load_bounded_json(tool_parameters.get("target_json"), "target_json")
        patch = load_bounded_json(tool_parameters.get("patch"), "patch")

        patched = apply_patch(document, patch)
        result_text = json.dumps(patched, ensure_ascii=False, indent=2)
        if len(result_text) > 200_000:
            raise ValueError("Patched JSON result exceeds the 200,000 character output limit.")

        yield self.create_text_message(result_text)
        yield self.create_json_message(
            {
                "result": patched,
                "result_json": result_text,
                "operations_applied": len(patch),
            }
        )
