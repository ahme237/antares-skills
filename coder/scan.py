# coder/scan.py — فحص أمني دفاعي لملف بايثون: يلاقي الأنماط الخطيرة ويشرح
# البديل الآمن — من غير ما يكتب أي كود هجومي ولا يعيد إنتاج حمولات.
# الفحص ستاتيكي (قراءة كود بس): مش بيشغّل الملف أبدًا، ومش بيتصل بالنت.
# دي أداة توعية للمبرمج، مش أداة اختراق: بتلاقي الثغرة في كودك أنت عشان تصلّحها.

import ast
import os
import re

# (نمط AST/نصي، الخطورة، الشرح بالعربي، البديل الآمن)
# ملحوظة أمان: الشرح والبديل بس اللي بيظهروا — مفيش أمثلة هجومية هنا.

_DANGEROUS_CALLS = {
    "eval": ("عالية", "eval بتنفذ أي نص كأنه كود — لو النص ده جاي من مستخدم، "
            "هو كده يقدر ينفذ أي حاجة على جهازك.",
            "استخدم تحويل صريح للنوع (int/float) أو ast.literal_eval للقيم البسيطة."),
    "exec": ("عالية", "exec بتنفذ أي نص كأنه كود — نفس خطر eval بالظبط.",
            "متستخدمش exec على مدخلات أبدًا؛ اكتب الكود كدوال عادية وناديها."),
    "input": ("منخفضة", "input بياخد نص من المستخدم — مش خطر لوحده، بس خطير "
            "لو النص ده بيروح لـ eval أو os.system.",
            "اتأكد إن مدخلات المستخدم بتتفحص قبل أي استخدام."),
}

_SQL_KEYWORDS = ("select ", "insert ", "update ", "delete ", "drop ", "where ")


def _check_hardcoded_secret(line, lineno):
    """سطر فيه 'password = "..."' أو 'api_key = "..."' — سر مكتوب في الكود."""
    m = re.match(r"\s*(\w*(password|passwd|secret|api_key|token)\w*)\s*=\s*['\"]([^'\"]{3,})['\"]",
                 line, re.IGNORECASE)
    if m:
        return {"line": lineno, "severity": "عالية",
                "pattern": "كلمة سر / مفتاح مكتوب في الكود",
                "explanation": f"المتغير «{m.group(1)}» فيه سر مكتوب حرفيًا في الكود — "
                               "أي حد يشوف الكود يعرف السر.",
                "safe": "حط السر في متغير بيئة (os.environ) أو ملف .env مش مرفوع على GitHub."}
    return None


def _check_sql_format(line, lineno):
    """SQL مبني بدمج نصوص (f-string أو % أو .format) — مدخل لثغرة حقن SQL."""
    low = line.lower()
    has_sql = any(k in low for k in _SQL_KEYWORDS)
    has_format = ("f\"" in line or "f'" in line or "%" in line
                  or ".format(" in line or "+" in line)
    if has_sql and has_format and ("execute" in low or "query" in low or "=" in line):
        return {"line": lineno, "severity": "متوسطة",
                "pattern": "SQL مبني بدمج نصوص",
                "explanation": "استعلام SQL متبني بدمج نصوص — لو جزء منه جاي من مستخدم، "
                               "ممكن يعدّل الاستعلام (حقن SQL).",
                "safe": "استخدم معاملات مربوطة (parameterized queries): علامة ? أو %s "
                        "مع تمرير القيم منفصلة، مش جوّه النص."}
    return None


