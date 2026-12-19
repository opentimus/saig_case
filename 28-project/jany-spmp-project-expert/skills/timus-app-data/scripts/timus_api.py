#!/usr/bin/env python3
"""Timus 网关分页读接口（助手只读不写）。

- 配置来源：~/.workbuddy/mcp-servers/timus-runtime-connector/.env.local，
  回退 ~/.workbuddy/mcp.json 的 mcpServers.timus-runtime.env。
- 请求格式（踩过的坑）：分页参数 pageNum/pageSize 放 query；
  查询条件与返回字段放 body.record.queryFieldList / payloadFieldList。
- 令牌只在内存中使用，任何输出（含异常）都不得包含令牌。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from timus_config import read_connector

PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page"
PAGE_SIZE = 200


def _config() -> tuple[str, str]:
    config = read_connector()
    if not config["token"]:
        raise RuntimeError("未解析到连接器令牌（CLIENT_TOKEN）")
    return config["base"], config["token"]


def text(value) -> str:
    """Text / 富文本字段取值：兼容 [{text,type}] 与裸字符串。"""
    if isinstance(value, list) and value:
        first = value[0]
        if isinstance(first, dict):
            return str(first.get("text") or "")
        return str(first)
    return "" if value is None else str(value)


def num(value, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def get_field(row: dict, name: str):
    for item in row.get("payloadFieldList", []):
        if item.get("name") == name:
            return item.get("value")
    return None


def _page(app: str, table: str, query_fields: list[dict], return_fields: list[str],
          page_num: int) -> dict:
    base, token = _config()
    url = base + PAGE_PATH + "?" + urllib.parse.urlencode(
        {"pageNum": str(page_num), "pageSize": str(PAGE_SIZE)})
    body = {
        "appName": app,
        "tableName": table,
        "record": {
            "queryFieldList": [
                {"name": f["name"], "operator": f.get("operator", "eq"), "value": f["value"]}
                for f in query_fields
            ],
            "payloadFieldList": [{"name": n} for n in return_fields],
        },
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise RuntimeError("查询失败 {}（HTTP {}）{}".format(table, exc.code, error_detail(exc))) from None
    data = payload.get("data") or {}
    return data


def error_detail(exc: urllib.error.HTTPError) -> str:
    """从网关错误响应里提取错误码 / 消息 / traceId，避免只剩一个 HTTP 状态码。"""
    try:
        payload = json.loads(exc.read().decode("utf-8", "replace"))
    except (ValueError, OSError):
        return ""
    if not isinstance(payload, dict):
        return ""
    nested = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    parts = []
    for key in ("errorCode", "errorMessage", "traceId", "error_msg", "msg"):
        for source in (payload, nested):
            value = source.get(key)
            if value and str(value) not in parts:
                parts.append(str(value))
                break
    return "[" + " | ".join(parts) + "]" if parts else ""


def fetch_all(app: str, table: str, query_fields: list[dict] | None = None,
              return_fields: list[str] | None = None) -> list[dict]:
    """分页拉全，返回原始 rows（含 id / payloadFieldList）。"""
    query_fields = query_fields or []
    return_fields = return_fields or []
    rows: list[dict] = []
    page_num = 1
    while True:
        data = _page(app, table, query_fields, return_fields, page_num)
        batch = data.get("rows") or []
        rows.extend(batch)
        total = int(data.get("total") or 0)
        if not batch or len(rows) >= total:
            break
        page_num += 1
    return rows


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Timus 网关分页读取")
    parser.add_argument("--app", default="03.SPMP.TIMUS")
    parser.add_argument("--table", required=True)
    parser.add_argument("--where", action="append", default=[],
                        help="查询条件，格式 字段=值，可重复")
    parser.add_argument("--fields", default="", help="返回字段，逗号分隔")
    parser.add_argument("--json", action="store_true", help="输出完整记录数组（含 id / payloadFieldList），供脚本层消费")
    args = parser.parse_args()
    conds = []
    for item in args.where:
        if "=" not in item:
            raise SystemExit("--where 需为 字段=值")
        name, value = item.split("=", 1)
        conds.append({"name": name, "value": value})
    fields = [f.strip() for f in args.fields.split(",") if f.strip()]
    result = fetch_all(args.app, args.table, conds, fields)
    if args.json:
        print(json.dumps({"table": args.table, "count": len(result), "rows": result}, ensure_ascii=False))
    else:
        print(json.dumps({"table": args.table, "count": len(result)}, ensure_ascii=False))
