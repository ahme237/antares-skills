# coder/debug.py — شغّل ملف بايثون، ولو وقع اشرح الغلط بالعربي واقترح إصلاحًا.
# بصراحة: التفسير مبني على أنواع أخطاء معروفة (قواعد)، مش فهم حقيقي للمنطق.
# الاقتراح بيتعرض بس — مفيش أي تعديل في ملف المستخدم من غير "نعم" صريحة،
# والتعديل التلقائي الوحيد المسموح هو إضافة import ناقص لمكتبة قياسية معروفة.

import os
import re
import subprocess
import sys
import threading
import time

# مكتبات قياسية معروفة — دي الوحيدة اللي التعديل التلقائي ممكن يضيفها.
STDLIB_MODULES = {"math", "json", "random", "datetime", "os", "sys", "re",
                  "collections", "itertools", "statistics", "time", "pathlib"}

# نوع الغلط -> (شرح بالعربي، اقتراح إصلاح)
_ERROR_GUIDE = {
    "ZeroDivisionError": (
        "بتقسم على صفر — وده مستحيل في الرياضيات، فبايثون بتوقف البرنامج.",
        "قبل القسمة اتأكد إن المقسوم عليه مش صفر: مثلًا `if b == 0: ...` "
        "أو اتأكد إن القايمة اللي بتحسب متوسطها مش فاضية قبل ما تقسم على طولها."),
    "NameError": (
        "بتستخدم اسم (متغير أو دالة) مش معرّف قبل السطر ده — بايثون مش عارفة هو إيه.",
        "اتأكد إنك عرّفت الاسم قبل ما تستخدمه، وإن الإملاء صح (الحروف الكبيرة والصغيرة بتفرق). "
        "ولو الاسم ده مكتبة (زي math)، ضيف `import math` في أول الملف."),
    "TypeError": (
        "بتعمل عملية على نوع بيانات مش مناسب ليها — زي ما تجمع رقم مع نص.",
        "اطبع نوع المتغيرات قبل السطر ده بـ `print(type(x))` وشوف إيه اللي مش زي ما توقعت، "
        "وحوّل النوع لو لازم: `int(...)` أو `str(...)`."),
    "ValueError": (
        "القيمة نفسها مش مقبولة للعملية دي — زي ما تحوّل نص مش رقم لـ int.",
        "اتأكد من القيمة اللي داخلة قبل التحويل، وجرّب `try/except ValueError` لو المدخلات من المستخدم."),
    "IndexError": (
        "بتطلب عنصر برقم أكبر من طول القايمة — القايمة مفيهاش العنصر ده.",
        "اتأكد إن الرقم أقل من `len(القايمة)`، وإن القايمة مش فاضية قبل ما تطلب منها عنصر."),
    "KeyError": (
        "بتطلب مفتاح مش موجود في القاموس (dict).",
        "استخدم `dict.get(المفتاح)` بدل `dict[المفتاح]`، أو اتأكد إن المفتاح اتضاف قبل كده."),
    "AttributeError": (
        "بتطلب خاصية أو دالة مش موجودة في النوع ده — زي ما تنادي دالة قايمة على نص.",
        "اتأكد من نوع المتغير ومن اسم الدالة (الإملاء)، وإن المكتبة اللي فيها الدالة دي مثبّتة ومستوردة."),
    "IndentationError": (
        "المسافات في أول السطور مش مظبوطة — بايثون بتعتمد على المسافة عشان تعرف إيه جوّه إيه.",
        "ظبّط المسافات: كل مستوى جوّه (if/for/def) بمسافة واحدة ثابتة (4 مسافات)، "
        "ومتخلطش Tab مع مسافات."),
    "SyntaxError": (
        "غلط كتابة — بايثون مش فاهمة السطر ده أصلًا (قوس ناقص، نقطتين ناقصين، كلمة مكتوبة غلط).",
        "بص على السطر اللي الغلط فيه والسطر اللي قبله: غالبًا قوس أو علامة تنصيص أو `:` ناقصة."),
    "FileNotFoundError": (
        "البرنامج بيدوّر على ملف مش موجود في المكان ده.",
        "اتأكد من اسم الملف ومكانه، وإنك بتشغّل البرنامج من المجلد الصح."),
    "ModuleNotFoundError": (
        "بتستورد مكتبة مش مثبّتة أو مش موجودة.",
        "ثبّتها بـ `pip install اسم_المكتبة`، أو اتأكد من الإملاء."),
    "ImportError": (
        "الاستيراد فشل — المكتبة موجودة بس الحاجة اللي بتطلبها مش فيها.",
        "اتأكد من اسم الحاجة اللي بتستوردها، ومن إصدار المكتبة."),
}


