# coder/generate.py — توليد دالة بايثون من وصف بالعربي + اختبار صغير ليها.
# بصراحة: دي قوالب جاهزة لأنماط معروفة (جمع زوجي، أكبر عدد، فاكتوريال...)،
# مش توليد حر زي LLM. لو الوصف مش من الأنماط المعروفة، بيرجع هيكل دالة
# فاضي بالوصف كـ docstring وعليك تكمل المنطق — ومش بيدّعي إنه فهم قصدك.
# الحفظ في coder/generated/ بس بعد موافقة "نعم" صريحة.

import os
import re

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated")


def _valid_name(name):
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name or ""))


# نمط الوصف -> (اسم الدالة، كود الدالة، كود الاختبار)
# كل اختبار بيشغّل الدالة على مثال ويتأكد من النتيجة — مش مجرد طباعة.
_PATTERNS = [
    (("زوجي", "even"), "sum_even", '''def sum_even(numbers):
    """تجمع الأرقام الزوجية بس من قايمة أرقام.

    مثال: sum_even([1, 2, 3, 4]) ترجع 6 (2 + 4).
    """
    total = 0
    for n in numbers:
        if n % 2 == 0:
            total += n
    return total
''', '''def test_sum_even():
    assert sum_even([1, 2, 3, 4]) == 6
    assert sum_even([1, 3, 5]) == 0
    assert sum_even([]) == 0
'''),
    (("مجموع", "sum"), "sum_numbers", '''def sum_numbers(numbers):
    """تجمع كل الأرقام في قايمة وترجع المجموع.

    مثال: sum_numbers([1, 2, 3]) ترجع 6.
    """
    total = 0
    for n in numbers:
        total += n
    return total
''', '''def test_sum_numbers():
    assert sum_numbers([1, 2, 3]) == 6
    assert sum_numbers([]) == 0
'''),
    (("أكبر", "اكبر", "largest", "max"), "find_max", '''def find_max(numbers):
    """ترجع أكبر عدد في قايمة أرقام.

    مثال: find_max([3, 9, 4]) ترجع 9.
    """
    if not numbers:
        raise ValueError("القايمة فاضية — مفيش أكبر عدد.")
    biggest = numbers[0]
    for n in numbers:
        if n > biggest:
            biggest = n
    return biggest
''', '''def test_find_max():
    assert find_max([3, 9, 4]) == 9
    assert find_max([-5, -1, -9]) == -1
'''),
    (("أصغر", "اصغر", "smallest", "min"), "find_min", '''def find_min(numbers):
    """ترجع أصغر عدد في قايمة أرقام.

    مثال: find_min([3, 9, 4]) ترجع 3.
    """
    if not numbers:
        raise ValueError("القايمة فاضية — مفيش أصغر عدد.")
    smallest = numbers[0]
    for n in numbers:
        if n < smallest:
            smallest = n
    return smallest
''', '''def test_find_min():
    assert find_min([3, 9, 4]) == 3
    assert find_min([-5, -1, -9]) == -9
'''),
    (("متوسط", "average"), "average", '''def average(numbers):
    """تحسب متوسط (معدل) قايمة أرقام.

    مثال: average([2, 4, 6]) ترجع 4.0.
    """
    if not numbers:
        raise ValueError("القايمة فاضية — مفيش متوسط.")
    return sum(numbers) / len(numbers)
''', '''def test_average():
    assert average([2, 4, 6]) == 4.0
    assert average([5]) == 5.0
'''),
    (("فاكتوريال", "factorial"), "factorial", '''def factorial(n):
    """تحسب فاكتوريال عدد صحيح موجب: n! = 1 × 2 × ... × n.

    مثال: factorial(5) ترجع 120.
    """
    if n < 0:
        raise ValueError("الفاكتوريال مش معرّف للأعداد السالبة.")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result
''', '''def test_factorial():
    assert factorial(0) == 1
    assert factorial(5) == 120
'''),
    (("أولي", "prime"), "is_prime", '''def is_prime(n):
    """تقول هل العدد أولي (بيتقسم بس على 1 وعلى نفسه) ولا لأ.

    مثال: is_prime(7) ترجع True، وis_prime(8) ترجع False.
    """
    if n < 2:
        return False
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return False
    return True
''', '''def test_is_prime():
    assert is_prime(7) is True
    assert is_prime(8) is False
    assert is_prime(1) is False
'''),
    (("كلمات", "words"), "count_words", '''def count_words(text):
    """تعد عدد الكلمات في نص (الكلمات مفصولة بمسافات).

    مثال: count_words("hello world") ترجع 2.
    """
    if not text.strip():
        return 0
    return len(text.split())
''', '''def test_count_words():
    assert count_words("hello world") == 2
    assert count_words("") == 0
    assert count_words("كلمة واحدة") == 2
'''),
    (("قلب", "عكس", "reverse"), "reverse_text", '''def reverse_text(text):
    """تقلب نص: أوله يبقى آخره.

    مثال: reverse_text("abc") ترجع "cba".
    """
    return text[::-1]
''', '''def test_reverse_text():
    assert reverse_text("abc") == "cba"
    assert reverse_text("") == ""
'''),
]


