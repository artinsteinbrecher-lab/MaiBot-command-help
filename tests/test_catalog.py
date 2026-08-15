from __future__ import annotations

from unittest import TestCase

from catalog import build_catalog, render_catalog


def _snapshot():
    return {
        "plugin.alpha": {
            "name": "plugin.alpha",
            "components": [
                {
                    "name": "summary",
                    "type": "COMMAND",
                    "enabled": True,
                    "metadata": {
                        "description": "生成群聊总结",
                        "command_pattern": r"^/summary\s+.+$",
                        "aliases": ["/日报"],
                    },
                },
                {"name": "worker", "type": "EVENT_HANDLER", "enabled": True, "metadata": {}},
            ],
        },
        "plugin.beta": {
            "name": "plugin.beta",
            "components": [
                {
                    "name": "trace",
                    "type": "COMMAND",
                    "enabled": False,
                    "metadata": {"description": "寻找群聊消息", "aliases": ["/寻迹"]},
                }
            ],
        },
    }


class CatalogTests(TestCase):
    def test_only_enabled_commands_are_shown_by_default(self) -> None:
        groups = build_catalog(_snapshot())
        self.assertEqual(len(groups), 1)
        command = groups[0].commands[0]
        self.assertEqual(command.labels, ("/summary", "/日报"))
        self.assertEqual(command.description, "生成群聊总结")

    def test_filter_matches_description_and_can_include_disabled(self) -> None:
        groups = build_catalog(_snapshot(), query="寻找", include_disabled=True)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].plugin_id, "plugin.beta")
        self.assertFalse(groups[0].commands[0].enabled)

    def test_hidden_entries_are_removed(self) -> None:
        self.assertEqual(build_catalog(_snapshot(), hidden_plugin_ids=["plugin.alpha"]), [])
        self.assertEqual(build_catalog(_snapshot(), hidden_command_names=["summary"]), [])

    def test_long_catalog_is_paginated(self) -> None:
        snapshot = {
            "plugin.large": {
                "name": "plugin.large",
                "components": [
                    {
                        "name": f"command_{index}",
                        "type": "COMMAND",
                        "enabled": True,
                        "metadata": {"description": "说明" * 80, "aliases": [f"/命令{index}"]},
                    }
                    for index in range(20)
                ],
            }
        }
        pages = render_catalog(build_catalog(snapshot), page_characters=800)
        self.assertGreater(len(pages), 1)
        self.assertTrue(all(len(page) <= 850 for page in pages))
        self.assertIn("第 1/", pages[0])
