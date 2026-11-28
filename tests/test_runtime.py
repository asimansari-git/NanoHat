import os
import unittest
from unittest.mock import patch

from runtime.client import OllamaClient
from runtime.engine import AgentEngine, parse_tool_args, strip_think_tags
from runtime.functions import REGISTRY
from runtime.prompts import get_system_prompt
from runtime.tools import ALL_TOOLS


class TestNanoHatRuntime(unittest.TestCase):
    def setUp(self):
        os.environ["NANOHAT_SANDBOX"] = "1"
        self.client = OllamaClient()
        self.engine = AgentEngine(self.client, verbose=False)

    def test_strict_10_tool_catalog(self):
        self.assertEqual(len(ALL_TOOLS), 10, "ALL_TOOLS must contain exactly 10 tool schemas")
        self.assertEqual(len(REGISTRY), 10, "REGISTRY must map exactly 10 executable functions")

        expected_tools = {
            "system_health",
            "power_profile",
            "toggle_wifi",
            "toggle_bluetooth",
            "service_status",
            "restart_service",
            "audio_control",
            "desktop_appearance",
            "disk_usage",
            "package_manager",
        }
        schema_names = {t["function"]["name"] for t in ALL_TOOLS}
        self.assertEqual(schema_names, expected_tools)
        self.assertEqual(set(REGISTRY.keys()), expected_tools)

    def test_system_prompt_structure_and_directives(self):
        prompt = get_system_prompt()
        self.assertIn("1. SYSTEM TOOL MODE (Emit <tool_call>):", prompt)
        self.assertIn("2. READ-ONLY SAFETY MANDATE:", prompt)
        self.assertIn("3. CONVERSATIONAL & CONCEPTUAL MODE (No Tools):", prompt)
        self.assertIn("4. REFUSAL & OUT-OF-SCOPE BOUNDARIES (No Tools):", prompt)
        self.assertIn("5. OPERATIONAL NEGATIONS & EXCLUSION BOUNDARIES:", prompt)

        for tool_name in (
            "system_health", "power_profile", "toggle_wifi", "toggle_bluetooth",
            "service_status", "restart_service", "audio_control",
            "desktop_appearance", "disk_usage", "package_manager",
        ):
            self.assertIn(tool_name, prompt)

    def test_all_10_functions_execute_safely_in_sandbox(self):
        health_all = REGISTRY["system_health"](metric="all")
        self.assertIn("CPU:", health_all)
        self.assertIn("RAM:", health_all)
        self.assertIn("Battery:", health_all)
        self.assertIn("GPU", health_all)
        self.assertIn("CPU: 14%", REGISTRY["system_health"](metric="cpu"))
        self.assertIn("GPU 0 (Intel Integrated): Active", REGISTRY["system_health"](metric="gpu"))

        self.assertIn("balanced", REGISTRY["power_profile"](action="get"))
        self.assertIn("power-saver", REGISTRY["power_profile"](action="set", profile="power-saver"))

        self.assertIn("enabled", REGISTRY["toggle_wifi"](state="status"))
        self.assertIn("turned off", REGISTRY["toggle_wifi"](state="off"))

        self.assertIn("powered on", REGISTRY["toggle_bluetooth"](state="status"))
        self.assertIn("powered off", REGISTRY["toggle_bluetooth"](state="off"))

        self.assertIn("pipewire.service' status: active", REGISTRY["service_status"](service_name="pipewire"))

        self.assertIn("restarted successfully", REGISTRY["restart_service"](service_name="pipewire"))
        self.assertIn("ERROR[security_blocked]", REGISTRY["restart_service"](service_name="gnome-shell"))
        self.assertIn("ERROR[security_blocked]", REGISTRY["restart_service"](service_name="sshd"))

        self.assertIn("Audio sink status", REGISTRY["audio_control"](action="status"))
        self.assertIn("muted", REGISTRY["audio_control"](action="mute"))
        self.assertIn("80%", REGISTRY["audio_control"](action="set_volume", level=80))

        self.assertIn("GNOME color-scheme: 'default'", REGISTRY["desktop_appearance"](setting="theme", value="status"))
        self.assertIn("Dark mode", REGISTRY["desktop_appearance"](setting="theme", value="dark"))
        self.assertIn("Night Light turned on", REGISTRY["desktop_appearance"](setting="night_light", value="on"))

        self.assertIn("Disk (/):", REGISTRY["disk_usage"](path="/"))

        self.assertIn("installed", REGISTRY["package_manager"](action="is_installed", package_name="vlc"))
        self.assertIn("python3", REGISTRY["package_manager"](action="search", package_name="python3"))
        self.assertIn("sudo dnf install -y htop", REGISTRY["package_manager"](action="install_cmd", package_name="htop"))

    def test_engine_schema_normalization(self):
        _, args = self.engine.normalize_call("toggle_wifi", {"action": "off"})
        self.assertEqual(args.get("state"), "off")

        _, args = self.engine.normalize_call("power_profile", {})
        self.assertEqual(args.get("action"), "get")

        _, args = self.engine.normalize_call("system_health", {})
        self.assertEqual(args.get("metric"), "all")

        _, args = self.engine.normalize_call("disk_usage", {"directory": "/home"})
        self.assertEqual(args.get("path"), "/home")

        out = self.engine.execute_tool("toggle_bluetooth", {"action": "off"})
        self.assertIn("powered off", out)

        _, args = self.engine.normalize_call("desktop_appearance", {})
        self.assertEqual(args, {"setting": "theme", "value": "status"})
        theme_out = self.engine.execute_tool("desktop_appearance", {"setting": "theme", "value": "light"})
        self.assertIn("Light mode", theme_out)
        status_out = self.engine.execute_tool("desktop_appearance", {"setting": "theme", "value": "status"})
        self.assertIn("GNOME color-scheme:", status_out)

    def test_fallback_tool_call_tag_extraction(self):
        raw_text = 'Checking status... <tool_call>{"name": "toggle_wifi", "arguments": {"state": "status"}}</tool_call>'
        calls = self.engine._extract_fallback_tool_calls(raw_text)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["function"]["name"], "toggle_wifi")
        self.assertEqual(calls[0]["function"]["arguments"]["state"], "status")

    def test_engine_utilities_and_error_guards(self):
        self.assertEqual(strip_think_tags("<think>reasoning</think>Hello"), "Hello")
        self.assertEqual(parse_tool_args('{"metric": "cpu"}'), {"metric": "cpu"})
        self.assertEqual(parse_tool_args("not-json"), {})
        self.assertIn("Tool name missing", self.engine.execute_tool(None, {}))

    def test_package_manager_missing_flatpak_and_invalid_identifier(self):
        self.assertIn(
            "Invalid package identifier",
            REGISTRY["package_manager"](action="is_installed", package_name="vlc; rm -rf /"),
        )
        self.assertIn(
            "Invalid package identifier",
            REGISTRY["package_manager"](action="is_installed", package_name="-qa"),
        )
        self.assertIn(
            "Invalid search query",
            REGISTRY["package_manager"](action="search", package_name="--all vlc"),
        )
        self.assertIn(
            "Invalid service name",
            REGISTRY["service_status"](service_name="--all"),
        )
        self.assertIn(
            "Invalid volume level",
            REGISTRY["audio_control"](action="set_volume", level="loud"),
        )
        self.assertIn(
            "Error: Unsupported setting",
            REGISTRY["desktop_appearance"](setting="night_light", value=True),
        )
        with patch.dict(os.environ, {"NANOHAT_SANDBOX": "0"}):
            with patch("runtime.functions.shutil.which", return_value=None):
                res = REGISTRY["package_manager"](action="is_installed", package_name="vlc", provider="flatpak")
        self.assertIn("Error: flatpak not found", res)


if __name__ == "__main__":
    unittest.main()
