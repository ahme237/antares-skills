# coder/explain.py — شرح كود بايثون بالعربي أولًا، ببساطة للمبتدئين.
# بصراحة: ده شرح مبني على قواعد (AST + أنماط سطور)، مش فهم حقيقي زي LLM.
# بيعرف يشرح: الدوال، الكلاسات، الاستيراد، الحلقات، الشروط، الإرجاع —
# ولو الكود فيه منطق غريب أو معقّد، هيقول كده صراحة بدل ما يخترع شرح.

import ast
import os

# شرح سطر بسطر لأنماط شائعة (بايثون).
_LINE_RULES = [
    ("import ", "بيستورد مكتبة أو أداة جاهزة عشان يستخدمها في الكود."),
    ("from ", "بيستورد حاجة معيّنة من مكتبة."),
    ("def ", "بيعرف دالة جديدة — يعني وصفة خطوات باسم، بتتنده لما نحتاجها."),
    ("class ", "بيعرف كلاس جديد — يعني قالب لصنع أشياء ليها بيانات وسلوك."),
    ("return ", "بيرجّع قيمة من الدالة للي ناداها — الدالة بتخلص هنا."),
    ("if ", "شرط: لو الشرط صح، نفّذ اللي جوّه؛ لو غلط، عدّيه."),
    ("elif ", "شرط تاني: بيتفحص بس لو الشرط اللي قبله كان غلط."),
    ("else:", "لو مفيش شرط من اللي فوق اتحقق، نفّذ ده."),
    ("for ", "حلقة تكرار: بيمشي على كل عنصر في مجموعة، واحد ورا التاني."),
    ("while ", "حلقة تكرار: بيفضل يعيد طول ما الشرط صح — خد بالك متبقاش حلقة للأبد."),
    ("print(", "بيطبع حاجة على الشاشة (للمستخدم يشوفها)."),
    ("input(", "بيستنى المستخدم يكتب حاجة من الكيبورد ويحفظها."),
    ("try:", "بيجرّب ينفذ كود ممكن يغلط — ولو غلط، يروح لـ except بدل ما البرنامج يقع."),
    ("except", "هنا بيتعامل مع الغلط اللي حصل في الـ try."),
    ("raise ", "بيرمي غلط عمدًا — بيقول: حصلت مشكلة، وقّف هنا."),
    ("open(", "بيفتح ملف من الجهاز (قراءة أو كتابة)."),
    ("append(", "بيضيف عنصر في آخر القايمة."),
]


def _line_explanation(line):
    """شرح سطر واحد بالعربي من الأنماط المعروفة، أو None لو مش معروف."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if "=" in stripped and not any(op in stripped for op in ("==", "!=", ">=", "<=", "=>")):
        left = stripped.split("=", 1)[0].strip()
        # التعيين المركب ("total += n") بيسيب العامل بعد الـ split — "total +"؛
        # نشيله عشان الاسم يطلع "total" مش "total +".
        left = left.rstrip("+-*/%&|^@").strip()
        if left and not stripped.startswith(("if ", "while ", "for ")):
            return f"بيحفظ قيمة في متغير اسمه «{left}» عشان يستخدمه بعد كده."
    for prefix, text in _LINE_RULES:
        if stripped.startswith(prefix):
            return text
    return None


def _describe_function(node):
    """وصف دالة: اسمها، معاملاتها، وسطر عن جسمها."""
    args = [a.arg for a in node.args.args]
    args_txt = "، ".join(args) if args else "من غير معاملات"
    doc = ast.get_docstring(node)
    desc = f"الدالة «{node.name}» بتاخد ({args_txt})"
    if doc:
        desc += f" — ووصفها المكتوب: {doc.splitlines()[0]}"
    body_kinds = set()
    for child in ast.walk(node):
        if isinstance(child, ast.For):
            body_kinds.add("حلقة تكرار")
        elif isinstance(child, ast.While):
            body_kinds.add("حلقة while")
        elif isinstance(child, ast.If):
            body_kinds.add("شرط if")
        elif isinstance(child, ast.Return):
            body_kinds.add("إرجاع قيمة")
        elif isinstance(child, ast.Try):
            body_kinds.add("تعامل مع الأخطاء")
    if body_kinds:
        desc += "، وجواها: " + "، ".join(sorted(body_kinds)) + "."
    else:
        desc += "."
    return desc


def explain_code(source, max_lines_for_detail=40):
    """يشرح كود بايثون (نص). يرجّع (الشرح الكامل، ملخص قصير للصوت).
    الملفات الطويلة: ملخص بنية بس، مش سطر بسطر — عشان الرد ميبقاش رواية."""
    if not source or not source.strip():
        return "الكود فاضي — مفيش حاجة أشرحها.", "الكود فاضي."
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        msg = (f"الكود ده فيه غلط كتابة (SyntaxError) في السطر {e.lineno}: {e.msg} — "
               "صلّحه الأول وبعدين أشرحه لك.")
        return msg, "الكود فيه غلط كتابة، صلّحه الأول."

    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    nested_funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

    parts = [f"الملف ده فيه {len(lines)} سطر."]
    if imports:
        names = []
        for n in imports:
            if isinstance(n, ast.Import):
                names.extend(a.name for a in n.names)
            else:
                names.append(n.module or "")
        parts.append("بيستورد: " + "، ".join(sorted(set(names))) + ".")
    if classes:
        parts.append("الكلاسات: " + "، ".join(c.name for c in classes) + ".")
    if funcs:
        parts.append("الدوال الرئيسية:")
        for f in funcs:
            parts.append("• " + _describe_function(f))
    elif nested_funcs:
        parts.append("الدوال: " + "، ".join(f.name for f in nested_funcs) + ".")
    if not funcs and not classes:
        parts.append("مفيهوش دوال ولا كلاسات — ده كود ماشي سطر ورا سطر من فوق لتحت.")

    # سطر بسطر — للملفات القصيرة بس.
    if len(lines) <= max_lines_for_detail:
        parts.append("سطر بسطر:")
        explained = 0
        for i, line in enumerate(lines, 1):
            exp = _line_explanation(line)
            if exp:
                parts.append(f"  سطر {i}: {line.strip()}  ← {exp}")
                explained += 1
        if explained == 0:
            parts.append("  (السطور دي بسيطة — متغيرات وحسابات عادية، مفيهاش حاجة غريبة.)")
    else:
        parts.append(f"الملف طويل ({len(lines)} سطر) فشرحته كملخص بنية بس — "
                     "لو عايز سطر معيّن، قولي رقمه.")

    full = "\n".join(parts)
    if funcs:
        short = f"الملف فيه {len(funcs)} دالة: " + "، ".join(f.name for f in funcs) + "."
    elif classes:
        short = f"الملف فيه كلاس: " + "، ".join(c.name for c in classes) + "."
    else:
        short = f"كود من {len(lines)} سطر، من غير دوال — ماشي سطر ورا سطر."
    return full, short


def explain_file(path):
    """يشرح ملف كود. يرجّع (الشرح الكامل، ملخص قصير) أو (None, رسالة خطأ)."""
    if not os.path.isfile(path):
        return None, f"الملف {path} مش موجود."
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
    except Exception as e:  # noqa: BLE001
        return None, f"مقدرتش أقرأ الملف: {e}"
    return explain_code(source)
