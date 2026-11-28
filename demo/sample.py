# demo/sample.py — ملف تجريبي لعرض "اشرح الكود" في المعرض.
# فيه دالتين بسيطتين: ترحيب + جمع الأرقام الزوجية.


def greet(name):
    """ترحّب باسم الشخص."""
    return f"أهلاً {name}!"


def sum_even(numbers):
    """تجمع الأرقام الزوجية بس من قايمة أرقام."""
    total = 0
    for n in numbers:
        if n % 2 == 0:
            total += n
    return total


if __name__ == "__main__":
    print(greet("أحمد"))
    print(sum_even([1, 2, 3, 4, 5, 6]))
