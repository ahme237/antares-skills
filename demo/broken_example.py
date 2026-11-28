# demo/broken_example.py — ملف معطوب عمدًا لعرض "شغّل وصلّح الخطأ" في المعرض.
# الغلط: بيحسب متوسط قايمة فاضية — قسمة على صفر (ZeroDivisionError).


def average(numbers):
    """تحسب متوسط قايمة أرقام."""
    return sum(numbers) / len(numbers)


if __name__ == "__main__":
    print(average([]))
