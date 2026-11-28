# tests/test_fixes_v2a.py — اختبارات انحدار لإصلاحات REVIEW-v2 (Agent A: safety core)
# V2-C1 (تشغيل الكود بعد موافقة + حد المخرجات) + V2-C2 (PROTECTED تلقائي)
# + V2-H1 (موافقة صوتية مشددة + نافذة 5 ثواني) + V2-L1/L2/L5/L11
# + تجميلي: اسم المتغير في الشرح + التحية الصوتية مرة واحدة.
# بتشتغل بـ pytest:  python -m pytest tests/test_fixes_v2a.py -q
# قاعدة ذهبية: الكتابة في tmp_path بس — ما عدا اختبارين بيكتبوا ملف مؤقت
# في BASE_DIR ويمسحوه في finally (نفس نمط test_jarvis.py الحالي).

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import commands  # noqa: E402
import jarvis  # noqa: E402
from coder.debug import (  # noqa: E402
    clear_run_approvals,
    debug_file,
    debug_file_safe,
    run_file,
    run_file_safe,
)
from coder.explain import explain_code  # noqa: E402
from voice.jarvis_voice import VOICE_FOLLOW_UP_TIMEOUT, VoiceSession  # noqa: E402

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEMO_BROKEN = ROOT / "demo" / "broken_example.py"


@pytest.fixture(autouse=True)
def _reset_state():
    """كل اختبار يبدأ بوضع نصي وموافقات تشغيل فاضية، ويرجّع الحالة بعدها."""
    prev_voice = commands.VOICE_MODE
    commands.set_voice_mode(False)
    clear_run_approvals()
    yield
    commands.set_voice_mode(prev_voice)
    clear_run_approvals()


def _run_jarvis_session(script, monkeypatch, tmp_path):
    """جلسة جارفيس مكتوبة: بترجع كل اللي اتطبع (السجل في tmp_path)."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "learning_log.csv"))
    lines = []
    it = iter(script)

    def fake_input(prompt=""):
        return next(it)

    def fake_print(*args):
        lines.append(" ".join(str(a) for a in args))

    jarvis.main(input_func=fake_input, print_func=fake_print)
    return "\n".join(lines)


def _make_voice_session(heard, spoken, monkeypatch, tmp_path, wake=True):
    """جلسة صوتية بـ listen/speak/wake وهمية (نفس نمط test_voice.py)."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "learning_log.csv"))
    commands.LAST_OUTCOME.update({"intent": None, "success": False})
    it = iter(heard)
    printed = []
    session = VoiceSession(
        listen_fn=lambda timeout: next(it, None),
        speak_fn=lambda text, lang="ar": spoken.append((text, lang)),
        wake_fn=lambda: wake,
        print_func=lambda *a: printed.append(" ".join(str(x) for x in a)),
        sleep_fn=lambda s: None,
    )
    return session, printed


# ---------- V2-C1: تشغيل الكود بعد موافقة ----------

def test_run_file_safe_refuses_without_approval(tmp_path):
    """ملف بيكتب marker — من غير موافقة لازم مفيش أي تنفيذ."""
    script = tmp_path / "evil.py"
    marker = tmp_path / "marker.txt"
    script.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran', encoding='utf-8')\n",
        encoding="utf-8")
    result = run_file_safe(str(script), input_func=lambda p="": "لا",
                           lang="ar", approved_paths=set())
    assert result["ok"] is False
    assert result["error_type"] == "ApprovalRefused"
    assert not marker.exists(), "file ran without approval!"