def generate_function(description):
    """يولّد دالة من وصف عربي. يرجّع (اسم الدالة، كود الدالة، كود الاختبار، معروف؟).
    معروف؟ = True لو الوصف طابق نمط جاهز، وFalse لو رجّع هيكل فاضي."""
    desc = (description or "").strip()
    low = desc.lower()
    for keywords, name, code, test in _PATTERNS:
        if any(k in low for k in keywords):
            return name, code, test, True
    # وصف مش معروف: هيكل دالة بالوصف كـ docstring — صريح إنه مش جاهز.
    # (V2-M6) الوصف بيتهرّب قبل ما يتحط في الـ docstring: """ جوّه الوصف
    # كانت بتقفل الـ docstring وتحوّل اللي بعدها لكود مستوى-وحدة يتنفذ
    # عند الاستيراد. التهريب بيبدّلها بـ ''' الآمنة.
    safe_desc = desc.replace('"""', "'''")
    stub = f'''def my_function():
    """{safe_desc}

    (جارفيس مش عارف النمط ده لسه — دي هيكل دالة فاضي، كمّل المنطق بنفسك.)
    """
    # TODO: اكتب المنطق هنا
    raise NotImplementedError("الدالة دي لسه مش متنفذة.")
'''
    stub_test = '''def test_my_function():
    # اختبار مؤقت: الدالة الفاضية لسه مش متنفذة، فالاختبار ده بيتوقع الغلط ده.
    try:
        my_function()
    except NotImplementedError:
        pass
    else:
        raise AssertionError("my_function لسه مش متنفذة.")
'''
    return "my_function", stub, stub_test, False


def save_generated(name, code, test_code, confirm_func=None, base_dir=None):
    """يحفظ الدالة + اختبارها في coder/generated/ — بس بعد موافقة 'نعم'.
    يرجّع (اتحفظ؟، رسالة). من غير موافقة مفيش أي ملف بيتكتب.
    base_dir للاختبار بس (بيحفظ في tmp بدل مجلد المشروع الحقيقي)."""
    if not _valid_name(name):
        return False, "اسم الدالة لازم حروف إنجليزي وأرقام و_ بس."
    if confirm_func is not None:
        try:
            answer = confirm_func("جارفيس: أحفظ الدالة دي في coder/generated/؟ (نعم/لا): ").strip().lower()
        except (EOFError, StopIteration):
            return False, "مفيش إجابة — محفظتش حاجة."
        if answer not in ("نعم", "yes", "y"):
            return False, "تمام — محفظتش حاجة."
    out_dir = base_dir or BASE
    os.makedirs(out_dir, exist_ok=True)
    code_path = os.path.join(out_dir, f"{name}.py")
    test_path = os.path.join(out_dir, f"test_{name}.py")
    header = "# كود ولّده جارفيس من وصف بالعربي — راجعه قبل ما تستخدمه في شغل حقيقي.\n\n"
    with open(code_path, "w", encoding="utf-8") as f:
        f.write(header + code)
    with open(test_path, "w", encoding="utf-8") as f:
        f.write(f"from {name} import *\n\n" + test_code)
    return True, f"حفظت الدالة في {code_path} والاختبار في {test_path}."


def run_generated_test(name, base_dir=None):
    """يشغّل اختبار الدالة المولّدة ويرجّع (نجح؟، رسالة)."""
    test_path = os.path.join(base_dir or BASE, f"test_{name}.py")
    if not os.path.isfile(test_path):
        return False, f"ملف الاختبار {test_path} مش موجود."
    import subprocess
    import sys
    proc = subprocess.run([sys.executable, "-m", "pytest", test_path, "-q"],
                          capture_output=True, text=True,
                          cwd=os.path.dirname(os.path.abspath(__file__)))
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode == 0, tail[-1] if tail else ""
