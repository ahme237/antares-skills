# tests/test_hexstrike_registry.py — اختبارات تكامل HexStrike الآمن مع سجل MCP بتاع جارفيس.
#
# بتستخدم نسخة محلية من mcp/registry.py الحقيقي من الريبو
# (registry.py في مجلد العمل — منسوخة حرفيًا من ahme237/antares-skills،
# من غير أي تعديل)، وملف servers.json الجديد من نفس المجلد.
# مفيش أي اتصال بسيرفر حقيقي هنا — لا HexStrike اتثبت ولا اتشغّل.

import copy
import json
import sys
from pathlib import Path

import pytest

# في الريبو: registry.py موجود في mcp/registry.py، وservers.json في mcp/servers.json.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.registry import ToolRegistry, is_dangerous_tool, load_servers_config

WORK = Path(__file__).resolve().parent.parent
SERVERS_JSON = WORK / "mcp" / "servers.json"


def _load():
    return json.loads(SERVERS_JSON.read_text(encoding="utf-8"))


def _hexstrike_entry(data=None):
    data = data or _load()
    return next(s for s in data["servers"] if s["name"] == "hexstrike-ai")


# ---------- servers.json ----------

def test_servers_json_is_valid_and_has_three_servers():
    data = _load()
    assert [s["name"] for s in data["servers"]] == [
        "filesystem", "fetch", "hexstrike-ai",
    ]


def test_existing_entries_unchanged_and_still_disabled():
    data = _load()
    by_name = {s["name"]: s for s in data["servers"]}
    assert by_name["filesystem"]["command"] == "npx"
    assert by_name["filesystem"]["enabled"] is False
    assert by_name["fetch"]["command"] == "uvx"
    assert by_name["fetch"]["enabled"] is False


def test_hexstrike_disabled_by_default():
    entry = _hexstrike_entry()
    assert entry["enabled"] is False
    assert entry["command"] == "python3"
    assert entry["args"][0].endswith("hexstrike_mcp.py")
    assert entry["args"][-1] == "http://127.0.0.1:8888"
    # "<PATH-TO>" لازم يتعدل بإيد أحمد — مينفعش يتفعّل بمسار وهمي.
    assert "<PATH-TO>" in entry["args"][0]


def test_hexstrike_timeout_is_300_not_jarvis_default_10():
    # عميل جارفيس الافتراضي 10 ثواني — HexStrike محتاج 300.
    assert _hexstrike_entry()["timeout"] == 300


def test_hexstrike_always_allow_is_empty():
    # تحذير HexStrike نفسه: Turn off alwaysAllow if you dont want
    # autonomous execution! — مفيش تنفيذ ذاتي أبدًا.
    entry = _hexstrike_entry()
    assert entry.get("alwaysAllow", []) == []


# ---------- load_servers_config ----------

def test_load_servers_config_returns_nothing_when_all_disabled():
    assert load_servers_config(str(SERVERS_JSON)) == []


def test_load_servers_config_returns_hexstrike_when_enabled(tmp_path):
    data = _load()
    for s in data["servers"]:
        if s["name"] == "hexstrike-ai":
            s["enabled"] = True
    cfg = tmp_path / "servers.json"
    cfg.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    enabled = load_servers_config(str(cfg))
    assert len(enabled) == 1
    assert enabled[0]["name"] == "hexstrike-ai"
    assert enabled[0]["timeout"] == 300


def test_load_servers_config_missing_file_returns_empty():
    assert load_servers_config("/nonexistent/servers.json") == []


# ---------- is_dangerous_tool / ToolRegistry ----------

def test_is_dangerous_tool_flags_run_and_execute_names():
    assert is_dangerous_tool("run_nmap", "Run nmap scan") is True
    assert is_dangerous_tool("execute_command", "Execute a command") is True
    assert is_dangerous_tool("install_tool", "Install a tool") is True


def test_unregistered_hexstrike_tools_are_dangerous_fail_closed():
    # أداة مش متسجلة = خطيرة — السجل بيقفل على الآمن.
    registry = ToolRegistry()
    assert registry.is_dangerous("sqlmap") is True
    assert registry.is_dangerous("hydra") is True
    assert registry.is_dangerous("nmap_scan") is True
    assert registry.is_dangerous("nuclei") is True


def test_registered_tool_with_run_description_is_dangerous():
    registry = ToolRegistry()
    registry.register("hexstrike-ai", [
        {"name": "sqlmap", "description": "Run sqlmap injection test",
         "inputSchema": {}},
    ])
    assert registry.is_dangerous("sqlmap") is True
    assert registry.server_for("sqlmap") == "hexstrike-ai"


def test_registered_scan_tool_keyword_gap_is_documented():
    # حقيقة مهمة، مش عيب مخفي: السجل بيعلّم الخطر بالكلمات بس
    # (delete/run/execute...)، فأداة فحص باسم/وصف محايد زي
    # "nmap_scan / Scan open ports" مش بتتعلم خطيرة.
    # عشان كده بوابة الموافقة «نعم» في jarvis.py لازم تتحكم في
    # *كل* أدوات hexstrike-ai، مش بس اللي السجل قال عليها خطيرة.
    assert is_dangerous_tool("nmap_scan", "Scan open ports") is False
    registry = ToolRegistry()
    registry.register("hexstrike-ai", [
        {"name": "nmap_scan", "description": "Scan open ports",
         "inputSchema": {}},
    ])
    assert registry.is_dangerous("nmap_scan") is False
