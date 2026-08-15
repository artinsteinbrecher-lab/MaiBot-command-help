"""麦麦指令小抄的 WebUI 配置。"""

from __future__ import annotations

from typing import List

from maibot_sdk import Field, PluginConfigBase


class PluginSection(PluginConfigBase):
    """插件开关。"""

    __ui_label__ = "插件"
    __ui_icon__ = "notebook-tabs"
    __ui_order__ = 1

    enabled: bool = Field(
        default=True,
        description="关闭后不再响应指令查询",
        json_schema_extra={"label": "启用麦麦指令小抄"},
    )
    config_version: str = Field(
        default="0.1.0",
        description="配置结构版本，请勿手动修改",
        json_schema_extra={"label": "配置版本", "readonly": True},
    )


class DisplaySection(PluginConfigBase):
    """指令表的显示方式。"""

    __ui_label__ = "显示"
    __ui_icon__ = "list-filter"
    __ui_order__ = 2

    include_disabled: bool = Field(
        default=False,
        description="开启后也显示当前已停用的命令组件",
        json_schema_extra={"label": "显示已停用指令"},
    )
    page_characters: int = Field(
        default=3000,
        ge=800,
        le=8000,
        description="指令较多时按这个长度拆成多条消息",
        json_schema_extra={"label": "每页大约字数"},
    )
    hidden_plugin_ids: List[str] = Field(
        default_factory=list,
        description="不希望出现在指令表中的插件 ID",
        json_schema_extra={"label": "隐藏插件"},
    )
    hidden_command_names: List[str] = Field(
        default_factory=list,
        description="不希望显示的命令组件名称",
        json_schema_extra={"label": "隐藏命令"},
    )


class CommandHelpConfig(PluginConfigBase):
    """完整配置。"""

    plugin: PluginSection = Field(default_factory=PluginSection)
    display: DisplaySection = Field(default_factory=DisplaySection)
