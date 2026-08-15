"""把 MaiBot 运行时组件快照整理成易读的指令表。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence


@dataclass(frozen=True, slots=True)
class CommandItem:
    """一条可以展示的插件指令。"""

    plugin_id: str
    plugin_name: str
    component_name: str
    labels: tuple[str, ...]
    description: str
    enabled: bool

    @property
    def search_text(self) -> str:
        return " ".join(
            (
                self.plugin_id,
                self.plugin_name,
                self.component_name,
                *self.labels,
                self.description,
            )
        ).casefold()


@dataclass(frozen=True, slots=True)
class PluginCommandGroup:
    """同一插件下的指令。"""

    plugin_id: str
    plugin_name: str
    commands: tuple[CommandItem, ...]


def build_catalog(
    snapshot: Any,
    *,
    query: str = "",
    include_disabled: bool = False,
    hidden_plugin_ids: Iterable[str] = (),
    hidden_command_names: Iterable[str] = (),
) -> list[PluginCommandGroup]:
    """从官方 ``component.get_all_plugins`` 返回值中提取命令。"""

    plugins = _unwrap_plugins(snapshot)
    hidden_plugins = {_clean_text(item) for item in hidden_plugin_ids if _clean_text(item)}
    hidden_commands = {_clean_text(item) for item in hidden_command_names if _clean_text(item)}
    needle = _clean_text(query).casefold()
    groups: list[PluginCommandGroup] = []

    for raw_plugin_id, raw_info in plugins.items():
        plugin_id = _clean_text(raw_plugin_id)
        if not plugin_id or plugin_id in hidden_plugins or not isinstance(raw_info, Mapping):
            continue
        plugin_name = _clean_text(raw_info.get("display_name") or raw_info.get("name") or plugin_id)
        raw_components = raw_info.get("components")
        if not isinstance(raw_components, Sequence) or isinstance(raw_components, (str, bytes)):
            continue
        commands: list[CommandItem] = []
        for raw_component in raw_components:
            item = _build_command(plugin_id, plugin_name, raw_component)
            if item is None or item.component_name in hidden_commands:
                continue
            if not include_disabled and not item.enabled:
                continue
            if needle and needle not in item.search_text:
                continue
            commands.append(item)
        if not commands:
            continue
        commands.sort(key=lambda item: (item.labels[0].casefold(), item.component_name.casefold()))
        groups.append(
            PluginCommandGroup(
                plugin_id=plugin_id,
                plugin_name=plugin_name,
                commands=tuple(commands),
            )
        )

    groups.sort(key=lambda group: (group.plugin_name.casefold(), group.plugin_id.casefold()))
    return groups


def render_catalog(groups: Sequence[PluginCommandGroup], *, query: str = "", page_characters: int = 3000) -> list[str]:
    """渲染并分页；不会在命令条目中间截断。"""

    total_commands = sum(len(group.commands) for group in groups)
    normalized_query = _clean_text(query)
    if not total_commands:
        if normalized_query:
            return [f"没有找到和“{normalized_query}”相关的插件指令。\n可以发送 /指令 查看全部。"]
        return ["当前没有发现已启用的插件指令。"]

    summary = f"麦麦指令小抄｜{len(groups)} 个插件，{total_commands} 条指令"
    if normalized_query:
        summary += f"｜筛选：{normalized_query}"
    lines: list[str] = []
    for group in groups:
        heading = group.plugin_name if group.plugin_name != group.plugin_id else group.plugin_id
        lines.append(f"\n【{heading}】")
        for command in group.commands:
            labels = " / ".join(command.labels)
            state = "（已停用）" if not command.enabled else ""
            lines.append(f"• {labels}{state} —— {command.description}")

    page_limit = max(800, min(int(page_characters), 8000))
    body_pages = _paginate_lines(lines, max(200, page_limit - len(summary) - 30))
    page_count = len(body_pages)
    pages: list[str] = []
    for index, body in enumerate(body_pages, start=1):
        page_header = summary if page_count == 1 else f"{summary}｜第 {index}/{page_count} 页"
        pages.append(page_header + "\n" + body.lstrip("\n"))
    return pages


def _unwrap_plugins(snapshot: Any) -> Mapping[str, Any]:
    if not isinstance(snapshot, Mapping):
        return {}
    nested = snapshot.get("plugins")
    if isinstance(nested, Mapping) and ("success" in snapshot or len(snapshot) <= 3):
        return nested
    return snapshot


def _build_command(plugin_id: str, plugin_name: str, raw_component: Any) -> CommandItem | None:
    if not isinstance(raw_component, Mapping):
        return None
    component_type = _clean_text(raw_component.get("type")).rsplit(".", 1)[-1].upper()
    if component_type != "COMMAND":
        return None
    metadata = raw_component.get("metadata")
    if not isinstance(metadata, Mapping):
        metadata = {}
    component_name = _clean_text(raw_component.get("name"))
    if not component_name:
        return None
    description = _clean_text(metadata.get("description") or raw_component.get("description") or "暂无说明")
    labels = _command_labels(metadata, component_name)
    return CommandItem(
        plugin_id=plugin_id,
        plugin_name=plugin_name,
        component_name=component_name,
        labels=labels,
        description=_truncate(description, 180),
        enabled=bool(raw_component.get("enabled", True)),
    )


def _command_labels(metadata: Mapping[str, Any], component_name: str) -> tuple[str, ...]:
    labels: list[str] = []
    usage = metadata.get("usage")
    if isinstance(usage, Sequence) and not isinstance(usage, (str, bytes)):
        labels.extend(_clean_text(item) for item in usage)
    primary = _extract_primary_command(_clean_text(metadata.get("command_pattern")))
    if primary:
        labels.append(primary)
    aliases = metadata.get("aliases")
    if isinstance(aliases, Sequence) and not isinstance(aliases, (str, bytes)):
        labels.extend(_clean_text(alias) for alias in aliases)
    deduplicated: list[str] = []
    seen: set[str] = set()
    for label in labels:
        if not label:
            continue
        normalized = label if label.startswith("/") else f"/{label}"
        marker = normalized.casefold()
        if marker not in seen:
            seen.add(marker)
            deduplicated.append(normalized)
    return tuple(deduplicated or (f"命令组件 {component_name}",))


def _extract_primary_command(pattern: str) -> str:
    candidate = pattern.strip()
    if candidate.startswith("(?i)"):
        candidate = candidate[4:]
    if candidate.startswith("^"):
        candidate = candidate[1:]
    if not candidate.startswith("/"):
        return ""
    characters = ["/"]
    for character in candidate[1:]:
        if character.isalnum() or character in {"_", "-", "."}:
            characters.append(character)
            continue
        break
    return "".join(characters) if len(characters) > 1 else ""


def _paginate_lines(lines: Sequence[str], limit: int) -> list[str]:
    pages: list[str] = []
    current: list[str] = []
    current_length = 0
    for raw_line in lines:
        line = _truncate(raw_line, max(80, limit - 1))
        required = len(line) + (1 if current else 0)
        if current and current_length + required > limit:
            pages.append("\n".join(current))
            current = []
            current_length = 0
        current.append(line)
        current_length += len(line) + (1 if len(current) > 1 else 0)
    if current:
        pages.append("\n".join(current))
    return pages or [""]


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _truncate(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rstrip() + "…"
