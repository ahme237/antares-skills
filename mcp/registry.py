# mcp/registry.py — سجل أدوات MCP: بيسجّل الأدوات المكتشفة من
# سيرفرات MCP في قايمة أدوات جارفيس (نفس أسلوب skills/tools.json)
# عشان المخطط والموجّه يقدروا يختاروها.
# الأدوات الخطيرة (مسح/كتابة/تنفيذ) بتتعلّم كخطيرة — وبوابة الموافقة
# ("نعم") في jarvis.py هي اللي بتحكم تنفيذها، مش السجل.

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG = os.path.join(BASE_DIR, "mcp", "servers.json")

# كلمات بتدل إن الأداة خطيرة (بتغيّر حاجة أو بتنفذ كود) — عربي/إنجليزي.
_DANGEROUS_WORDS = (
    "delete", "remove", "write", "create", "execute", "run", "update",
    "move", "rename", "chmod", "install", "kill", "terminate",
    "مسح", "حذف", "كتابة", "إنشاء", "انشاء", "تنفيذ", "تشغيل",
    "تعديل", "نقل", "تثبيت",
)


def is_dangerous_tool(name, description=""):
    """True لو اسم الأداة أو وصفها فيه كلمة خطيرة (مسح/كتابة/تنفيذ...).
    الأدوات اللي اسمها read/get/list/search/fetch بس بتبقى آمنة."""
    text = f"{name or ''} {description or ''}".lower()
    return any(w in text for w in _DANGEROUS_WORDS)


def load_servers_config(path=None):
    """يقرأ servers.json ويرجّع إدخالات السيرفرات المفعّلة بس.
    ملف مش موجود أو مكسور = قايمة فاضية، من غير ما يوقّع البرنامج."""
    full = path or DEFAULT_CONFIG
    try:
        with open(full, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:  # noqa: BLE001 - الإعدادات مش لازم توقّع البرنامج
        return []
    servers = data.get("servers") or []
    return [s for s in servers
            if isinstance(s, dict) and s.get("enabled") and s.get("command")]


class ToolRegistry:
    """سجل أدوات جارفيس من MCP: الاسم -> {server, description, dangerous}."""

    def __init__(self):
        self.tools = {}

    def register(self, server_name, tools):
        """يسجّل أدوات سيرفر: tools = قايمة {name, description, inputSchema}."""
        for tool in tools or []:
            name = tool.get("name")
            if not name:
                continue
            self.tools[name] = {
                "server": server_name,
                "description": tool.get("description", ""),
                "inputSchema": tool.get("inputSchema", {}),
                "dangerous": is_dangerous_tool(name, tool.get("description", "")),
            }

    def discover(self, client, server_name):
        """يكتشف أدوات سيرفر من عميل MCP شغال ويسجّلها. بيرجّع عدد الأدوات."""
        try:
            tools = client.list_tools()
        except Exception:  # noqa: BLE001 - سيرفر ميت = صفر أدوات، مش crash
            tools = []
        self.register(server_name, tools)
        return len(tools)

    def is_dangerous(self, name):
        """True لو الأداة خطيرة (أو مش متسجلة أصلًا — fail closed)."""
        entry = self.tools.get(name)
        if entry is None:
            return True
        return bool(entry["dangerous"])

    def server_for(self, name):
        """اسم السيرفر اللي فيه الأداة — أو None لو مش متسجلة."""
        entry = self.tools.get(name)
        return entry["server"] if entry else None

    def list_tools(self):
        """قايمة (الاسم، الوصف، خطيرة؟) لكل الأدوات المسجلة."""
        return [{"name": name, "description": e["description"],
                 "server": e["server"], "dangerous": e["dangerous"]}
                for name, e in sorted(self.tools.items())]

    def to_tools_json(self):
        """نفس أسلوب skills/tools.json — قايمة أدوات جارفيس الكلية."""
        return {"tools": self.list_tools()}
