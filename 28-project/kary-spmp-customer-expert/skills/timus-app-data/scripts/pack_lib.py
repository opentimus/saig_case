"""语义包解析：受限 YAML（2 空格缩进，无列表 / 锚点），单文件含表头元数据与本地记录。

表与字段各占一行：
  tables:  `表名: 表 id`
  fields:  `字段名: 类型[@read_only][ | 平台字段名]`，省略 `|` 时平台字段名即字段名
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple

from errors import ToolError

SECTION_KEYS = ("apps",)
APP_KEYS = ("team_code", "tables", "fields", "roles", "records")
VALID_TYPES = ("AutoNumber", "CreatedTime", "User", "Text", "Number", "SingleSelect", "DateTime", "Lookup", "Formula")
BAD_CHARS = "#\"',}"
class PackError(ToolError):
    """语义包格式不合法。"""


def clean_line(raw: str) -> str:
    quote_char = ""
    for index, char in enumerate(raw):
        if quote_char:
            if char == quote_char:
                quote_char = ""
        elif char in ("'", '"'):
            quote_char = char
        elif char == "#" and (index == 0 or raw[index - 1].isspace()):
            return raw[:index].rstrip()
    return raw.rstrip()


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("\"", "'"):
        return value[1:-1]
    return value


def validate_value(value: str) -> str:
    """写入值：去首尾空白，拒绝破坏语义包格式的字符，返回可落盘原文。"""
    text = str(value).strip()
    bad = sorted({char for char in text if char in BAD_CHARS})
    if bad:
        raise PackError("值不能包含 {}：{}".format(" ".join(bad), text))
    return text


def is_placeholder(value: str) -> bool:
    """示例 / 占位编码：空、TODO_*、tblDemo*、*_RECORD_*、<...>。"""
    text = str(value).strip()
    upper = text.upper()
    return (not text or upper.startswith("TODO_") or text.startswith("tblDemo")
            or "_RECORD_" in upper or (text.startswith("<") and text.endswith(">")))


def split_pair(line: str, lineno: int) -> tuple[str, str]:
    if ":" not in line:
        raise PackError("第 {} 行缺少冒号：{}".format(lineno, line))
    key, _, value = line.partition(":")
    key = unquote(key.strip())
    if not key:
        raise PackError("第 {} 行的键为空".format(lineno))
    return key, unquote(value)


def _put(mapping: dict[str, str], key: str, value: str, lineno: int) -> None:
    if key in mapping:
        raise PackError("第 {} 行出现重复键：{}".format(lineno, key))
    mapping[key] = value


def field_spec(value: str, name: str, lineno: int) -> dict[str, Any]:
    """`类型[@read_only][(选项1|选项2)]` → {type, platform, options}；平台名同字段名。"""
    text = value.strip()
    options: list[str] = []
    if "(" in text:
        head, _, tail = text.partition("(")
        inner = tail.rstrip(")")
        if not tail.endswith(")"):
            raise PackError("第 {} 行字段 {} 枚举缺少右括号：{}".format(lineno, name, value))
        text = head.strip()
        options = [part.strip() for part in inner.split("|") if part.strip()]
        if not options:
            raise PackError("第 {} 行字段 {} 枚举为空：{}".format(lineno, name, value))
    kind = text.partition("@")[0].strip()
    if kind not in VALID_TYPES:
        raise PackError("第 {} 行未知字段类型：{}".format(lineno, text))
    suffix = text.partition("@")[2].strip()
    if suffix and suffix != "read_only":
        raise PackError("第 {} 行仅支持 @read_only：{}".format(lineno, text))
    if options and kind != "SingleSelect":
        raise PackError("第 {} 行只有 SingleSelect 可带枚举：{}".format(lineno, name))
    spec: dict[str, Any] = {"type": text, "platform": name}
    if options:
        spec["options"] = options
    return spec


def resolve_name(mapping: dict[str, str], token: str, kind: str) -> str:
    key = (token or "").strip().casefold()
    if not key:
        raise PackError("未指定{}".format(kind))
    if key in mapping:
        return mapping[key]
    hits = {name for alias, name in mapping.items() if key in alias}
    if len(hits) == 1:
        return hits.pop()
    if len(hits) > 1:
        raise PackError("{}「{}」匹配多个：{}。请明确指定".format(kind, token, "、".join(sorted(hits))))
    raise PackError("未知{}「{}」。可用：{}".format(kind, token, "、".join(sorted(set(mapping.values()))) or "(空)"))


def _aliases(specs: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, spec in specs.items():
        out[name.casefold()] = name
        platform = spec.get("platform")
        if isinstance(platform, str) and platform:
            out[platform.casefold()] = name
    return out


class LineState(NamedTuple):
    lineno: int
    raw: str
    indent: int
    key: str
    value: str
    section: str
    app: str
    subsection: str
    table: str
    record: str
    field: str


def iter_lines(lines: list[str]) -> Iterator[LineState]:
    """逐行产出缩进状态；section ∈ {meta, apps}，空行与注释 section 为空。"""
    section = app = subsection = table = record = field = ""
    for lineno, raw in enumerate(lines, start=1):
        line = clean_line(raw)
        if not line.strip():
            yield LineState(lineno, raw, -1, "", "", "", "", "", "", "", "")
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, value = split_pair(line.strip(), lineno)
        if indent == 0:
            section = key if key in SECTION_KEYS else "meta"
            app = subsection = table = record = field = ""
        elif section == "apps":
            if indent == 2:
                app, subsection, table, record, field = key, "", "", "", ""
            elif indent == 4:
                subsection = key if key in APP_KEYS else ""
                table = record = field = ""
            elif subsection in ("tables", "fields", "roles", "records"):
                if indent == 6:
                    table, record, field = key, "", ""
                elif indent == 8:
                    if subsection == "records":
                        record, field = key, ""
                    else:
                        field = key
                elif indent == 10 and subsection == "records":
                    field = key
        yield LineState(lineno, raw, indent, key, value, section, app, subsection, table, record, field)


def load_pack(path: str, target_app: str = "", target_tables: tuple[str, ...] = ()) -> dict[str, Any]:
    """读取语义包；指定 target_app / target_tables 时只校验目标应用与表。"""
    file = Path(path).expanduser().resolve()
    if not file.is_file():
        raise PackError("找不到语义包文件：{}".format(file))
    meta: dict[str, str] = {}
    apps: dict[str, Any] = {}
    for s in iter_lines(file.read_text(encoding="utf-8").splitlines()):
        if s.section == "meta":
            if s.indent == 0:
                _put(meta, s.key, s.value, s.lineno)
            continue
        if s.indent == 2:
            if s.value:
                raise PackError("第 {} 行应用名 {} 不应带值".format(s.lineno, s.key))
            if s.key in apps:
                raise PackError("第 {} 行重复应用：{}".format(s.lineno, s.key))
            apps[s.key] = {"team_code": "", "tables": {}, "fields": {}, "roles": {}, "records": {}}
        elif s.indent == 4 and s.subsection == "team_code":
            if not s.value:
                raise PackError("第 {} 行应用 {} 缺少 team_code".format(s.lineno, s.app))
            apps[s.app]["team_code"] = s.value
        elif s.indent == 6 and s.subsection in ("tables", "fields", "roles", "records"):
            container = apps[s.app][s.subsection]
            if s.key in container:
                raise PackError("第 {} 行重复表：{}".format(s.lineno, s.key))
            if s.subsection == "tables":
                if not s.value:
                    raise PackError("第 {} 行表 {} 缺少 id".format(s.lineno, s.key))
                container[s.key] = {"id": s.value, "platform": s.key}
            else:
                container[s.key] = {}
        elif s.indent == 8 and s.subsection == "fields":
            table_fields = apps[s.app]["fields"][s.table]
            if s.key in table_fields:
                raise PackError("第 {} 行重复字段：{}".format(s.lineno, s.key))
            table_fields[s.key] = field_spec(s.value, s.key, s.lineno)
        elif s.indent == 8 and s.subsection == "roles":
            if not s.value:
                raise PackError("第 {} 行角色 {} 缺少字段名".format(s.lineno, s.key))
            apps[s.app]["roles"][s.table][s.key] = s.value
        elif s.indent == 8 and s.subsection == "records":
            apps[s.app]["records"][s.table][s.key] = {}
        elif s.indent == 10 and s.subsection == "records":
            apps[s.app]["records"][s.table][s.record][s.key] = s.value

    for key in ("schema_version", "connector"):
        if not meta.get(key):
            raise PackError("语义包缺少顶层键：{}".format(key))
    if not apps:
        raise PackError("语义包缺少 apps 块，且至少需登记一个应用")
    check_apps = [resolve_name({name.casefold(): name for name in apps}, target_app, "应用")] if target_app else list(apps)
    for app in check_apps:
        item = apps[app]
        if not item["team_code"]:
            raise PackError("应用 {} 缺少 team_code（连接器组织编码）".format(app))
        tables, fields, records = item["tables"], item["fields"], item["records"]
        roles = item["roles"]
        if not tables or not fields:
            raise PackError("应用 {} 必须同时登记 tables 与 fields".format(app))
        if set(tables) != set(fields):
            raise PackError("应用 {} 的 tables 与 fields 表名不一致".format(app))
        extra = set(roles) - set(fields)
        if extra:
            raise PackError("应用 {} 的 roles 表 {} 未在 fields 中登记".format(app, "、".join(sorted(extra))))
        for table in roles:
            for role, field in roles[table].items():
                if field not in fields.get(table, {}):
                    raise PackError("应用 {} 的表 {} 角色 {} 指向的字段 {} 未在 fields 中登记".format(
                        app, table, role, field))
        for table, spec in tables.items():
            if not spec.get("id"):
                raise PackError("应用 {} 的表 {} 缺少 id".format(app, table))
        check_tables = [resolve_table({"apps": apps}, app, name) for name in target_tables] if target_tables else list(fields)
        for table in check_tables:
            table_fields = fields.get(table, {})
            if not table_fields:
                raise PackError("应用 {} 的表 {} 没有字段或未登记".format(app, table))
            for field, spec in table_fields.items():
                if not spec.get("type") or not spec.get("platform"):
                    raise PackError("应用 {} 的表 {} 字段 {} 缺少类型".format(app, table, field))
            for row in records.get(table, {}).values():
                for name in row:
                    if name not in table_fields:
                        raise PackError("应用 {} 的表 {} 记录字段 {} 未在 fields 中登记".format(app, table, name))
        for table in records:
            if table not in tables and (not target_tables or table in check_tables):
                raise PackError("应用 {} 的 records 表 {} 未在 tables 中登记".format(app, table))
    return {"meta": meta, "apps": apps}


def resolve_app(pack: dict[str, Any], app: str) -> str:
    return resolve_name({name.casefold(): name for name in pack["apps"]}, app, "应用")


def resolve_table(pack: dict[str, Any], app: str, table: str) -> str:
    return resolve_name(_aliases(pack["apps"][app]["tables"]), table, "表")


def resolve_field(pack: dict[str, Any], app: str, table: str, token: str) -> str:
    return resolve_name(_aliases(pack["apps"][app]["fields"][table]), token, "字段")


def platform_table(pack: dict[str, Any], app: str, table: str) -> str:
    spec = pack["apps"][app]["tables"].get(table)
    if not spec:
        raise PackError("未知表「{}」。可用：{}".format(table, "、".join(pack["apps"][app]["tables"])))
    return str(spec["platform"])


def platform_field(pack: dict[str, Any], app: str, table: str, field: str) -> str:
    table_fields = pack["apps"][app]["fields"].get(table, {})
    spec = table_fields.get(field)
    if not spec:
        raise PackError("表 {} 无字段「{}」。可用：{}".format(table, field, "、".join(table_fields)))
    value = str(spec["platform"])
    if not value:
        raise PackError("字段 {} 缺少平台字段名".format(field))
    return value


def role_field(pack: dict[str, Any], app: str, table: str, role: str, required: bool = True) -> str:
    """按角色取平台字段名；未声明且 required=False 时返回空串。"""
    declared = pack["apps"][app].get("roles", {}).get(table, {}).get(role, "")
    if not declared:
        if required:
            raise PackError("应用 {} / 表 {} 未声明角色 {}".format(app, table, role))
        return ""
    return platform_field(pack, app, table, declared)


def field_type(pack: dict[str, Any], app: str, table: str, role: str) -> str:
    """角色对应字段的类型（含 @read_only 后缀）。"""
    declared = pack["apps"][app].get("roles", {}).get(table, {}).get(role, "")
    if not declared:
        return ""
    return str(pack["apps"][app]["fields"].get(table, {}).get(declared, {}).get("type", ""))


def field_options(pack: dict[str, Any], app: str, table: str, role: str) -> list[str]:
    """角色对应单选项字段的可选值；未声明返回空列表。"""
    declared = pack["apps"][app].get("roles", {}).get(table, {}).get(role, "")
    if not declared:
        return []
    spec = pack["apps"][app].get("fields", {}).get(table, {}).get(declared, {})
    return list(spec.get("options") or [])