def scan_source(source):
    """يفحص نص كود بايثون ويرجّع قايمة مشاكل (كل واحدة: سطر، خطورة، نمط، شرح، بديل آمن).
    الفحص مش بيشغّل الكود — قراءة بس."""
    findings = []
    lines = source.splitlines()
    for i, line in enumerate(lines, 1):
        secret = _check_hardcoded_secret(line, i)
        if secret:
            findings.append(secret)
        sql = _check_sql_format(line, i)
        if sql:
            findings.append(sql)

    try:
        tree = ast.parse(source)
    except SyntaxError:
        findings.append({"line": 0, "severity": "معلومة",
                         "pattern": "غلط كتابة",
                         "explanation": "الكود فيه غلط كتابة فالتحليل الكامل مش ممكن — صلّح الـ SyntaxError الأول.",
                         "safe": "شغّل الملف وشوف رسالة الغلط."})
        return findings

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = ""
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in ("eval", "exec"):
                sev, exp, safe = _DANGEROUS_CALLS[name]
                findings.append({"line": node.lineno, "severity": sev,
                                 "pattern": f"استدعاء {name}()",
                                 "explanation": exp, "safe": safe})
            if name in ("system", "popen") and isinstance(func, ast.Attribute):
                value = func.value
                mod = value.id if isinstance(value, ast.Name) else ""
                if mod == "os":
                    findings.append({"line": node.lineno, "severity": "عالية",
                                     "pattern": "os.system / os.popen",
                                     "explanation": "بينفذ أمر نظام من نص — لو النص فيه مدخلات مستخدم، "
                                                    "المستخدم يقدر ينفذ أي أمر على جهازك.",
                                     "safe": "استخدم subprocess.run بقايمة وسائط، من غير shell=True، "
                                             "ومن غير مدخلات مستخدم في الأمر."})
            if isinstance(func, ast.Attribute) and func.attr == "run":
                value = func.value
                mod = value.id if isinstance(value, ast.Name) else ""
                if mod == "subprocess":
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            findings.append({"line": node.lineno, "severity": "متوسطة",
                                             "pattern": "subprocess مع shell=True",
                                             "explanation": "shell=True بيشغّل الأمر عن طريق الشل — "
                                                            "أخطر بكتير من التنفيذ المباشر.",
                                             "safe": "شيل shell=True ومرّر الأمر كقايمة: "
                                                     "subprocess.run(['ls', '-l'])."})
            if name == "loads" and isinstance(func, ast.Attribute):
                value = func.value
                mod = value.id if isinstance(value, ast.Name) else ""
                if mod == "pickle":
                    findings.append({"line": node.lineno, "severity": "عالية",
                                     "pattern": "pickle.loads",
                                     "explanation": "pickle بيفك ترميز بيانات ممكن تنفذ كود — "
                                                    "لو البيانات جاية من مصدر مش موثوق، دي ثغرة تنفيذ كود.",
                                     "safe": "استخدم json للبيانات البسيطة، أو وقّع البيانات وتحقق منها قبل فكها."})
            if name == "load" and isinstance(func, ast.Attribute):
                value = func.value
                mod = value.id if isinstance(value, ast.Name) else ""
                if mod == "pickle":
                    findings.append({"line": node.lineno, "severity": "عالية",
                                     "pattern": "pickle.load",
                                     "explanation": "pickle.load على ملف ممكن ينفذ كود جوّه الملف.",
                                     "safe": "استخدم json بدل pickle للبيانات اللي بتتخزن وتتقرأ."})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "md5":
                value = node.func.value
                mod = value.id if isinstance(value, ast.Name) else ""
                if mod == "hashlib":
                    findings.append({"line": node.lineno, "severity": "متوسطة",
                                     "pattern": "hashlib.md5",
                                     "explanation": "MD5 مكسور ومش آمن للباسوردات ولا للتحقق من السلامة.",
                                     "safe": "للباسوردات استخدم bcrypt أو hashlib.sha256 مع salt."})
    findings.sort(key=lambda f: (f["line"], f["severity"]))
    return findings


def scan_file(path):
    """يفحص ملف. يرجّع (المشاكل، رسالة ملخص) أو (None, رسالة خطأ)."""
    if not os.path.isfile(path):
        return None, f"الملف {path} مش موجود."
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
    except Exception as e:  # noqa: BLE001
        return None, f"مقدرتش أقرأ الملف: {e}"
    findings = scan_source(source)
    return findings, format_findings(findings, path)


def format_findings(findings, path=""):
    """ينسّق المشاكل كتقرير عربي قصير (من غير أي كود هجومي).
    (V2-L9) حدود صادقة: الفاحص ده أداة توعية مش ضمان — بيفوّت أنماط زي
    الاستيراد باسم مستعار (import os as o; o.system(...))، وshell=True
    الممرر عبر متغير مش قيمة ثابتة، وsubprocess.call (بيفحص run بس)،
    وأي كود مبني ديناميكيًا. «نضيف» معناها «مفيش نمط معروف اتلاقى»،
    مش «الكود آمن 100%»."""
    title = f"فحص أمان {path}:" if path else "فحص الأمان:"
    limits = ("ملحوظة: الفحص ده أداة توعية مش ضمان — بيفوّت الاستيراد باسم "
              "مستعار (import os as o)، وshell=True عبر متغير، وsubprocess.call.")
    if not findings:
        return (f"{title}\nنضيف ✅ — مفيش أنماط خطيرة معروفة في الملف. "
                "ده مش ضمان 100%، بس الكود ده عدى كل الفحوصات دي.\n" + limits)
    high = sum(1 for f in findings if f["severity"] == "عالية")
    lines = [f"{title}\nلقيت {len(findings)} مشكلة ({high} عالية الخطورة):"]
    for f in findings:
        lines.append(f"• سطر {f['line']} [{f['severity']}] {f['pattern']}: {f['explanation']}")
        lines.append(f"  البديل الآمن: {f['safe']}")
    lines.append(limits)
    return "\n".join(lines)
