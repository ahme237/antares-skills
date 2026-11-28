# tests/test_mcp.py — عميل MCP (JSON-RPC عبر stdio) + السجل.
# السيرفر وهمي (fake) — سكربت بايثون صغير بيرد على initialize و
# tools/list وtools/call من stdin — مفيش أي تنزيل حقيقي ولا شبكة.
# بتشتغل بـ pytest: python -m pytest tests/ -q

import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from mcp.client import MCPClient, MCPError  # noqa: E402
from mcp.registry import ToolRegistry, is_dangerous_tool, load_servers_config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

FAKE_SERVER = '''
import sys, json

TOOLS = [
    {"name": "read_file", "description": "Read a file and return its text", "inputSchema": {"type": "object"}},
    {"name": "delete_file", "description": "Delete a file permanently", "inputSchema": {"type": "object"}},
    {"name": "write_file", "description": "Write text to a file", "inputSchema": {"type": "object"}},
]

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\\n")
    sys.stdout.flush()

for line in sys.stdin:
    try:
        req = json.loads(line)
    except Exception:
        continue
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "serverInfo": {"name": "fake", "version": "1.0"}}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        name = (req.get("params") or {}).get("name")
        args = (req.get("params") or {}).get("arguments") or {}
        send({"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": "called " + str(name) + " with " + json.dumps(args, ensure_ascii=False)}]}})
    # notifications/initialized: no reply
'''


def _write_fake_server(tmp_path):
    path = tmp_path / "fake_mcp_server.py"
    path.write_text(FAKE_SERVER, encoding="utf-8")
    return str(path)


def _client_for(tmp_path):
    return MCPClient(command=sys.executable, args=[_write_fake_server(tmp_path)],
                     name="fake", timeout=10)


def test_mcp_initialize_handshake_and_close(tmp_path):
    client = _client_for(tmp_path)
    assert client.start() is True
    assert client.running is True
    client.close()
    assert client.running is False


def test_mcp_tools_list_returns_tools(tmp_path):
    with _client_for(tmp_path) as client:
        tools = client.list_tools()
    names = [t["name"] for t in tools]
    assert "read_file" in names
    assert "delete_file" in names
    assert len(tools) == 3


def test_mcp_call_tool_returns_result(tmp_path):
    with _client_for(tmp_path) as client:
        result = client.call_tool("read_file", {"path": "README.md"})
    assert result is not None
    assert "called read_file" in result
    assert "README.md" in result


def test_mcp_dead_server_fails_gracefully():
    client = MCPClient(command="definitely-not-a-real-command-xyz",
                       name="dead", timeout=3)
    try:
        client.start()
    except MCPError as e:
        assert "مش موجود" in str(e) or "مقدرش" in str(e)
    else:
        raise AssertionError("dead server must raise MCPError")
    assert client.running is False


def test_mcp_registry_marks_dangerous_tools():
    registry = ToolRegistry()
    registry.register("fake", [
        {"name": "read_file", "description": "Read a file"},
        {"name": "delete_file", "description": "Delete a file permanently"},
        {"name": "write_file", "description": "Write text to a file"},
    ])
    assert registry.is_dangerous("delete_file") is True
    assert registry.is_dangerous("write_file") is True
    assert registry.is_dangerous("read_file") is False
    # أداة مش متسجلة = خطيرة افتراضيًا (fail closed).
    assert registry.is_dangerous("unknown_tool") is True
    assert registry.server_for("read_file") == "fake"
    assert is_dangerous_tool("مسح ملف", "يمسح ملف من الجهاز") is True


def test_mcp_load_servers_config_only_enabled(tmp_path):
    config = tmp_path / "servers.json"
    config.write_text(json.dumps({"servers": [
        {"name": "on", "command": "python", "args": [], "enabled": True},
        {"name": "off", "command": "python", "args": [], "enabled": False},
        {"name": "no-command", "enabled": True},
    ]}), encoding="utf-8")
    servers = load_servers_config(str(config))
    assert [s["name"] for s in servers] == ["on"]


def _mcp_session_config(tmp_path):
    """إعدادات MCP بتشاور على السيرفر الوهمي — لجلسات jarvis.main."""
    config = tmp_path / "servers.json"
    config.write_text(json.dumps({"servers": [
        {"name": "fake", "command": sys.executable,
         "args": [_write_fake_server(tmp_path)], "enabled": True},
    ]}), encoding="utf-8")
    return str(config)


def _run_mcp_session(inputs, monkeypatch, tmp_path):
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "log.csv"))
    monkeypatch.setattr(jarvis, "_LLM", None)
    monkeypatch.delenv("JARVIS_LLM_ENABLED", raising=False)
    monkeypatch.setattr(jarvis, "MCP_CONFIG_PATH", _mcp_session_config(tmp_path))
    monkeypatch.setattr(jarvis, "_MCP_CLIENTS", {})
    monkeypatch.setattr(jarvis, "_MCP_REGISTRY", None)
    it = iter(inputs)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            jarvis.main(input_func=lambda prompt="": next(it))
    finally:
        for client in list(jarvis._MCP_CLIENTS.values()):
            client.close()
    return buf.getvalue()


def test_jarvis_mcp_tools_lists_fake_server_tools(monkeypatch, tmp_path):
    out = _run_mcp_session(["جارفيس", "أدوات MCP", "اخرج"],
                           monkeypatch, tmp_path)
    assert "read_file" in out
    assert "delete_file" in out
    assert "fake" in out


def test_jarvis_mcp_dangerous_tool_needs_yes(monkeypatch, tmp_path):
    out = _run_mcp_session(
        ["جارفيس", 'شغّل أداة MCP delete_file {"path": "x.txt"}', "لا", "اخرج"],
        monkeypatch, tmp_path)
    assert "ألغيت" in out
    assert "called delete_file" not in out


def test_jarvis_mcp_dangerous_tool_runs_after_yes(monkeypatch, tmp_path):
    out = _run_mcp_session(
        ["جارفيس", 'شغّل أداة MCP delete_file {"path": "x.txt"}', "نعم", "اخرج"],
        monkeypatch, tmp_path)
    assert "called delete_file" in out
    assert "x.txt" in out


def test_jarvis_mcp_safe_tool_needs_no_approval(monkeypatch, tmp_path):
    out = _run_mcp_session(
        ["جارفيس", 'شغّل أداة MCP read_file {"path": "README.md"}', "اخرج"],
        monkeypatch, tmp_path)
    assert "called read_file" in out
    assert "README.md" in out