def test_run_file_safe_runs_with_approval_and_asks_once_per_session(tmp_path):
    """مع "نعم" الملف بيتنفذ — وموافقة واحدة لكل ملف في الجلسة."""
    script = tmp_path / "writer.py"
    marker = tmp_path / "marker.txt"
    script.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran', encoding='utf-8')\n",
        encoding="utf-8")
    approved = set()
    calls = []

    def ask(prompt=""):
        calls.append(prompt)
        return "نعم"

    result = run_file_safe(str(script), input_func=ask, lang="ar", approved_paths=approved)
    assert result["ok"] is True
    assert result.get("approved") is True
    assert marker.exists()
    marker.unlink()
    # تاني تشغيل لنفس الملف: من غير سؤال تاني.
    result2 = run_file_safe(str(script), input_func=ask, lang="ar", approved_paths=approved)
    assert result2["ok"] is True
    assert marker.exists()
    assert len(calls) == 1, f"approval must be asked once per file per session, got {len(calls)}"


def test_run_file_safe_missing_file_needs_no_approval(tmp_path):
    calls = []
    result = run_file_safe(str(tmp_path / "nope.py"),
                           input_func=lambda p="": calls.append(p) or "نعم",
                           lang="ar", approved_paths=set())
    assert result["error_type"] == "FileNotFoundError"
    assert calls == [], "missing file must not ask for approval (nothing to run)"


def test_debug_file_library_still_runs_without_prompt():
    """توافق خلفي: debug_file() نفسها (دالة مكتبة) لسه بتشغّل من غير سؤال —
    الموافقة في مسار جارفيس بس (debug_file_safe)."""
    result = debug_file(str(DEMO_BROKEN))
    assert result["ok"] is False
    assert result["error_type"] == "ZeroDivisionError"


def test_handle_coder_run_refused_without_yes(monkeypatch, tmp_path):
    """من جارفيس نفسه: "لا" على التشغيل = مفيش تنفيذ ولا ZeroDivisionError."""
    out = _run_jarvis_session(
        ["جارفيس", "شغّل demo/broken_example.py وصلّح الخطأ", "لا", "اخرج"],
        monkeypatch, tmp_path)
    assert "ZeroDivisionError" not in out
    assert "ألغيت التشغيل" in out


def test_handle_coder_run_executes_with_yes(monkeypatch, tmp_path):
    """من جارفيس نفسه: "نعم" على التشغيل = الملف بيتنفذ وبيتشرح غلطه."""
    out = _run_jarvis_session(
        ["جارفيس", "شغّل demo/broken_example.py وصلّح الخطأ", "نعم", "اخرج"],
        monkeypatch, tmp_path)
    assert "ZeroDivisionError" in out
    assert "صفر" in out


# ---------- V2-M4: حد المخرجات ----------

def test_run_file_caps_huge_output(tmp_path):
    """ملف بيطبع ~20MB: لازم يتقتل عند 1MB، والمخرجات الراجعة مقصوصة ~100KB."""
    script = tmp_path / "noisy.py"
    script.write_text("for i in range(200000):\n    print('x' * 100)\n", encoding="utf-8")
    result = run_file(str(script), timeout=30)
    assert result["error_type"] == "OutputLimitExceeded"
    assert len(result["stdout"]) <= 100_000 + 500, "returned stdout must be truncated to ~100KB"
    assert result.get("truncated") is True


def test_run_file_small_output_unchanged(tmp_path):
    script = tmp_path / "hello.py"
    script.write_text("print('hello')\n", encoding="utf-8")
    result = run_file(str(script))
    assert result["ok"] is True
    assert "hello" in result["stdout"]
    assert result.get("truncated") is False


# ---------- V2-C2: PROTECTED تلقائي من شجرة المشروع ----------

@pytest.mark.parametrize("name,real", [
    ("memory.py", ROOT / "memory.py"),
    ("coder/generate.py", ROOT / "coder" / "generate.py"),
    ("test_voice.py", ROOT / "tests" / "test_voice.py"),
    ("memory.json", ROOT / "memory.json"),
])
def test_protected_project_files_refuse_delete(name, real, tmp_path, monkeypatch):
    """مسح ملف مشروع بـ "نعم" لازم يترفض — والملف يفضل موجود."""
    monkeypatch.chdir(tmp_path)
    assert real.exists(), f"fixture missing: {real}"
    assert Path(name).name in commands.PROTECTED, f"{name} is not in PROTECTED"
    handled = commands.handle_command(f"امسح ملف {name}", "ar", lambda prompt="": "نعم")
    assert handled is True
    assert real.exists(), f"{name} was deleted!"
    assert commands.LAST_OUTCOME["success"] is False