# حدود المخرجات (V2-M4): ملف فيه `while True: print(...)` كان بيملا
# الذاكرة قبل ما الـ timeout يوقّفه، لأن subprocess.run بيجمع كل المخرجات.
# دلوقتي بنقرا المخرجات على دفعات بخيوط منفصلة، ولو وصلت 1MB بنقتل العملية؛
# واللي بيرجع للعرض بيتقص لـ ~100KB. ده حدّ best-effort على الذاكرة:
# الخيوط بتقرا 64KB في المرة، فعملية بتطبع بسرعة جنونية ممكن تعدّي 1MB
# بشوية قبل ما القتل يلحقها — لكن مستحيل توصل لمئات الميجابايت زي قبل كده.
_MAX_COLLECTED_BYTES = 1_000_000  # اقتل العملية لو جمعت أكتر من 1MB مخرجات
_MAX_DISPLAY_CHARS = 100_000      # اللي بيتعرض/بيرجع من المخرجات ~100KB


def _pump_stream(stream, buf, over_limit):
    """يقرا دفعة من الـ pipe ويضيفها لـ buf؛ لو عدّينا الحد، يعلّم over_limit."""
    try:
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > _MAX_COLLECTED_BYTES:
                over_limit.set()
                break
    except Exception:  # noqa: BLE001 - قفل الـ pipe أثناء القتل مش خطأ
        pass


def _truncate_display(text):
    """يقصّ النص لـ ~100KB للعرض، مع سطر يوضّح إنه اتقص."""
    if len(text) <= _MAX_DISPLAY_CHARS:
        return text, False
    return (text[:_MAX_DISPLAY_CHARS]
            + f"\n[... المخرجات اتقصت: بيتعرض أول {_MAX_DISPLAY_CHARS} حرف بس ...]"), True


