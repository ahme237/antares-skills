# coder/debug.py — شغّل ملف بايثون، ولو وقع اشرح الغلط بالعربي واقترح إصلاحًا.
# بصراحة: التفسير مبني على أنواع أخطاء معروفة (قواعد)، مش فهم حقيقي للمنطق.
# الاقتراح بيتعرض بس — مفيش أي تعديل في ملف المستخدم من غير "نعم" صريحة،
# والتعديل التلقائي الوحيد المسموح هو إضافة import ناقص لمكتبة قياسية معروفة.

import os
import re
import subprocess
import sys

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


def run_file(path, timeout=10):
    """يشغّل ملف بايثون في عملية منفصلة (آمنة: timeout + مفيش shell).
    يرجّع dict فيه: ok, stdout, stderr, error_type, error_line, error_message."""
    if not os.path.isfile(path):
        return {"ok": False, "stdout": "", "stderr": "",
                "error_type": "FileNotFoundError", "error_line": None,
                "error_message": f"الملف {path} مش موجود."}
    # مسار مطلق قبل التشغيل — لأن الـ cwd بيبقى مجلد الملف نفسه،
    # فمسار نسبي زي demo/x.py كان بيتفسر غلط (demo/demo/x.py).
    abs_path = os.path.abspath(path)
    try:
        proc = subprocess.run(
            [sys.executable, abs_path], capture_output=True, text=True,
            timeout=timeout, cwd=os.path.dirname(abs_path))
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "",
                "error_type": "TimeoutError", "error_line": None,
                "error_message": f"البرنامج خد أكتر من {timeout} ثواني — غالبًا حلقة للأبد."}
    stderr = proc.stderr or ""
    if proc.returncode == 0:
        return {"ok": True, "stdout": proc.stdout or "", "stderr": stderr,
                "error_type": None, "error_line": None, "error_message": ""}
    # آخر سطر في الـ traceback هو نوع الغلط ورسالته.
    err_type, err_msg, err_line = "Error", stderr.strip().splitlines()[-1] if stderr.strip() else "", None
    m = re.search(r"(\w+Error)\s*:\s*(.*)", stderr)
    if m:
        err_type, err_msg = m.group(1), m.group(2).strip()
    # آخر إطار في الـ traceback هو مكان الغلط الحقيقي (مش مكان النداء).
    line_m = re.findall(r'File ".*?", line (\d+)', stderr)
    if line_m:
        err_line = int(line_m[-1])
    return {"ok": False, "stdout": proc.stdout or "", "stderr": stderr,
            "error_type": err_type, "error_line": err_line, "error_message": err_msg}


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