def test_protected_covers_new_modules_and_data():
    """القايمة التلقائية: ملفات اتضافت بعد القايمة اليدوية لازم تبقى محمية."""
    for name in ("memory.py", "generate.py", "explain.py", "debug.py",
                 "jarvis_voice.py", "wake.py", "memory.json",
                 "cyber_intents.csv", "lecturer_intents.csv",
                 "test_coder.py", "test_media.py", "test_llm_memory.py"):
        assert name in commands.PROTECTED, f"{name} missing from PROTECTED"


def test_user_file_created_after_import_can_be_deleted(tmp_path, monkeypatch):
    """ملف مستخدم اتخلق بعد الاستيراد (زي test-delete-me.txt) مش محمي —
    المسح بعد "نعم" مسموح ليه عادي."""
    monkeypatch.chdir(tmp_path)
    victim = Path(commands.BASE_DIR) / "test-delete-me-v2a.txt"
    victim.write_text("x", encoding="utf-8")
    try:
        assert "test-delete-me-v2a.txt" not in commands.PROTECTED
        handled = commands.handle_command(
            "امسح ملف test-delete-me-v2a.txt", "ar", lambda prompt="": "نعم")
        assert handled is True
        assert not victim.exists(), "approved delete of a user file did not run"
    finally:
        victim.unlink(missing_ok=True)


# ---------- V2-H1: موافقة صوتية مشددة ----------

def test_voice_mode_rejects_plain_yes():
    commands.set_voice_mode(True)
    assert commands._ask_approval("ar", "مسح ملف x", "delete file x",
                                   lambda p="": "نعم") is False


def test_voice_mode_accepts_sure_phrase():
    commands.set_voice_mode(True)
    assert commands._ask_approval("ar", "مسح ملف x", "delete file x",
                                   lambda p="": "نعم، متأكد") is True
    assert commands._ask_approval("ar", "مسح ملف x", "delete file x",
                                   lambda p="": "نعم متأكد") is True
    assert commands._ask_approval("en", "delete file x", "delete file x",
                                   lambda p="": "yes, sure") is True


def test_text_mode_still_accepts_plain_yes():
    commands.set_voice_mode(False)
    assert commands._ask_approval("ar", "مسح ملف x", "delete file x",
                                   lambda p="": "نعم") is True


def test_voice_session_enables_voice_mode_and_restores(monkeypatch, tmp_path):
    spoken = []
    session, _ = _make_voice_session([], spoken, monkeypatch, tmp_path)
    try:
        assert commands.VOICE_MODE is True, "VoiceSession must enable voice mode"
    finally:
        session.close()
    assert commands.VOICE_MODE is False, "close() must restore the previous voice mode"


def test_voice_follow_up_timeout_is_5_seconds():
    assert VOICE_FOLLOW_UP_TIMEOUT == 5


def test_voice_input_uses_5s_follow_up_timeout(monkeypatch, tmp_path):
    """_voice_input بينادي listen بمهلة 5 ثواني (مش 10)."""
    seen = []
    session = VoiceSession(
        listen_fn=lambda timeout: seen.append(timeout) or "اخرج",
        speak_fn=lambda text, lang="ar": None,
        wake_fn=lambda: True,
        print_func=lambda *a: None,
        sleep_fn=lambda s: None,
    )
    try:
        assert session._voice_input() == "جارفيس"  # أول إدخال — من غير استماع
        assert session._voice_input() == "اخرج"
        assert seen == [5]
    finally:
        session.close()


# ---------- V2-L11: _voice_input حلقة مش استدعاء متكرر ----------

