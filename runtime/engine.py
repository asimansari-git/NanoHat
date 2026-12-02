import json
import re
from typing import Any, Dict, List, Optional, Tuple

from runtime.client import OllamaClient
from runtime.functions import REGISTRY
from runtime.prompts import get_system_prompt
from runtime.tools import ALL_TOOLS

ARG_ALIASES = {
    "system_health": {"type": "metric", "target": "metric"},
    "service_status": {"service": "service_name", "unit": "service_name", "name": "service_name"},
    "restart_service": {"service": "service_name", "unit": "service_name", "name": "service_name"},
    "toggle_wifi": {"action": "state"},
    "toggle_bluetooth": {"action": "state"},
    "disk_usage": {"directory": "path", "folder": "path", "mount": "path"},
}

DEFAULT_ARG_FALLBACKS = {
    "system_health": {"metric": "all"},
    "power_profile": {"action": "get"},
    "toggle_wifi": {"state": "status"},
    "toggle_bluetooth": {"state": "status"},
    "disk_usage": {"path": "/"},
    "desktop_appearance": {"setting": "theme", "value": "status"},
    "audio_control": {"action": "status"},
}


def strip_think_tags(content: str) -> str:
    return re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()


def parse_tool_args(raw_args: Any) -> Dict[str, Any]:
    if isinstance(raw_args, str):
        try:
            raw_args = json.loads(raw_args)
        except Exception:
            return {}
    return raw_args if isinstance(raw_args, dict) else {}


def _parse_tool_call_json(raw_json: str) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(raw_json)
    except Exception:
        return None
    if not isinstance(data, dict) or "name" not in data:
        return None
    raw_args = data.get("arguments", data.get("parameters", {}))
    return {
        "function": {
            "name": data["name"],
            "arguments": parse_tool_args(raw_args),
        }
    }


class AgentEngine:
    def __init__(self, client: OllamaClient, verbose: bool = False):
        self.client = client
        self.verbose = verbose

    def _log(self, prefix: str, message: str) -> None:
        if self.verbose:
            print(f"[\033[94m{prefix}\033[0m] {message}")

    def normalize_call(self, tool_name: str, args: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """Normalize parameter aliases and apply default fallbacks for omitted arguments.

        Args:
            tool_name: Target tool identifier.
            args: Raw argument dictionary from the model.

        Returns:
            Tuple of `(tool_name, normalized_args)`.
        """
        if not isinstance(args, dict):
            args = {}

        aliases = ARG_ALIASES.get(tool_name, {})
        normalized = {aliases.get(k, k): v for k, v in args.items()}

        defaults = DEFAULT_ARG_FALLBACKS.get(tool_name, {})
        for default_key, default_val in defaults.items():
            if default_key not in normalized or normalized[default_key] is None:
                normalized[default_key] = default_val

        return tool_name, normalized

    def execute_tool(self, tool_name: Optional[str], arguments: Dict[str, Any]) -> str:
        """Execute a normalized tool call against the local Fedora registry.

        Args:
            tool_name: Name of the tool to invoke.
            arguments: Tool keyword arguments.

        Returns:
            String output from the tool or an error message.
        """
        if not tool_name:
            err = "Tool name missing in tool call."
            self._log("ERROR", err)
            return err

        actual_tool, clean_args = self.normalize_call(tool_name, arguments)
        func = REGISTRY.get(actual_tool)
        if not func:
            err = f"Tool '{actual_tool}' not found in registry."
            self._log("ERROR", err)
            return err
        try:
            self._log("TOOL_CALL", f"Invoking {actual_tool}({clean_args})")
            result = func(**clean_args)
            self._log("TOOL_RESULT", f"{actual_tool} returned: {result}")
            return str(result)
        except Exception as e:
            err = f"Error executing {actual_tool}: {e}"
            self._log("TOOL_ERROR", err)
            return err

    def _extract_fallback_tool_calls(self, content: str) -> List[Dict[str, Any]]:
        if not content:
            return []

        extracted = []
        for match in re.finditer(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", content, re.DOTALL):
            parsed = _parse_tool_call_json(match.group(1))
            if parsed:
                extracted.append(parsed)

        if not extracted:
            cleaned = content.strip()
            if cleaned.startswith("{") and cleaned.endswith("}"):
                parsed = _parse_tool_call_json(cleaned)
                if parsed:
                    extracted.append(parsed)

        return extracted

    def run(self, user_query: str) -> str:
        """Send a query to the model and dispatch any emitted tool calls.

        Args:
            user_query: Natural-language user instruction.

        Returns:
            Joined tool outputs or the model's plain-text reply.
        """
        self._log("USER_PROMPT", user_query)
        messages = [
            {"role": "system", "content": get_system_prompt()},
            {"role": "user", "content": user_query},
        ]

        response = self.client.chat(messages=messages, tools=ALL_TOOLS)
        message = response.get("message", {})
        tool_calls = message.get("tool_calls", [])

        if not tool_calls:
            tool_calls = self._extract_fallback_tool_calls(message.get("content", ""))

        if not tool_calls:
            content = (message.get("content") or "").strip()
            clean_content = strip_think_tags(content)
            return clean_content or content or "No operation was requested."

        outputs = []
        for tc in tool_calls:
            fn = (tc.get("function") if isinstance(tc, dict) else None) or {}
            name = fn.get("name")
            args = parse_tool_args(fn.get("arguments", {}))
            outputs.append(self.execute_tool(name, args))

        return "\n".join(outputs)
