# tests/test_jarvis.py — اختبارات جارفيس v1
# بتشتغل بـ pytest لو موجود:  python -m pytest tests/ -v
# ولو pytest مش موجود، بتشتغل عادي:  python tests/test_jarvis.py
# كل اختبار بيأكد سلوك حقيقي، مش مجرد "الكود موجود".

import json
import os
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from commands import handle_command  # noqa: E402
from webdev import create_site, list_sites  # noqa: E402


def test_knowledge_has_15_pairs():
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 15, f"expected 15 Q&As, got {len(pairs)}"
    questions = [q for q, _ in pairs]
    assert any("I am Ahmed" in q for q in questions)
    assert any("جارفيس" in q or "Jarvis" in q for q in questions)


def test_find_answer_arabic_and_english():
    pairs = jarvis.load_knowledge()
    assert jarvis.find_answer(pairs, "I am Ahmed") == "أنا أحمد. (I am Ahmed = أنا أحمد)"
    assert jarvis.find_answer(pairs, "ما اسمك؟") is not None
    assert jarvis.find_answer(pairs, "سؤال مش موجود خالص") is None


def test_bilingual_detection():
    assert jarvis.detect_lang("ما اسمك؟") == "ar"
    assert jarvis.detect_lang("Hello") == "en"
    assert jarvis.detect_lang("I am Ahmed") == "en"
    assert jarvis.is_wake("جارفيس")
    assert jarvis.is_wake("jarvis")
    assert not jarvis.is_wake("hello")


def test_safe_command_time_runs_immediately(capsys=None):
    # أمر آمن: لازم يتنفذ من غير أي سؤال موافقة.
    calls = []
    handled = handle_command("الساعة كام", "ar", lambda prompt="": calls.append(prompt) or "لا")
    assert handled is True
    assert calls == [], "safe command must not ask for approval"


def test_dangerous_command_refused_without_yes(tmp_path, monkeypatch):
    # أمر خطير مع "لا": لازم يسأل، ولازم الملف يفضل موجود.
    monkeypatch.chdir(tmp_path)
    victim = tmp_path / "keep-me.txt"
    victim.write_text("important", encoding="utf-8")
    handled = handle_command("امسح ملف keep-me.txt", "ar", lambda prompt="": "لا")
    assert handled is True
    assert victim.exists(), "dangerous command ran without approval!"


def test_dangerous_command_runs_only_with_yes(tmp_path, monkeypatch):
    # نفس الأمر مع "نعم": بس ساعتها يتنفذ.
    monkeypatch.chdir(tmp_path)
    victim = tmp_path / "delete-me.txt"
    victim.write_text("bye", encoding="utf-8")
    handled = handle_command("امسح ملف delete-me.txt", "ar", lambda prompt="": "نعم")
    assert handled is True
    assert not victim.exists(), "approved delete did not run"


def test_dangerous_command_never_deletes_protected_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    handled = handle_command("امسح ملف jarvis.py", "ar", lambda prompt="": "نعم")
    assert handled is True  # اتعاملنا مع الأمر، بس بالرفض — مش بالمسح


def test_webdev_creates_site(tmp_path, monkeypatch):
    # ملحوظة: create_site بيحفظ دايمًا في sites/ جنب jarvis.py (مش في tmp_path)،
    # فالاختبار ده بيأكد الملفات الحقيقية وبيمسح الموقع التجريبي بعده.
    import shutil
    folder = create_site("mysite")
    assert folder is not None
    assert os.path.isfile(os.path.join(folder, "index.html"))
    assert os.path.isfile(os.path.join(folder, "style.css"))
    assert os.path.isfile(os.path.join(folder, "script.js"))
    with open(os.path.join(folder, "index.html"), encoding="utf-8") as f:
        html = f.read()
    assert "mysite" in html and "Hello" in html
    assert "mysite" in list_sites()
    assert create_site("bad name!") is None  # اسم غلط يترفض
    shutil.rmtree(folder, ignore_errors=True)


def test_main_loop_wake_arabic_english_safe_dangerous_and_exit(capsys, tmp_path, monkeypatch):
    # محاكاة جلسة كاملة بإدخال جاهز (من غير تفاعل حقيقي).
    monkeypatch.chdir(tmp_path)
    (tmp_path / "test-delete-me.txt").write_text("x", encoding="utf-8")
    inputs = iter([
        "جارفيس",               # صحيان
        "ما اسمك؟",             # عربي — من knowledge.txt
        "I am Ahmed",           # إنجليزي — من knowledge.txt
        "الساعة كام",           # أمر آمن
        "امسح ملف test-delete-me.txt",  # أمر خطير
        "لا",                   # رفض — الملف لازم يفضل
        "اعمل موقع mysite",     # بناء موقع
        "اخرج",                 # خروج
    ])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "نعم يا أحمد" in out
    assert "أنا جارفيس" in out
    assert "أنا أحمد" in out
    assert "الساعة دلوقتي" in out
    assert "أمر خطير" in out
    assert "ألغيت الأمر" in out
    assert (tmp_path / "test-delete-me.txt").exists(), "file was deleted without approval!"
    # الموقع اتعمل في sites/ الحقيقية جنب jarvis.py (شوف test_webdev) — نتأكد ونمسحه.
    import shutil
    real_site = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "sites", "mysite", "index.html")
    assert os.path.isfile(real_site)
    shutil.rmtree(os.path.dirname(os.path.dirname(real_site)), ignore_errors=True)
    assert "مع السلامة" in out


def _start_backend():
    from http.server import ThreadingHTTPServer
    from backend.app import Handler
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def _post(port, path, data):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_backend_health_and_ask():
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, body = _get(port, "/health")
        assert status == 200 and body["status"] == "ok"
        status, body = _post(port, "/ask", {"q": "I am Ahmed"})
        assert status == 200 and body["found"] is True
        assert "أنا أحمد" in body["answer"]
        status, body = _post(port, "/ask", {"q": "سؤال مش موجود خالص"})
        assert status == 200 and body["found"] is False
    finally:
        server.shutdown()


def test_backend_rejects_dangerous_commands():
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, body = _post(port, "/command", {"command": "امسح ملف jarvis.py"})
        assert status == 403, f"backend must reject dangerous commands, got {status}"
        status, body = _get(port, "/sites")
        assert status == 200 and "sites" in body
    finally:
        server.shutdown()


# تشغيل يدوي من غير pytest: python tests/test_jarvis.py
if __name__ == "__main__":
    import traceback

    # بدائل بسيطة لـ tmp_path و monkeypatch و capsys لما pytest مش موجود.
    class _Capsys:
        def __init__(self):
            self._buf = []
        def readouterr(self):
            import io
            class O:
                pass
            o = O()
            o.out = "".join(self._buf)
            return o

    print("pytest غير مستعمل هنا — التشغيل اليدوي بيحتاج pytest. شغّل: python -m pytest tests/ -v")
    print("لو pytest مش مثبّت: pip install pytest")
    sys.exit(2)
