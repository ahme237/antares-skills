# mcp/client.py — عميل MCP صغير (JSON-RPC عبر stdio، مكتبة قياسية بس).
# بيشغّل عملية السيرفر، يبعت initialize + tools/list، وينادي tools/call
# بالوسائط، ويقفله نضيف في الآخر. من غير أي اعتماديات خارجية.
# القراءة بخيط منفصل + Queue عشان المهلة (timeout) تشتغل على ويندوز
# ولينكس — select() مش بتشتغل على الـ pipes في ويندوز.

import json
import queue
import subprocess
import threading

PROTOCOL_VERSION = "2024-11-05"


class MCPError(Exception):
    """أي فشل في MCP — السيرفر مات، أو مردّش، أو رجّع خطأ."""


class MCPClient:
    """عميل لسيرفر MCP واحد (عملية stdio)."""

    def __init__(self, command, args=None, timeout=10, name="mcp-server"):
        self.command = command
        self.args = list(args or [])
        self.timeout = timeout
        self.name = name
        self._proc = None
        self._reader_thread = None
        self._lines = queue.Queue()
        self._next_id = 1
        self._started = False

    # ---------- دورة الحياة ----------

    def start(self):
        """يشغّل عملية السيرفر ويعمل handshake (initialize).
        بيرمي MCPError برسالة واضحة لو السيرفر مش موجود أو مات فورًا."""
        if self._started:
            return True
        try:
            self._proc = subprocess.Popen(
                [self.command] + self.args,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, bufsize=1)
        except FileNotFoundError:
            raise MCPError(f"سيرفر MCP '{self.name}' مش موجود — الأمر "
                           f"'{self.command}' مش مثبّت على الجهاز.")
        except Exception as e:  # noqa: BLE001
            raise MCPError(f"مقدرش أشغّل سيرفر MCP '{self.name}': {e}")
        self._reader_thread = threading.Thread(target=self._read_lines,
                                               daemon=True)
        self._reader_thread.start()
        try:
            result = self._request("initialize", {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "jarvis", "version": "1.0"},
            })
            if result is None:
                raise MCPError(f"سيرفر MCP '{self.name}' مردّش على initialize.")
            # إشعار إن التهيئة خلصت (من غير رد متوقع).
            self._send_notification("notifications/initialized")
            self._started = True
            return True
        except Exception:
            self.close()
            raise

    def close(self):
        """يقفل السيرفر نضيف: يقفل stdin، يستنى شوية، ولو لسه شغال يقتله."""
        self._started = False
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=3)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.close()
        return False

    @property
    def running(self):
        """True لو عملية السيرفر شغالة."""
        return self._started and self._proc is not None and self._proc.poll() is None

    # ---------- JSON-RPC ----------

    def _read_lines(self):
        """خيط القراءة: كل سطر JSON من السيرفر بيتحط في الـ Queue."""
        try:
            for line in self._proc.stdout:
                self._lines.put(line)
        except Exception:  # noqa: BLE001 - موت الخيط مش لازم يوقّع العميل
            pass

    def _send_notification(self, method, params=None):
        if self._proc is None or self._proc.stdin is None:
            return
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        try:
            self._proc.stdin.write(json.dumps(msg) + "\n")
            self._proc.stdin.flush()
        except Exception:  # noqa: BLE001
            pass

    def _request(self, method, params=None):
        """يبعت طلب ويرجّع result — أو None لو فشل/انتهت المهلة/رجع خطأ."""
        if self._proc is None or self._proc.stdin is None:
            return None
        req_id = self._next_id
        self._next_id += 1
        msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        try:
            self._proc.stdin.write(json.dumps(msg) + "\n")
            self._proc.stdin.flush()
        except Exception:  # noqa: BLE001
            return None
        deadline = self.timeout
        while True:
            try:
                line = self._lines.get(timeout=deadline)
            except queue.Empty:
                return None
            try:
                data = json.loads(line)
            except Exception:  # noqa: BLE001 - سطر مش JSON بيتجاهل
                continue
            if data.get("id") != req_id:
                continue  # إشعار أو رد لطلب تاني
            if "error" in data:
                return None
            return data.get("result")

    # ---------- أدوات MCP ----------

    def list_tools(self):
        """يرجّع قايمة أدوات السيرفر: [{name, description, inputSchema}].
        قايمة فاضية لو السيرفر مردّش أو مفيهوش أدوات."""
        if not self._started:
            try:
                self.start()
            except MCPError:
                return []
        result = self._request("tools/list")
        if not result:
            return []
        tools = result.get("tools") or []
        return [{"name": t.get("name", ""),
                 "description": t.get("description", ""),
                 "inputSchema": t.get("inputSchema", {})}
                for t in tools if t.get("name")]

    def call_tool(self, name, arguments=None):
        """ينادي أداة ويرجّع نص النتيجة (من content). None لو فشل.
        ملحوظة: دي بتنادي الأداة فعلًا — الموافقة على الأدوات الخطيرة
        مسؤولية اللي بينادي (jarvis.py بيسأل 'نعم' الأول)."""
        if not self._started:
            try:
                self.start()
            except MCPError:
                return None
        result = self._request("tools/call", {
            "name": name, "arguments": arguments or {}})
        if not result:
            return None
        texts = []
        for item in result.get("content") or []:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(item.get("text", ""))
        if texts:
            return "\n".join(texts)
        return json.dumps(result, ensure_ascii=False)


def connect_from_config(entry, timeout=10):
    """دالة مريحة: عميل من إدخال في servers.json.
    entry = {"name", "command", "args", "enabled"}."""
    client = MCPClient(command=entry["command"], args=entry.get("args") or [],
                       timeout=timeout, name=entry.get("name", "mcp-server"))
    client.start()
    return client
