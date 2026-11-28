# tests/test_coder.py — اختبارات مساعد المبرمج (coder/)
# شرح + تصحيح + توليد + فحص أمني دفاعي. بتشتغل بـ pytest: python -m pytest tests/ -q
# قاعدة ذهبية (H5): كل الكتابة في tmp_path — عمرها ما بتكتب في ملفات المشروع
# الحقيقية (ولا في coder/generated/)، والاختبارات بترجّع أي حالة عامة بعدها.
# ملحوظة أمان: فحص scan هنا دفاعي بس — الاختبار بيتأكد إن التقرير مفيهوش
# أي كود هجومي أو حمولة.

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from coder.debug import apply_fix, debug_file  # noqa: E402
from coder.explain import explain_code, explain_file  # noqa: E402
from coder.generate import generate_function, run_generated_test, save_generated  # noqa: E402
from coder.scan import format_findings, scan_file, scan_source  # noqa: E402

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEMO_SAMPLE = ROOT / "demo" / "sample.py"
DEMO_BROKEN = ROOT / "demo" / "broken_example.py"

SAMPLE_FN = '''def sum_even(numbers):
    """تجمع الأرقام الزوجية بس."""
    total = 0
    for n in numbers:
        if n % 2 == 0:
            total += n
    return total
'''


# ---------- الشرح ----------

def test_explain_code_names_function_in_arabic():
    full, short = explain_code(SAMPLE_FN)
    assert "sum_even" in full
    assert "دالة" in full
    assert "حلقة" in full  # for loop mentioned
    assert "سطر بسطر" in full
    assert len(short) <= 200, "voice summary must stay short"


def test_explain_file_demo_sample():
    full, short = explain_file(str(DEMO_SAMPLE))
    assert full is not None
    assert "greet" in full and "sum_even" in full
    assert "2 دالة" in short


def test_explain_file_missing():
    full, short = explain_file(str(ROOT / "demo" / "nope.py"))
    assert full is None
    assert "مش موجود" in short


def test_explain_long_file_is_summary_only():
    code = "\n".join(f"x{i} = {i}" for i in range(60))
    full, short = explain_code(code)
    assert "ملخص بنية" in full
    assert "سطر بسطر" not in full


def test_explain_syntax_error_is_honest():
    full, short = explain_code("def broken(:\n    pass\n")
    assert "SyntaxError" in full or "غلط كتابة" in full


# ---------- التصحيح ----------

def test_debug_broken_file_explains_zero_division():
    before = DEMO_BROKEN.read_text(encoding="utf-8")
    result = debug_file(str(DEMO_BROKEN))
    assert result["ok"] is False
    assert result["error_type"] == "ZeroDivisionError"
    assert result["error_line"] == 7, "innermost frame: the division line, not the call site"
    assert "صفر" in result["explanation"]
    assert result["fix"], "a fix must be proposed"
    assert "صفر" in result["fix"]
    assert result["fix_id"] is None, "ZeroDivisionError has no safe auto-fix"
    assert DEMO_BROKEN.read_text(encoding="utf-8") == before, "debug must never edit the file"


def test_debug_clean_file_ok():
    result = debug_file(str(DEMO_SAMPLE))
    assert result["ok"] is True
    assert result["error_type"] is None


def test_debug_missing_import_fix_only_with_approval(tmp_path):
    target = tmp_path / "t.py"
    target.write_text("print(math.sqrt(16))\n", encoding="utf-8")
    result = debug_file(str(target))
    assert result["error_type"] == "NameError"
    assert result["fix_id"] == ("add_import", "math")
    # من غير تطبيق الإصلاح: الملف زي ما هو.
    assert "import math" not in target.read_text(encoding="utf-8")
    # بعد التطبيق: الإصلاح اتكتب، والملف بقى شغال.
    ok, msg = apply_fix(str(target), result["fix_id"])
    assert ok is True
    assert "import math" in target.read_text(encoding="utf-8")
    assert debug_file(str(target))["ok"] is True


def test_apply_fix_refuses_unknown_fix():
    ok, msg = apply_fix(str(DEMO_BROKEN), ("do_something", "x"))
    assert ok is False


