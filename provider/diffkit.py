from __future__ import annotations

from typing import Any

from dify_plugin import ToolProvider


class DiffkitProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        return None
