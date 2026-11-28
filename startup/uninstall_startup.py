# uninstall_startup.py — إزالة التشغيل التلقائي لجارفيس من ويندوز
# بيمسح ملف jarvis-startup.bat من مجلد Startup بس، ومش بيمسح أي حاجة تانية.
# لازم موافقة صريحة قبل المسح — من غير "نعم" مفيش أي مسح.
#
# التشغيل على ويندوز (من مجلد jarvis-v1):
#   python startup\uninstall_startup.py

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from install_startup import STARTUP_FILENAME, startup_folder  # noqa: E402


def uninstall(startup_dir=None, input_func=input, print_func=print):
    """بيرجّع True لو اتمسح، وFalse لو اتلغى أو مكانش موجود أصلًا."""
    startup_dir = startup_dir or startup_folder()
    if startup_dir is None:
        print_func("جارفيس: التشغيل التلقائي ده لويندوز بس — جهازك مش ويندوز، مفيش حاجة اتعملت.")
        return False
    target = os.path.join(startup_dir, STARTUP_FILENAME)
    if not os.path.exists(target):
        print_func("جارفيس: التشغيل التلقائي مش متثبّت أصلًا — مفيش حاجة تتمسح.")
        return False
    print_func(f"جارفيس: همسح ملف التشغيل التلقائي ده:\n  {target}")
    answer = input_func("اكتب (نعم) عشان أوافق على المسح، أو أي حاجة تانية عشان ألغي: ").strip().lower()
    if answer not in ("نعم", "yes"):
        print_func("جارفيس: اتلغى — الملف لسه موجود زي ما هو.")
        return False
    os.remove(target)
    print_func("جارفيس: تمام! التشغيل التلقائي اتشال — جارفيس مش هيفتح لوحده مع ويندوز تاني.")
    return True


if __name__ == "__main__":
    sys.exit(0 if uninstall() else 1)
