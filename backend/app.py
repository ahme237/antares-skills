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
#   POST /ask      — {"q": "I am Ahmed"}  → إجابة من knowledge.txt (لازم هيدر X-Jarvis-Token)
#   POST /command  — {"command": "افتح يوتيوب"} — أوامر آمنة بس، والخطيرة بترجع 403 (لازم هيدر X-Jarvis-Token)
#   GET  /sites    — قايمة المواقع اللي اتعملت في sites/
# التوكن بيتولّد عند التشغيل وبيتحفظ في backend/.token (في .gitignore) وبيتطبع
# مرة واحدة. كل طلب /command بيتسجل في backend/access.log (وقت + أمر + كود الرد).
# فحص Origin بيتعمل بس لو الهيدر موجود ومش localhost. للاختبارات:
# JARVIS_NO_AUTH=1 بيلغي فحص التوكن (انظر TESTING.md).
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
import secrets
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# استيراد منطق المعرفة من jarvis.py من غير ما نشغّل الحلقة الرئيسية
import jarvis  # noqa: E402
from webdev import list_sites  # noqa: E402

HOST = "127.0.0.1"  # محلي بس — لا تغيّرها من غير فهم.
MAX_BODY_BYTES = 1_000_000  # حد أقصى لحجم جسم الطلب: 1 ميجا.

# ---------- المصادقة (V2-M1) ----------
# توكن سري بيتولّد عند أول تشغيل وبيتحفظ في backend/.token (في .gitignore،
# ومش بيترفع GitHub أبدًا) وبيتطبع مرة واحدة عند التشغيل. كل طلب لـ /ask
# و/command لازم يبعت هيدر:  X-Jarvis-Token: <التوكن>
# من غيره → 401. /health و/sites مفتوحين (مفيهومش تنفيذ أوامر).
# للاختبارات بس: JARVIS_NO_AUTH=1 بيلغي فحص التوكن (والاختبارات القديمة
# في tests/test_round2.py بتشتغل بيه لحد ما تتحدّث تبعت التوكن).
# فحص Origin: بيتعمل بس لو هيدر Origin موجود أصلًا — لو موجود ومش localhost
# (127.0.0.1/localhost) الطلب بيترفض 403. غياب Origin مسموح (curl مثلًا).
# ملحوظة: التوكن هو الضمان الأساسي؛ فحص Origin طبقة تانية بس، لأن أي برنامج
# محلي يقدر يزوّر Origin — من غير التوكن مفيش تنفيذ.
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(_BACKEND_DIR, ".token")
ACCESS_LOG = os.path.join(_BACKEND_DIR, "access.log")


def _load_or_create_token():
    """يرجّع التوكن: من backend/.token لو موجود، وإلا بيولّد واحد جديد
    (secrets.token_hex) ويحفظه بصلاحيات 0600."""
    try:
        with open(TOKEN_PATH, encoding="utf-8") as f:
            token = f.read().strip()
        if token:
            return token
    except OSError:
        pass
    token = secrets.token_hex(16)
    try:
        with open(TOKEN_PATH, "w", encoding="utf-8") as f:
            f.write(token + "\n")
        try:
            os.chmod(TOKEN_PATH, 0o600)
        except OSError:
            pass
    except OSError:
        pass
    return token


def _auth_enabled():
    """التوكن مطلوب دائمًا، إلا لو JARVIS_NO_AUTH=1 (للاختبارات بس)."""
    return os.environ.get("JARVIS_NO_AUTH") != "1"


def _check_auth(handler):
    """True لو الطلب مصادق عليه (أو المصادقة متعطلة للاختبارات)."""
    if not _auth_enabled():
        return True
    given = handler.headers.get("X-Jarvis-Token")
    if not given:
        return False
    return secrets.compare_digest(given, _load_or_create_token())


def _check_origin(handler):
    """True لو مفيش Origin، أو Origin من localhost. أي Origin تاني → False."""
    origin = handler.headers.get("Origin")
    if not origin:
        return True
    try:
        host = urlparse(origin).hostname or ""
    except Exception:  # noqa: BLE001
        return False
    return host in ("localhost", "127.0.0.1", "::1")


def _log_command(cmd, status):
    """يسجّل كل طلب /command في backend/access.log (في .gitignore):
    وقت UTC، الأمر، وكود الرد. الفشل في الكتابة مش بيوقّع الطلب."""
    try:
        ts = datetime.now(timezone.utc).isoformat()
        line = f"{ts}\t{status}\t{(cmd or '').replace(chr(9), ' ').replace(chr(10), ' ')}\n"
        with open(ACCESS_LOG, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


# ---------- تطبيع النص العربي (V2-M8) ----------
# نفس فكرة التطبيع لازم تتطبق في commands.py (مش في نطاق تعديلي هنا —
# ملحوظة للـ parent): الهمزات والتشكيل والتطويل بتفوت الفلتر لو اتقارنت خام.
_HAMZA_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ؤ": "و", "ئ": "ي",
})
_ARABIC_DIACRITICS = "".join(chr(c) for c in range(0x064B, 0x0653)) + "ـ"