def test_debug_missing_file():
    result = debug_file(str(ROOT / "demo" / "nope.py"))
    assert result["ok"] is False
    assert result["error_type"] == "FileNotFoundError"


# ---------- التوليد ----------

def _run_generated(code, test_code):
    """ينفذ الكود المولّد + اختباره في namespace — من غير كتابة ملفات."""
    ns = {}
    exec(code, ns)
    exec(test_code, ns)
    for name, fn in list(ns.items()):
        if name.startswith("test_") and callable(fn):
            fn()


def test_generate_even_sum_runs_and_passes():
    name, code, test_code, known = generate_function("اكتب دالة تجمع الأرقام الزوجية")
    assert known is True
    assert name == "sum_even"
    assert "def sum_even" in code
    _run_generated(code, test_code)


def test_generate_each_known_pattern():
    for desc in ("اكتب دالة تحسب مجموع الأرقام", "دالة تجيب أكبر عدد",
                 "دالة تحسب الفاكتوريال", "دالة تقول هل العدد أولي",
                 "دالة تعد الكلمات", "دالة تقلب النص"):
        name, code, test_code, known = generate_function(desc)
        assert known is True, f"pattern should be known: {desc}"
        _run_generated(code, test_code)


def test_generate_unknown_description_is_honest_stub():
    name, code, test_code, known = generate_function("اكتب دالة تحل معادلات تفاضلية جزئية")
    assert known is False
    assert "NotImplementedError" in code
    assert "مش عارف" in code or "لسه" in code


def test_save_generated_needs_yes(tmp_path):
    name, code, test_code, _ = generate_function("اكتب دالة تجمع الأرقام الزوجية")
    saved, _ = save_generated(name, code, test_code,
                              confirm_func=lambda p: "لا", base_dir=str(tmp_path))
    assert saved is False
    assert not list(tmp_path.iterdir()), "nothing may be written without approval"
    saved, msg = save_generated(name, code, test_code,
                                confirm_func=lambda p: "نعم", base_dir=str(tmp_path))
    assert saved is True
    assert (tmp_path / "sum_even.py").exists()
    assert (tmp_path / "test_sum_even.py").exists()
    ok, tail = run_generated_test(name, base_dir=str(tmp_path))
    assert ok is True, tail


# ---------- الفحص الأمني ----------

def test_scan_flags_eval_and_password_and_system():
    code = ("password = \"hunter2\"\n"
            "x = eval(user_input)\n"
            "os.system('ls ' + user_input)\n")
    findings = scan_source(code)
    patterns = [f["pattern"] for f in findings]
    assert any("eval" in p for p in patterns)
    assert any("كلمة سر" in p for p in patterns)
    assert any("os.system" in p for p in patterns)
    assert all(f["severity"] == "عالية" for f in findings)


def test_scan_flags_pickle_and_sql_and_shell():
    code = ("import pickle, subprocess\n"
            "data = pickle.loads(blob)\n"
            "subprocess.run('ls', shell=True)\n"
            "q = f\"SELECT * FROM users WHERE id = {uid}\"\n"
            "cursor.execute(q)\n")
    findings = scan_source(code)
    patterns = [f["pattern"] for f in findings]
    assert any("pickle" in p for p in patterns)
    assert any("shell=True" in p for p in patterns)
    assert any("SQL" in p for p in patterns)


def test_scan_clean_code_passes():
    findings = scan_source(SAMPLE_FN)
    assert findings == []
    findings, report = scan_file(str(DEMO_SAMPLE))
    assert findings == []
    assert "نضيف" in report


def test_scan_report_has_no_exploit_code():
    code = "eval(x)\npassword = \"abc123\"\n"
    findings = scan_source(code)
    report = format_findings(findings, "demo.py")
    for bad in ("rm -rf", "reverse shell", "nc -l", "/bin/sh", "meterpreter", "shellcode"):
        assert bad not in report.lower(), f"scan report must never contain exploit code: {bad}"
    # والتقرير فيه بديل آمن لكل مشكلة.
    assert "البديل الآمن" in report


def test_scan_missing_file():
    findings, msg = scan_file(str(ROOT / "demo" / "nope.py"))
    assert findings is None
    assert "مش موجود" in msg


