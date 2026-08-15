from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, TestCase

import json
import re
import sys

from maibot_sdk.context import PluginContext, PluginPaths


def _load_plugin_like_maibot():
    module_name = "test_command_help_plugin"
    plugin_dir = Path(__file__).resolve().parents[1]
    spec = spec_from_file_location(
        module_name,
        plugin_dir / "plugin.py",
        submodule_search_locations=[str(plugin_dir)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("无法创建测试插件模块")
    module = module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


plugin_module = _load_plugin_like_maibot()


class ManifestTests(TestCase):
    def test_manifest_and_component_contract(self) -> None:
        manifest = json.loads(Path("_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 2)
        self.assertEqual(manifest["host_application"]["min_version"], "1.1.0")
        self.assertEqual(manifest["sdk"]["min_version"], "2.7.0")
        self.assertEqual(set(manifest["capabilities"]), {"component.get_all_plugins", "send.text"})
        instance = plugin_module.create_plugin()
        self.assertTrue(callable(getattr(instance, "on_config_update", None)))
        components = instance.get_components()
        self.assertEqual(len(components), 1)
        self.assertEqual(components[0]["type"], "COMMAND")
        pattern = re.compile(components[0]["metadata"]["command_pattern"])
        self.assertIsNotNone(pattern.search("/指令"))
        self.assertIsNotNone(pattern.search("/指令 总结"))
        self.assertIsNotNone(pattern.search("/插件指令"))
        self.assertIsNone(pattern.search("/指令乱写"))
        self.assertEqual(components[0]["metadata"]["aliases"], [])
        self.assertTrue(instance.get_webui_config_schema(plugin_id=manifest["id"]))


class RuntimeTests(IsolatedAsyncioTestCase):
    async def test_command_reads_runtime_snapshot_and_sends_result(self) -> None:
        calls = []

        async def rpc(method, plugin_id, payload, timeout_ms=None):
            calls.append((method, plugin_id, payload, timeout_ms))
            capability = payload.get("capability")
            if capability == "component.get_all_plugins":
                return {
                    "success": True,
                    "plugins": {
                        "plugin.daily": {
                            "name": "plugin.daily",
                            "components": [
                                {
                                    "name": "summary",
                                    "type": "COMMAND",
                                    "enabled": True,
                                    "metadata": {
                                        "description": "生成日报",
                                        "command_pattern": r"^/summary\s+.+$",
                                        "aliases": [],
                                    },
                                }
                            ],
                        }
                    },
                }
            if capability == "send.text":
                return {"success": True}
            return {"success": False, "error": "unexpected capability"}

        with TemporaryDirectory() as temp_dir:
            instance = plugin_module.create_plugin()
            instance.set_plugin_config(instance.get_default_config())
            context = PluginContext(
                "github.artinsteinbrecher-lab.command-help",
                rpc,
                PluginPaths(data_dir=Path(temp_dir) / "data", runtime_dir=Path(temp_dir) / "temp"),
            )
            instance._set_context(context)
            await instance.on_load()
            result = await instance.handle_catalog(
                stream_id="private-stream",
                matched_groups={"query": "日报"},
                message={"session_id": "private-stream"},
            )

        self.assertTrue(result[0])
        self.assertIn("/summary", result[1])
        capabilities = [call[2].get("capability") for call in calls]
        self.assertEqual(capabilities, ["component.get_all_plugins", "send.text"])
