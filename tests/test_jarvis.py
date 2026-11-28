# tests/test_jarvis.py — اختبارات جارفيس v1
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# كل اختبار بيأكد سلوك حقيقي، مش مجرد "الكود موجود".
# قاعدة ذهبية (H5): الاختبارات معزولة — بتكتب في tmp_path بس،
# وبترجّع أي حالة عامة (LOG_PATH / webdev.BASE) بعدها.
# عمرها ما بتكتب في sites/ الحقيقية ولا في model.npz الحقيقي،
# وعمرها ما بتمسح مجلد sites/ كله — بس الموقع اللي هي عملته.

import csv
import json
import os
import sys
import threading
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import commands  # noqa: E402
import jarvis  # noqa: E402
import webdev  # noqa: E402
from commands import handle_command  # noqa: E402
from webdev import create_site, list_sites  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_knowledge_has_15_pairs():
    # العدد: 16 من knowledge.txt + 25 من حزمة المعرفة السيبرانية
    # + 20 من دروس وضع المحاضر + 20 من المعرفة التسويقية + 5 من معرفة المنافسين = 86.
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 86, f"expected 86 Q&As (16 base + 25 cyber + 20 lecturer + 20 marketing + 5 competitors), got {len(pairs)}"
    questions = [q for q, _ in pairs]
    assert any("I am Ahmed" in q for q in questions)
    assert any("جارفيس" in q or "Jarvis" in q for q in questions)
    assert any("pentest" in q.lower() for q in questions)
    assert any("CCNA" in q for q in questions)


def test_find_answer_arabic_and_english():
    pairs = jarvis.load_knowledge()
    assert jarvis.find_answer(pairs, "I am Ahmed") == "أنا أحمد. (I am Ahmed = أنا أحمد)"
    assert jarvis.find_answer(pairs, "ما اسمك؟") is not None
    assert jarvis.find_answer(pairs, "سؤال مش موجود خالص") is None


def test_find_answer_no_false_positives():
    # H9: كلمة واحدة مشتركة مش كفاية — لازم كلمتين محتوى أو تشابه عالي.
    pairs = jarvis.load_knowledge()
    assert jarvis.find_answer(pairs, "ازاي افتح يوتيوب؟") is None, \
        "must not return the English-study answer for a YouTube question"
    assert jarvis.find_answer(pairs, "I am") is None, \
        "'I am' alone must not return 'أنا أحمد'"
    assert jarvis.find_answer(pairs, "am") is None
    assert jarvis.find_answer(pairs, "ازاي اذاكر انجليزي؟") is not None
    assert jarvis.find_answer(pairs, "I am Ahmed") == "أنا أحمد. (I am Ahmed = أنا أحمد)"


def test_bilingual_detection():
    assert jarvis.detect_lang("ما اسمك؟") == "ar"
    assert jarvis.detect_lang("Hello") == "en"
    assert jarvis.detect_lang("I am Ahmed") == "en"
    assert jarvis.is_wake("جارفيس")
    assert jarvis.is_wake("jarvis")
    assert not jarvis.is_wake("hello")


def test_requirements_are_pinned_and_uncommented():
    # C1: requirements.txt لازم يثبّت numpy وpytest وpyautogui بإصدارات مثبّتة.
    lines = [l.strip() for l in Path(ROOT, "requirements.txt").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.strip().startswith("#")]
    joined = "\n".join(lines)
    assert "numpy==" in joined
    assert "pytest==" in joined
    assert "pyautogui==" in joined


