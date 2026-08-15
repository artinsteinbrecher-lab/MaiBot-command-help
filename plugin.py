"""麦麦指令小抄插件入口。"""

from __future__ import annotations

from typing import Any, Mapping, Tuple, cast

from maibot_sdk import Command, MaiBotPlugin

from .catalog import build_catalog, render_catalog
from .config_models import CommandHelpConfig


class CommandHelpPlugin(MaiBotPlugin):
    """从 MaiBot 正式运行时能力读取当前插件指令。"""

    config_model = CommandHelpConfig

    async def on_load(self) -> None:
        self.ctx.logger.info("麦麦指令小抄已加载，发送 /指令 查看当前插件指令")

    async def on_unload(self) -> None:
        self.ctx.logger.info("麦麦指令小抄已卸载")

    async def on_config_update(self, scope: str, config_data: dict[str, object], version: str) -> None:
        """兼容 MaiBot 1.1.0 的配置热更新契约。"""

        del config_data
        if scope == "self":
            self.ctx.logger.info("麦麦指令小抄配置已热更新：version=%s", version)

    @Command(
        "command_help_catalog",
        description="查看全部插件指令，或按插件名称和关键词筛选",
        pattern=r"^/(?:指令|插件指令)(?:\s+(?P<query>[^\r\n]{1,80}))?\s*$",
        usage=["/指令", "/插件指令"],
    )
    async def handle_catalog(self, **kwargs: Any) -> Tuple[bool, str, int]:
        stream_id = _extract_stream_id(kwargs)
        if not stream_id:
            return False, "没有找到可以回复的聊天窗口。", 1
        config = self._config()
        if not config.plugin.enabled:
            return await self._reply(stream_id, ["麦麦指令小抄当前已关闭。"], success=False)
        groups = kwargs.get("matched_groups")
        query = str(groups.get("query") or "").strip() if isinstance(groups, Mapping) else ""
        try:
            snapshot = await self.ctx.component.get_all_plugins()
            catalog = build_catalog(
                snapshot,
                query=query,
                include_disabled=config.display.include_disabled,
                hidden_plugin_ids=config.display.hidden_plugin_ids,
                hidden_command_names=config.display.hidden_command_names,
            )
            pages = render_catalog(catalog, query=query, page_characters=config.display.page_characters)
        except Exception as exc:
            self.ctx.logger.error("读取运行时插件指令失败：%s", exc, exc_info=True)
            pages = ["暂时没能读取插件指令，请稍后再试。"]
            return await self._reply(stream_id, pages, success=False)
        return await self._reply(stream_id, pages, success=True)

    def _config(self) -> CommandHelpConfig:
        return cast(CommandHelpConfig, self.config)

    async def _reply(self, stream_id: str, pages: list[str], *, success: bool) -> Tuple[bool, str, int]:
        sent_all = True
        for page in pages:
            sent = await self.ctx.send.text(page, stream_id)
            sent_all = bool(sent) and sent_all
        summary = pages[-1] if pages else ""
        return success and sent_all, summary, 2 if success and sent_all else 1


def _extract_stream_id(kwargs: Mapping[str, Any]) -> str:
    direct = str(kwargs.get("stream_id") or "").strip()
    if direct:
        return direct
    message = kwargs.get("message")
    if isinstance(message, Mapping):
        return str(message.get("session_id") or message.get("stream_id") or "").strip()
    return ""


def create_plugin() -> CommandHelpPlugin:
    """MaiBot Host 标准插件工厂。"""

    return CommandHelpPlugin()
