# backend/app.py — باك-إند صغير لجارفيس (مكتبة قياسية بس، من غير Flask/FastAPI)
# بصراحة: ده API محلي بسيط على جهازك، مش سيرفر إنتاج ولا نموذج ذكاء اصطناعي.
# بيشغّل نفس منطق جارفيس: إجابة من knowledge.txt، وأوامر آمنة بس.
# الأوامر الخطيرة مرفوضة هنا تمامًا — حتى لو اتبعتت للـ API.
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

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# استيراد منطق المعرفة من jarvis.py من غير ما نشغّل الحلقة الرئيسية
import jarvis  # noqa: E402
from webdev import list_sites  # noqa: E402

# كلمات خطيرة مرفوضة في /command — الباك-إند مش بينفذها أبدًا.
DANGEROUS_WORDS = ("امسح", "delete", "ثبت برنامج", "install program",
                   "غير اعدادات", "change system settings", "format", "rm ")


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
        length = int(self.headers.get("Content-Length") or 0)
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
        data = self._read_json()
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
            if any(w in cmd.lower() or w in cmd for w in DANGEROUS_WORDS):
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
            self._send(200, {"command": cmd, "handled": handled, "lang": lang})
        else:
            self._send(404, {"error": "not found. Try /health, /ask, /command, /sites"})

    def log_message(self, *args):  # سكوت في التيرمينال — مش عايزين زحمة
        pass


def main():
    port = int(os.environ.get("JARVIS_PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Jarvis backend running on http://127.0.0.1:{port}  (endpoints: /health /ask /command /sites)")
    print("اضغط Ctrl+C عشان توقفه. الباك-إند محلي بس — مش متاح من النت.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