def test_license_exists_and_is_mit():
    text = Path(ROOT, "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in text
    assert "Ahmed Hamdy Mehran Ali" in text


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
    assert commands.LAST_OUTCOME == {"intent": "delete_file", "success": False}


def test_dangerous_command_runs_only_with_yes(tmp_path, monkeypatch):
    # نفس الأمر مع "نعم": بس ساعتها يتنفذ — والمسح من مجلد المشروع (BASE_DIR)
    # مش من مجلد التشغيل: بنغيّر cwd لمجلد مؤقت عشان نتأكد.
    monkeypatch.chdir(tmp_path)
    victim = Path(commands.BASE_DIR) / "delete-me-test-only.txt"
    victim.write_text("bye", encoding="utf-8")
    try:
        handled = handle_command("امسح ملف delete-me-test-only.txt", "ar", lambda prompt="": "نعم")
        assert handled is True
        assert not victim.exists(), "approved delete did not run"
        assert commands.LAST_OUTCOME == {"intent": "delete_file", "success": True}
    finally:
        victim.unlink(missing_ok=True)


def test_dangerous_command_never_deletes_outside_project_dir(tmp_path, monkeypatch):
    # H2: ملف برّه مجلد المشروع ميمسحش حتى بـ "نعم" — المسح مقيد بـ BASE_DIR.
    monkeypatch.chdir(tmp_path)
    victim = tmp_path / "outside.txt"
    victim.write_text("not yours", encoding="utf-8")
    handled = handle_command("امسح ملف outside.txt", "ar", lambda prompt="": "نعم")
    assert handled is True
    assert victim.exists(), "delete escaped the project directory!"


def test_dangerous_command_never_deletes_protected_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    handled = handle_command("امسح ملف jarvis.py", "ar", lambda prompt="": "نعم")
    assert handled is True  # اتعاملنا مع الأمر، بس بالرفض — مش بالمسح
    assert Path(commands.BASE_DIR, "jarvis.py").exists()
    assert commands.LAST_OUTCOME == {"intent": "delete_file", "success": False}


def test_protected_files_case_and_trailing_dot_bypass(tmp_path, monkeypatch):
    # H1: ويندوز بيتجاهل حالة الحروف والنقط/المسافات الزايدة في الآخر.
    monkeypatch.chdir(tmp_path)
    for name in ("JARVIS.PY", "jarvis.py.", "Jarvis.Py ", "JARVIS.PY."):
        handled = handle_command(f"امسح ملف {name}", "ar", lambda prompt="": "نعم")
        assert handled is True
        assert Path(commands.BASE_DIR, "jarvis.py").exists(), f"{name} bypassed protection!"
        assert commands.LAST_OUTCOME["success"] is False


def test_protected_files_cover_whole_project(tmp_path, monkeypatch):
    # H2: كل ملفات المشروع محمية — مش 8 أسماء بس.
    monkeypatch.chdir(tmp_path)
    for name, real_path in (
        ("app.py", Path(ROOT, "backend", "app.py")),
        ("model.py", Path(ROOT, "neural_net", "model.py")),
        ("train.py", Path(ROOT, "neural_net", "train.py")),
        ("retrain.py", Path(ROOT, "neural_net", "retrain.py")),
        ("intents.csv", Path(ROOT, "neural_net", "data", "intents.csv")),
        ("model.npz", Path(ROOT, "neural_net", "model.npz")),
        (".gitignore", Path(ROOT, ".gitignore")),
        ("TESTING.md", Path(ROOT, "TESTING.md")),
        ("test_jarvis.py", Path(ROOT, "tests", "test_jarvis.py")),
        ("learn_skill.py", Path(ROOT, "skills", "learn_skill.py")),
        ("tools.json", Path(ROOT, "skills", "tools.json")),
    ):
        assert real_path.exists(), f"fixture missing: {real_path}"
        handled = handle_command(f"امسح ملف {name}", "ar", lambda prompt="": "نعم")
        assert handled is True
        assert real_path.exists(), f"{name} was deleted!"
        assert commands.LAST_OUTCOME["success"] is False


def test_webdev_creates_site(tmp_path, monkeypatch):
    # H5: الموقع بيتعمل في مجلد مؤقت (webdev.BASE متعاد توجيهه) مش في sites/ الحقيقية.
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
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
    assert not Path(ROOT, "sites", "mysite").exists(), "test polluted the real sites/ folder!"


def test_webdev_escapes_title_and_confirms_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("esc", title='<script>alert("x")</script>')
    with open(os.path.join(folder, "index.html"), encoding="utf-8") as f:
        html = f.read()
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    # كتابة فوق موقع موجود من غير تأكيد: مرفوضة، والمحتوى القديم محفوظ.
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write("MY EDITS — keep me")
    again = create_site("esc")
    assert again == folder
    assert Path(folder, "index.html").read_text(encoding="utf-8") == "MY EDITS — keep me"
    # بتأكيد "نعم": الكتابة مسموحة.
    again = create_site("esc", confirm_func=lambda prompt="": "نعم")
    assert "MY EDITS" not in Path(folder, "index.html").read_text(encoding="utf-8")


def test_site_name_extraction_english():
    # H8: "create site mysite" لازم تطلع "mysite" مش "create".
    assert jarvis._extract_site_name("create site mysite") == "mysite"
    assert jarvis._extract_site_name("create a site blog") == "blog"
    assert jarvis._extract_site_name("new_site mysite") == "mysite"
    assert jarvis._extract_site_name("new site blog") == "blog"
    assert jarvis._extract_site_name("اعمل موقع mysite") == "mysite"
    assert jarvis._extract_site_name("اعمل موقع") is None


def test_handle_webdev_creates_english_site(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    assert jarvis.handle_webdev("create site mysite", "en", lambda prompt="": "نعم") is True
    assert "mysite" in list_sites()
    assert "create" not in list_sites(), "site was created with the verb as its name!"


def test_main_loop_wake_arabic_english_safe_dangerous_and_exit(capsys, tmp_path, monkeypatch):
    # محاكاة جلسة كاملة بإدخال جاهز (من غير تفاعل حقيقي) — كله في tmp_path.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    log = tmp_path / "logs" / "learning_log.csv"
    monkeypatch.setattr(jarvis, "LOG_PATH", str(log))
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
    assert os.path.isfile(tmp_path / "sites" / "mysite" / "index.html")
    assert not Path(ROOT, "sites", "mysite").exists(), "test polluted the real sites/ folder!"
    assert "مع السلامة" in out
    # H4: السجل في tmp بس، بالنية الحقيقية، والرفض success=no.
    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    by_text = {r["text"]: r for r in rows}
    assert by_text["الساعة كام"]["intent"] == "tell_time"
    assert by_text["الساعة كام"]["success"] == "yes"
    assert by_text["امسح ملف test-delete-me.txt"]["intent"] == "delete_file"
    assert by_text["امسح ملف test-delete-me.txt"]["success"] == "no"
    assert all(r["intent"] != "command" for r in rows)


def test_help_command_lists_stop_and_exit(capsys):
    inputs = iter(["جارفيس", "مساعدة", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "قف" in out
    assert "اخرج" in out
    assert "اعمل موقع" in out


def test_stop_during_approval_sleeps_jarvis(capsys, tmp_path, monkeypatch):
    # (قف) أثناء سؤال الموافقة بتنيّم جارفيس — مش بتلغي الأمر بس.
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "logs" / "learning_log.csv"
    monkeypatch.setattr(jarvis, "LOG_PATH", str(log))
    inputs = iter(["جارفيس", "امسح ملف x.txt", "قف", "الساعة كام", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "نايم" in out
    assert "الساعة دلوقتي" not in out, "Jarvis answered while asleep after stop-during-approval"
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
    print("pytest غير مستعمل هنا — التشغيل اليدوي بيحتاج pytest. شغّل: python -m pytest tests/ -v")
    print("لو pytest مش مثبّت: pip install pytest")
    sys.exit(2)
