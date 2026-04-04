"""
Dum Mode Parser

Parses JSON output from Dum mode model.
"""

import json
import re
from typing import Any, cast


class DumOutputParser:
    """Parse JSON output from Dum mode model."""

    def parse(self, text: str) -> dict[str, Any] | None:
        """Extract JSON from model output."""
        if not text:
            return None

        text = text.strip()

        try:
            return cast(dict[str, Any], json.loads(text))
        except json.JSONDecodeError:
            pass

        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if match:
            try:
                return cast(dict[str, Any], json.loads(match.group(1)))
            except json.JSONDecodeError:
                pass

        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return cast(dict[str, Any], json.loads(match.group(0)))
            except json.JSONDecodeError:
                pass

        return None

    def validate(self, data: dict[str, Any]) -> tuple[bool, str | None]:
        """Validate parsed action has required fields."""
        if "action" not in data:
            return False, "Missing 'action' field"

        action = data["action"]
        valid_actions = {"dm", "post", "reply"}

        if action not in valid_actions:
            return False, f"Invalid action '{action}'. Must be one of: {valid_actions}"

        if action == "dm":
            if "message" not in data:
                return False, "dm requires 'message'"
        elif action == "post":
            if "content" not in data:
                return False, "post requires 'content'"

        return True, None