# ---------- الربط مع جارفيس ----------

def _run_jarvis_session(script, monkeypatch=None, tmp_path=None):
    """جلسة جارفيس مكتوبة: بترجع كل اللي اتطبع.
    السجل بيتحوّل لـ tmp_path (monkeypatch) عشان الجلسات التجريبية
    متلوثش logs/learning_log.csv الحقيقي — قاعدة H5."""
    if monkeypatch is not None and tmp_path is not None:
        monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "learning_log.csv"))
    lines = []
    it = iter(script)

    def fake_input(prompt=""):
        return next(it)

    def fake_print(*args):
        lines.append(" ".join(str(a) for a in args))

    jarvis.main(input_func=fake_input, print_func=fake_print)
    return "\n".join(lines)


def test_jarvis_explain_command(monkeypatch, tmp_path):
    out = _run_jarvis_session(["جارفيس", "اشرح الكود في demo/sample.py", "اخرج"], monkeypatch, tmp_path)
    assert "sum_even" in out
    assert "greet" in out


def test_jarvis_debug_command_does_not_edit_file(monkeypatch, tmp_path):
    before = DEMO_BROKEN.read_text(encoding="utf-8")
    out = _run_jarvis_session(["جارفيس", "شغّل demo/broken_example.py وصلّح الخطأ", "نعم", "اخرج"], monkeypatch, tmp_path)
    assert "ZeroDivisionError" in out
    assert "صفر" in out
    assert DEMO_BROKEN.read_text(encoding="utf-8") == before


def test_jarvis_scan_command(monkeypatch, tmp_path):
    out = _run_jarvis_session(["جارفيس", "افحص أمان demo/sample.py", "اخرج"], monkeypatch, tmp_path)
    assert "نضيف" in out


def test_jarvis_generate_refusal_writes_nothing(monkeypatch, tmp_path):
    gen_dir = ROOT / "coder" / "generated"
    before = set(p.name for p in gen_dir.iterdir()) if gen_dir.is_dir() else set()
    out = _run_jarvis_session(["جارفيس", "اكتب دالة تجمع الأرقام الزوجية", "لا", "اخرج"], monkeypatch, tmp_path)
    assert "sum_even" in out
    after = set(p.name for p in gen_dir.iterdir()) if gen_dir.is_dir() else set()
    assert after == before, "refusing to save must not create files"


def test_jarvis_lecturer_explain_still_goes_to_lecturer():
    # "اشرح لي برنامج الفدية" مش أمر كود — لازم يرجع False من handle_coder
    # عشان وضع المحاضر يتعامل معاه.
    assert jarvis.handle_coder("اشرح لي برنامج الفدية", "ar", input, print) is False


def test_resolve_code_path_rejects_escape():
    assert jarvis._resolve_code_path("اشرح الكود في ../secret.py") is None
    assert jarvis._resolve_code_path("اشرح الكود في /etc/passwd.py") is None
    assert jarvis._resolve_code_path("اشرح الكود في demo/sample.py") is not None


def test_coder_voice_summary_is_short_not_full_text(monkeypatch, tmp_path):
    """في وضع الصوت: اللي بيتقال بصوت هو الملخص القصير بس.
    بنحاكي _voice_print: بينطق سطور 'جارفيس:' بس، والتفاصيل بتتطبع بس."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "learning_log.csv"))
    spoken = []
    printed = []

    def fake_print(*args):
        text = " ".join(str(a) for a in args)
        printed.append(text)
        if args and str(args[0]).strip() == "جارفيس:" and len(args) > 1:
            spoken.append(" ".join(str(a) for a in args[1:]))

    assert jarvis.handle_coder("اشرح الكود في demo/sample.py", "ar", input, fake_print) is True
    spoken_text = " ".join(spoken)
    assert "sum_even" in spoken_text
    assert len(spoken_text) <= 200, f"voice must speak a short summary, got {len(spoken_text)} chars"
    # التفاصيل الكاملة اتطبعت بس — متقالش صوت.
    assert any("سطر بسطر" in p for p in printed)
    assert "سطر بسطر" not in spoken_text