def normalize_arabic(text):
    """يطبّع نصًا عربيًا/إنجليزيًا قبل أي فحص:
    همزات (أ/إ/آ → ا، ؤ → و، ئ → ي)، إزالة التشكيل والتطويل،
    حروف صغيرة، ومسافة واحدة بين الكلمات. فـ «غير الإعدادات» و«إحذف ملف»
    بيطابقوا نفس قواعد «غير الاعدادات» و«احذف ملف»."""
    text = (text or "").translate(_HAMZA_MAP)
    text = "".join(ch for ch in text if ch not in _ARABIC_DIACRITICS)
    return " ".join(text.lower().split())


# كلمات خطيرة مرفوضة في /command — الباك-إند مش بينفذها أبدًا.
# دي كلمات كاملة (tokens) مش نص خام: "delete" ككلمة مش "deleted" جوّه كلمة تانية.
_DANGEROUS_TOKENS = {
    "delete", "remove", "uninstall",
    "امسح", "احذف", "حذف",
    "ثبت", "تثبيت", "install",
    "تهيئة", "shutdown", "reboot", "اطفئ",
}
# عبارات خطيرة متعددة الكلمات (بعد التطبيع: حروف صغيرة ومسافة واحدة).
# ملحوظة: "change the system settings" موجودة صراحةً — "the" الزايدة كانت
# بتفوّت "change system settings" قبل التطبيع (V2-M8).
_DANGEROUS_PHRASES = {
    "غير اعدادات", "عدل الاعدادات", "غير الاعدادات",
    "change system settings", "change the system settings", "change settings",
    "اعادة تشغيل", "إعادة تشغيل", "restart",
    "افتح الاعدادات", "افتح الإعدادات",
    "format disk", "format drive", "format c", "format d",
}


def _tokens(text):
    """كلمات النص (عربي أو إنجليزي) بعد التطبيع — الهمزات والتشكيل
    مبتفرّقش: «إحذف» و«احذف» نفس الكلمة هنا."""
    return re.findall(r"[\w\u0600-\u06ff]+", normalize_arabic(text))


def _normalized(text):
    """النص مطبّع (همزات/تشكيل/مسافات) — لمطابقة العبارات."""
    return normalize_arabic(text)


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
    # العبارات نفسها بتتطبّع قبل المقارنة (همزة «إعادة» ≠ «اعادة» خامًا).
    if any(normalize_arabic(p) in norm for p in _DANGEROUS_PHRASES):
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

    def _guard(self, path):
        """فحص المصادقة والـ Origin وContent-Type لـ /ask و/command.
        يرجّع (كود، رسالة) لو الطلب مرفوض، وإلا None.
        الترتيب: التوكن أولًا (401) → Origin مش localhost (403) →
        Content-Type مش JSON (400)."""
        if not _check_auth(self):
            return 401, {"error": "missing or wrong X-Jarvis-Token header. "
                                  "See backend/.token (generated at startup)."}
        if not _check_origin(self):
            return 403, {"error": "Origin not allowed — backend accepts localhost only."}
        ctype = self.headers.get("Content-Type")
        if ctype is not None and not ctype.split(";")[0].strip().lower() == "application/json":
            return 400, {"error": "Content-Type must be application/json"}
        return None

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except ValueError:
            self._send(400, {"error": "invalid Content-Length header"})
            return
        if path in ("/ask", "/command"):
            guard = self._guard(path)
            if guard is not None:
                code, body = guard
                if path == "/command":
                    _log_command(str(data.get("command", "")), code)
                self._send(code, body)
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
                _log_command(cmd, 400)
                self._send(400, {"error": "send {\"command\": \"...\"}"})
                return
            if is_dangerous_command(cmd):
                # مرفوضة تمامًا — الباك-إند مش بيسأل حتى عن موافقة، بيرفض على طول.
                _log_command(cmd, 403)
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
                _log_command(cmd, 500)
                self._send(500, {"error": str(e)})
                return
            if not handled:
                # أمر مش مفهوم أو مش مسموح في الباك-إند — مش 200.
                _log_command(cmd, 400)
                self._send(400, {"error": "command not allowed or not understood via the backend",
                                 "command": cmd, "handled": False})
                return
            _log_command(cmd, 200)
            self._send(200, {"command": cmd, "handled": True, "lang": lang})
        else:
            self._send(404, {"error": "not found. Try /health, /ask, /command, /sites"})

    def log_message(self, *args):  # سكوت في التيرمينال — مش عايزين زحمة
        pass


def main():
    port = int(os.environ.get("JARVIS_PORT", "8000"))
    token = _load_or_create_token()
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"Jarvis backend running on http://{HOST}:{port}  (endpoints: /health /ask /command /sites)")
    print("اضغط Ctrl+C عشان توقفه. الباك-إند محلي بس — مش متاح من النت.")
    print("توكن الباك-إند (بيظهر مرة واحدة عند التشغيل — احفظه، وبيتحفظ في backend/.token):")
    print(f"  X-Jarvis-Token: {token}")
    print("  كل طلب لـ /ask و/command لازم يبعت الهيدر ده — من غيره 401.")
    print("  سجل الأوامر: backend/access.log — للاختبارات: JARVIS_NO_AUTH=1 بيلغي التوكن.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