def run_file(path, timeout=10):
    """يشغّل ملف بايثون في عملية منفصلة (آمنة: timeout + مفيش shell).
    يرجّع dict فيه: ok, stdout, stderr, error_type, error_line, error_message,
    truncated (هل المخرجات اتقصت للعرض؟).
    المخرجات بتتجمع لحد 1MB وبعدها العملية بتتقتل (V2-M4)؛ والـ stdout/stderr
    اللي بيرجعوا مقصوصين لـ ~100KB للعرض.
    ملحوظة: دي دالة مكتبة — بتشغّل من غير سؤال. اللي بيسأل عن الموافقة قبل
    التشغيل هو run_file_safe() / debug_file_safe() (V2-C1)."""
    if not os.path.isfile(path):
        return {"ok": False, "stdout": "", "stderr": "",
                "error_type": "FileNotFoundError", "error_line": None,
                "error_message": f"الملف {path} مش موجود.", "truncated": False}
    # مسار مطلق قبل التشغيل — لأن الـ cwd بيبقى مجلد الملف نفسه،
    # فمسار نسبي زي demo/x.py كان بيتفسر غلط (demo/demo/x.py).
    abs_path = os.path.abspath(path)
    try:
        proc = subprocess.Popen(
            [sys.executable, abs_path], stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, cwd=os.path.dirname(abs_path))
    except Exception as e:  # noqa: BLE001 - فشل تشغيل العملية نفسها
        return {"ok": False, "stdout": "", "stderr": "",
                "error_type": "Error", "error_line": None,
                "error_message": f"مقدرتش أشغّل الملف: {e}", "truncated": False}
    out_buf, err_buf = bytearray(), bytearray()
    over_limit = threading.Event()
    pumps = []
    for stream, buf in ((proc.stdout, out_buf), (proc.stderr, err_buf)):
        t = threading.Thread(target=_pump_stream, args=(stream, buf, over_limit),
                             daemon=True)
        t.start()
        pumps.append(t)
    timed_out = False
    # بنستنى على دفعات قصيرة — عشان لو حد المخرجات اتخطى (over_limit)
    # نقتل العملية فورًا بدل ما نستنى الـ timeout كله (العملية ساعتها
    # بتكون واقفة مستنية الـ pipe يفضى، فـ wait() واحد كان هيعلّق).
    deadline = time.monotonic() + timeout
    while True:
        try:
            proc.wait(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if over_limit.is_set():
                break
            if time.monotonic() >= deadline:
                timed_out = True
                break
    if over_limit.is_set() and not timed_out:
        # جمعنا أكتر من 1MB — اقتل العملية بدل ما تكمل تملا الذاكرة.
        try:
            proc.kill()
        except Exception:  # noqa: BLE001 - ممكن تكون خلصت لوحدها
            pass
    if timed_out:
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
    try:
        proc.wait(timeout=5)
    except Exception:  # noqa: BLE001 - خلصت أو اتقتلت خلاص
        pass
    for t in pumps:
        t.join(timeout=2)
    if timed_out:
        return {"ok": False, "stdout": "", "stderr": "",
                "error_type": "TimeoutError", "error_line": None,
                "error_message": f"البرنامج خد أكتر من {timeout} ثواني — غالبًا حلقة للأبد.",
                "truncated": False}
    stdout = out_buf.decode("utf-8", errors="replace")
    stderr = err_buf.decode("utf-8", errors="replace")
    stdout, trunc_out = _truncate_display(stdout)
    stderr, trunc_err = _truncate_display(stderr)
    if over_limit.is_set():
        return {"ok": False, "stdout": stdout, "stderr": stderr,
                "error_type": "OutputLimitExceeded", "error_line": None,
                "error_message": "البرنامج طبع أكتر من 1MB مخرجات فوقفناه — "
                                 "غالبًا بيطبع في حلقة للأبد.",
                "truncated": True}
    if proc.returncode == 0:
        return {"ok": True, "stdout": stdout, "stderr": stderr,
                "error_type": None, "error_line": None, "error_message": "",
                "truncated": trunc_out or trunc_err}
    # آخر سطر في الـ traceback هو نوع الغلط ورسالته.
    err_type, err_msg, err_line = "Error", stderr.strip().splitlines()[-1] if stderr.strip() else "", None
    m = re.search(r"(\w+Error)\s*:\s*(.*)", stderr)
    if m:
        err_type, err_msg = m.group(1), m.group(2).strip()
    # آخر إطار في الـ traceback هو مكان الغلط الحقيقي (مش مكان النداء).
    line_m = re.findall(r'File ".*?", line (\d+)', stderr)
    if line_m:
        err_line = int(line_m[-1])
    return {"ok": False, "stdout": stdout, "stderr": stderr,
            "error_type": err_type, "error_line": err_line, "error_message": err_msg,
            "truncated": trunc_out or trunc_err}


# ---------- التشغيل الآمن بعد موافقة (V2-C1) ----------
# run_file() نفسها بتشغّل من غير سؤال (دالة مكتبة بتستخدمها الاختبارات).
# أي تشغيل من جارفيس نفسه لازم يعدّي من هنا: موافقة صريحة "نعم" قبل أي
# تشغيل — لكل الملفات، حتى ملفات demo المعتمدة — مع تحذير واضح إن الكود
# هينفذ بصلاحيات المستخدم الكاملة. موافقة واحدة لكل ملف في الجلسة.

_APPROVED_RUN_PATHS = set()  # مسارات اتوافق عليها في الجلسة دي (موافقة واحدة لكل ملف)


def clear_run_approvals():
    """ينسى موافقات التشغيل — للاختبارات وبداية جلسة جديدة."""
    _APPROVED_RUN_PATHS.clear()


def run_file_safe(path, timeout=10, input_func=None, lang="ar", approved_paths=None):
    """يشغّل ملف بايثون بس بعد موافقة صريحة (V2-C1).
    بيسأل بـ commands._ask_approval مع تحذير "هذا الكود سينفذ بصلاحياتك
    الكاملة على جهازك"؛ ولو اترفض بيرجّع error_type="ApprovalRefused" من غير
    ما ينفّذ أي حاجة (ولا حتى سطر واحد). approved_paths: مجموعة مسارات
    اتوافق عليها قبل كده — الافتراضي مجموعة الجلسة (موافقة واحدة لكل ملف).
    ملف مش موجود مش محتاج موافقة — مفيش حاجة هتتنفذ أصلًا."""
    if not os.path.isfile(path):
        return {**run_file(path, timeout=timeout), "approved": False}
    abs_path = os.path.realpath(path)
    approved = _APPROVED_RUN_PATHS if approved_paths is None else approved_paths
    if abs_path not in approved:
        try:
            from commands import _ask_approval
        except Exception:  # noqa: BLE001 - لو الموافقة مش متاحة، نرفض مغلقًا
            return {"ok": False, "stdout": "", "stderr": "",
                    "error_type": "ApprovalRefused", "error_line": None,
                    "error_message": "ألغيت التشغيل — مفيش أي حاجة اتنفذت.",
                    "truncated": False, "approved": False}
        ok = _ask_approval(
            lang,
            f"تشغيل ملف بايثون {os.path.basename(path)} — ⚠️ هذا الكود سينفذ "
            "بصلاحياتك الكاملة على جهازك",
            f"run Python file {os.path.basename(path)} — this code will run "
            "with your full permissions on your PC",
            input_func or input)
        if not ok:
            return {"ok": False, "stdout": "", "stderr": "",
                    "error_type": "ApprovalRefused", "error_line": None,
                    "error_message": ("ألغيت التشغيل — مفيش أي حاجة اتنفذت."
                                      if lang == "ar"
                                      else "Run cancelled — nothing was executed."),
                    "truncated": False, "approved": False}
        approved.add(abs_path)
    return {**run_file(path, timeout=timeout), "approved": True}


def debug_file_safe(path, timeout=10, input_func=None, lang="ar", approved_paths=None):
    """زي debug_file بس بعد موافقة صريحة (V2-C1): يرجّع dict كامل
    (النتيجة + الشرح + الاقتراح + fix_id). لو اترفض التشغيل، بيرجّع
    error_type="ApprovalRefused" من غير ما ينفّذ أي حاجة."""
    result = run_file_safe(path, timeout=timeout, input_func=input_func,
                           lang=lang, approved_paths=approved_paths)
    if result.get("error_type") == "ApprovalRefused":
        return {**result, "explanation": result.get("error_message") or "ألغيت التشغيل.",
                "fix": None, "fix_id": None}
    if result["ok"]:
        return {**result, "explanation": "الملف اشتغل تمام من غير أي غلط.",
                "fix": None, "fix_id": None}
    explanation, fix, fix_id = explain_error(result)
    return {**result, "explanation": explanation, "fix": fix, "fix_id": fix_id}


def explain_error(result):
    """يشرح نتيجة تشغيل فاشلة بالعربي: (شرح، اقتراح، fix_id).
    fix_id = ('add_import', module) بس لو الغلط import ناقص لمكتبة قياسية —
    غير كده None، يعني الإصلاح يدوي بالاقتراح المكتوب."""
    err = result.get("error_type") or "Error"
    if err == "TimeoutError":
        return ("البرنامج معلّق — غالبًا حلقة while مش بتخلص.",
                "دوّر على حلقة while واتأكد إن الشرط بيتغير جوّاها وبيوصل للنهاية.", None)
    guide = _ERROR_GUIDE.get(err)
    if guide:
        explanation, fix = guide
    else:
        explanation = f"حصل غلط من نوع {err} — ده نوع مش من الأنواع اللي أعرف أشرحها بالتفصيل."
        fix = "اقرأ رسالة الغلط كاملة تحت، ودور على السطر اللي فيه المشكلة."
    fix_id = None
    msg = result.get("error_message") or ""
    if err in ("NameError", "ModuleNotFoundError"):
        m = re.search(r"name '(\w+)' is not defined", msg) or re.search(r"No module named '(\w+)'", msg)
        if m and m.group(1) in STDLIB_MODULES:
            fix_id = ("add_import", m.group(1))
            fix = (f"الحل الجاهز: ضيف سطر `import {m.group(1)}` في أول الملف — "
                   "وده التعديل الوحيد اللي أقدر أطبقه لك لو وافقت.")
    line = result.get("error_line")
    where = f" في السطر {line}" if line else ""
    explanation = f"الغلط: {err}{where} — {msg}\n{explanation}" if msg else explanation
    return explanation, fix, fix_id


def apply_fix(path, fix_id):
    """يطبّق إصلاحًا معتمدًا — حاليًا بس إضافة import ناقص.
    يرجّع (نجح؟، رسالة). أي fix_id تاني بيرفض بأمان من غير ما يلمس الملف."""
    if not fix_id or fix_id[0] != "add_import":
        return False, "الإصلاح ده مش من النوع اللي أقدر أطبقه تلقائي — طبّقه يدوي بالاقتراح المكتوب."
    module = fix_id[1]
    if module not in STDLIB_MODULES:
        return False, "المكتبة دي مش من المكتبات القياسية المعروفة — مش هضيفها تلقائي."
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
    except Exception as e:  # noqa: BLE001
        return False, f"مقدرتش أقرأ الملف: {e}"
    if re.search(rf"^\s*import\s+{re.escape(module)}\b", source, re.M):
        return True, f"`import {module}` موجود أصلًا — مفيش حاجة اتغيرت."
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"import {module}\n" + source)
    except Exception as e:  # noqa: BLE001
        return False, f"مقدرتش أكتب في الملف: {e}"
    return True, f"ضفت `import {module}` في أول الملف."


def debug_file(path, timeout=10):
    """يشغّل ملف ويشرح أي غلط: يرجّع dict كامل (النتيجة + الشرح + الاقتراح + fix_id)."""
    result = run_file(path, timeout=timeout)
    if result["ok"]:
        return {**result, "explanation": "الملف اشتغل تمام من غير أي غلط.",
                "fix": None, "fix_id": None}
    explanation, fix, fix_id = explain_error(result)
    return {**result, "explanation": explanation, "fix": fix, "fix_id": fix_id}