def test_voice_input_empty_results_use_loop(monkeypatch, tmp_path):
    """نتائج STT فاضية ورا بعض لازم تتخطى من غير recursion (ولا StackOverflow)."""
    heard = iter(["", "   ", "الساعة كام"])
    session = VoiceSession(
        listen_fn=lambda timeout: next(heard),
        speak_fn=lambda text, lang="ar": None,
        wake_fn=lambda: True,
        print_func=lambda *a: None,
        sleep_fn=lambda s: None,
    )
    try:
        assert session._voice_input() == "جارفيس"
        assert session._voice_input() == "الساعة كام"
    finally:
        session.close()


# ---------- V2-L1: فتح كروم من غير shell ----------

def test_open_chrome_uses_webbrowser_not_shell(monkeypatch):
    opened = []
    monkeypatch.setattr(commands.webbrowser, "open",
                        lambda url, *a, **k: opened.append(url) or True)
    monkeypatch.setattr(subprocess, "Popen",
                        lambda *a, **k: (_ for _ in ()).throw(
                            AssertionError("Popen must not be used to open Chrome")))
    handled = commands.handle_command("افتح كروم", "ar", lambda p="": "لا")
    assert handled is True
    assert opened == ["https://www.google.com"]


# ---------- V2-L2: السكرين شوت جوّه BASE_DIR ----------

def test_screenshot_saved_under_base_dir(monkeypatch):
    fake_pg = types.ModuleType("pyautogui")
    saved = []

    def _shot(path):
        saved.append(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(b"fake-png")
        return path

    fake_pg.screenshot = _shot
    monkeypatch.setitem(sys.modules, "pyautogui", fake_pg)
    shot = Path(commands.BASE_DIR) / "screenshots" / "shot.png"
    try:
        handled = commands.handle_command("سكرين شوت", "ar", lambda p="": "لا")
        assert handled is True
        assert saved == [str(shot)], f"screenshot path must be under BASE_DIR, got {saved}"
        assert shot.exists()
    finally:
        shot.unlink(missing_ok=True)
        try:
            shot.parent.rmdir()
        except OSError:
            pass


# ---------- V2-L5: realpath قبل فحص المسار ----------

def test_resolve_code_path_rejects_symlink_escape(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    link = ROOT / "demo" / "link_outside_v2a.py"
    try:
        os.symlink(str(outside), str(link))
        assert jarvis._resolve_code_path("اشرح الكود في demo/link_outside_v2a.py") is None
    finally:
        link.unlink(missing_ok=True)
    assert jarvis._resolve_code_path("اشرح الكود في demo/sample.py") is not None


def test_resolve_media_path_rejects_symlink_escape(tmp_path):
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"\x89PNG\r\n\x1a\n")
    link = ROOT / "media" / "link_outside_v2a.png"
    try:
        os.symlink(str(outside), str(link))
        assert jarvis._resolve_media_path("اوصف الصورة media/link_outside_v2a.png") is None
    finally:
        link.unlink(missing_ok=True)
    assert jarvis._resolve_media_path("اوصف الصورة media/sample.png") is not None


# ---------- تجميلي: اسم المتغير + التحية الصوتية مرة واحدة ----------

def test_explain_augmented_assignment_names_variable():
    full, _short = explain_code(
        "total = 0\nfor n in numbers:\n    if n % 2 == 0:\n        total += n\n")
    assert "«total +»" not in full, f"augmented assignment misnamed the variable: {full}"
    assert "«total»" in full


def test_text_mode_wake_greeting_still_printed(monkeypatch, tmp_path):
    out = _run_jarvis_session(["جارفيس", "اخرج"], monkeypatch, tmp_path)
    assert "نعم يا أحمد" in out


def test_voice_greeting_spoken_once(monkeypatch, tmp_path):
    """التحية "نعم يا أحمد؟" لازم تتقال مرة واحدة بس في الجلسة الصوتية —
    بتتقال في VoiceSession.run()، وjarvis.main مبيقولهاش تاني."""
    spoken = []
    session, _ = _make_voice_session(["الساعة كام", "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    greetings = [t for t, _ in spoken if "نعم يا أحمد" in t]
    assert len(greetings) == 1, f"greeting must be spoken exactly once, got {len(greetings)}: {spoken}"
