# backend/app.py — باك-إند صغير لجارفيس (مكتبة قياسية بس، من غير Flask/FastAPI)
# بصراحة: ده API محلي بسيط على جهازك، مش سيرفر إنتاج ولا نموذج ذكاء اصطناعي.
# بيشغّل نفس منطق جارفيس: إجابة من knowledge.txt، وأوامر آمنة بس.
# الأوامر الخطيرة مرفوضة هنا تمامًا — حتى لو اتبعتت للـ API.
# الباك-إند مربوط على 127.0.0.1 بس — مش متاح من النت ولا من الشبكة المحلية.
#
# التشغيل على ويندوز (من مجلد jarvis-v1):
#   python backend/app.py
# وبعدين افتح في المتصفح: http://localhost:8000/health
#
# الـ endpoints:
#   GET  /health   — {"status": "ok"}
#   POST /ask      — {"q": "I am Ahmed"}  → إجابة من knowledge.txt
#   POST /command  — {"command": "افتح يوتيوب"} — أوامر آمنة بس، والخطيرة بترجع 403
#   GET  /sites    — قايمة المواقع اللي اتعملت في sites/
#
# إصلاحات الجولة 2 (M2):
# - الفلتر القديم كان مطابقة نصية (substring): "install app" و"احذف ملف" كانوا
#   بيعدّوا، و"format" كانت بتحجب كلام بريء زي "my format". الفلتر الجديد
#   بيحلّل الكلمات (tokens) والعبارات، مش نص خام.
# - Content-Length غير صالح (زي "abc") كان بيوقّع الطلب بلا أي رد — دلوقتي
#   بيرجع 400 نظيف، والسيرفر بيكمل شغال.
# - /command كانت بترجع 200 حتى لو الأمر مش مفهوم (handled=false) — دلوقتي
#   الأمر غير المفهوم بيرجع 400، والآمن بس بيرجع 200.

import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# استيراد منطق المعرفة من jarvis.py من غير ما نشغّل الحلقة الرئيسية
import jarvis  # noqa: E402
from webdev import list_sites  # noqa: E402

HOST = "127.0.0.1"  # محلي بس — لا تغيّرها من غير فهم.
MAX_BODY_BYTES = 1_000_000  # حد أقصى لحجم جسم الطلب: 1 ميجا.

# كلمات خطيرة مرفوضة في /command — الباك-إند مش بينفذها أبدًا.
# دي كلمات كاملة (tokens) مش نص خام: "delete" ككلمة مش "deleted" جوّه كلمة تانية.
_DANGEROUS_TOKENS = {
    "delete", "remove", "uninstall",
    "امسح", "احذف", "حذف",
    "ثبت", "تثبيت", "install",
    "تهيئة", "shutdown", "reboot", "اطفئ",
}
# عبارات خطيرة متعددة الكلمات (بعد التطبيع: حروف صغيرة ومسافة واحدة).
_DANGEROUS_PHRASES = {
    "غير اعدادات", "عدل الاعدادات", "غير الاعدادات",
    "change system settings", "change settings",
    "اعادة تشغيل", "إعادة تشغيل", "restart",
    "افتح الاعدادات", "افتح الإعدادات",
    "format disk", "format drive", "format c", "format d",
}


def _tokens(text):
    """كلمات النص (عربي أو إنجليزي) بحروف صغيرة."""
    return re.findall(r"[\w\u0600-\u06ff]+", (text or "").lower())


def _normalized(text):
    """النص بحروف صغيرة ومسافات واحدة — لمطابقة العبارات."""
    return " ".join(_tokens(text))


def is_dangerous_command(cmd):
    """يرجّع True لو الأمر خطير ومرفوض في الباك-إند.
    - كلمة خطيرة كاملة (install / delete / امسح / احذف / ثبت ...)
    - أو عبارة خطيرة (غير اعدادات / change settings / افتح الاعدادات ...)
    - أو format بس لو جاي كفعل أمر (أول كلمة) أو مع قرص/فلاشة.
    "my format" (format كاسم) مش خطيرة — عشان كده format مش في قايمة الكلمات."""
    text = cmd or ""
    toks = set(_tokens(text))
    if toks & _DANGEROUS_TOKENS:
        return True
    norm = _normalized(text)
    if any(p in norm for p in _DANGEROUS_PHRASES):
        return True
    # format: خطر بس كفعل أمر ("format c:" / "format disk") مش كاسم ("my format").
    if toks and "format" in toks:
        first = _tokens(text)[0] if _tokens(text) else ""
        if first == "format":
            return True
        if toks & {"disk", "drive", "قرص", "فلاشة", "usb", "c", "d", "e"}:
            return True
    return False


def _pairs():
    return jarvis.load_knowledge()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        """يقرأ جسم JSON. لو Content-Length غير صالح أو كبير أو سالب،
        بيرفع ValueError — وdo_POST بتحوّلها لـ 400 بدل ما الطلب يقع بلا رد."""
        raw_length = self.headers.get("Content-Length")
        if raw_length is None or raw_length.strip() == "":
            return {}
        try:
            length = int(raw_length.strip())
        except ValueError:
            raise ValueError("invalid Content-Length")
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError("invalid Content-Length")
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def do_GET(self):  # noqa: N802 - اسم مطلوب من http.server
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, {"status": "ok", "service": "jarvis-v1-backend"})
        elif path == "/sites":
            self._send(200, {"sites": list_sites()})
        else:
            self._send(404, {"error": "not found. Try /health, /ask, /command, /sites"})

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except ValueError:
            self._send(400, {"error": "invalid Content-Length header"})
            return
        if path == "/ask":
            q = str(data.get("q", "")).strip()
            if not q:
                self._send(400, {"error": "send {\"q\": \"your question\"}"})
                return
            answer = jarvis.find_answer(_pairs(), q)
            self._send(200, {"q": q, "answer": answer,
                             "found": answer is not None,
                             "lang": jarvis.detect_lang(q)})
        elif path == "/command":
            cmd = str(data.get("command", "")).strip()
            if not cmd:
                self._send(400, {"error": "send {\"command\": \"...\"}"})
                return
            if is_dangerous_command(cmd):
                # مرفوضة تمامًا — الباك-إند مش بيسأل حتى عن موافقة، بيرفض على طول.
                self._send(403, {"error": "dangerous commands are not allowed via the backend",
                                 "command": cmd})
                return
            # الأوامر الآمنة بس — وبتتنفذ من غير إدخال تفاعلي (مفيش سؤال موافقة هنا).
            lang = jarvis.detect_lang(cmd)
            # input_func وهمية: لو أمر خطير اتسرب بالغلط، هترجع "لا" وتلغي.
            handled = False
            try:
                from commands import handle_command
                handled = handle_command(cmd, lang, lambda prompt="": "لا")
            except Exception as e:  # noqa: BLE001
                self._send(500, {"error": str(e)})
                return
            if not handled:
                # أمر مش مفهوم أو مش مسموح في الباك-إند — مش 200.
                self._send(400, {"error": "command not allowed or not understood via the backend",
                                 "command": cmd, "handled": False})
                return
            self._send(200, {"command": cmd, "handled": True, "lang": lang})
        else:
            self._send(404, {"error": "not found. Try /health, /ask, /command, /sites"})

    def log_message(self, *args):  # سكوت في التيرمينال — مش عايزين زحمة
        pass


def main():
    port = int(os.environ.get("JARVIS_PORT", "8000"))
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"Jarvis backend running on http://{HOST}:{port}  (endpoints: /health /ask /command /sites)")
    print("اضغط Ctrl+C عشان توقفه. الباك-إند محلي بس — مش متاح من النت.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
