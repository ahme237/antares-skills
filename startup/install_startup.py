# install_startup.py — تثبيت تشغيل جارفيس مع بداية ويندوز (زي آيرون مان)
# بصراحة:
# - ده بيحط ملف bat صغير في مجلد Startup بتاع ويندوز، فجارفيس يفتح لوحده
#   لما الجهاز يشتغل، ويفتح شاشة الـ HUD في المتصفح.
# - لازم موافقتك الصريحة قبل ما يكتب أي حاجة في Startup — من غير "نعم" مفيش أي كتابة.
# - مش بيشتغل كأدمن لوحده أبدًا. الأدمن بس لما أحمد يختار "Run as administrator"
#   عشان مهمة أدمن صريحة، زي ما هو مكتوب في README.md.
# - على ويندوز بس. على لينكس/ماك بيطبع رسالة وبيخرج من غير ما يعمل حاجة.
#
# التشغيل على ويندوز (من مجلد jarvis-v1):
#   python startup\install_startup.py
# للإزالة:
#   python startup\uninstall_startup.py

import os
import sys

STARTUP_FILENAME = "jarvis-startup.bat"


def jarvis_dir():
    """مجلد المشروع — المجلد اللي فوق startup/."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def startup_folder():
    """مجلد Startup بتاع ويندوز، أو None لو مش ويندوز."""
    if os.name != "nt":
        return None
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu",
                        "Programs", "Startup")


def validate_project_path(project_dir):
    """يرفض مسار مشروع فيه %, " أو & — الحروف دي بتتوسّع/بتتكسر في ملف
    الـ .bat (V2-L7): %VAR% هتتوسّع لمتغير بيئة عند تسجيل الدخول، و" و&
    ممكن يكسروا سطر cd أو يحقنوا أمر تاني. يرجّع None لو المسار سليم،
    أو رسالة رفض واضحة لو فيه حرف ممنوع."""
    bad = [ch for ch in ('%', '"', '&') if ch in (project_dir or "")]
    if bad:
        return ("مسار المشروع فيه حرف ممنوع لملف الـ .bat: "
                + "، ".join(repr(c) for c in bad) +
                " — انقل المشروع لمجلد اسمه من غير الحروف دي وحاول تاني.")
    return None


def batch_content(project_dir):
    """محتوى ملف الـ bat اللي هيتحط في Startup."""
    problem = validate_project_path(project_dir)
    if problem is not None:
        raise ValueError(problem)
    return (
        "@echo off\r\n"
        "REM Jarvis autostart — بيفتح جارفيس + شاشة HUD لما ويندوز يشتغل.\r\n"
        "REM للإزالة: شغّل startup\\uninstall_startup.py أو امسح الملف ده من Startup.\r\n"
        f'cd /d "{project_dir}"\r\n'
        "python jarvis.py --hud\r\n"
    )


def install(startup_dir=None, project_dir=None, input_func=input, print_func=print):
    """يثبّت التشغيل التلقائي. بيرجّع True لو اتثبّت، وFalse لو اتلغى أو مستحيل.
    startup_dir للاختبار بس — في الاستخدام العادي بيتجاب من ويندوز لوحده."""
    project_dir = project_dir or jarvis_dir()
    startup_dir = startup_dir or startup_folder()
    if startup_dir is None:
        print_func("جارفيس: التشغيل التلقائي ده لويندوز بس — جهازك مش ويندوز، مفيش حاجة اتعملت.")
        return False
    # (V2-L7) المسار بيتفحص قبل أي كتابة — % و" و& في الـ .bat خطرين.
    problem = validate_project_path(project_dir)
    if problem is not None:
        print_func("جارفيس: " + problem)
        return False
    target = os.path.join(startup_dir, STARTUP_FILENAME)
    print_func("جارفيس: هحط الملف ده في مجلد Startup بتاع ويندوز:")
    print_func(f"  {target}")
    print_func("  لما الجهاز يشتغل، جارفيس هيفتح لوحده ويفتح شاشة HUD في المتصفح.")
    print_func("  ده مش أدمن — الأدمن بس لما تختار Run as administrator بنفسك.")
    answer = input_func("اكتب (نعم) عشان أوافق، أو أي حاجة تانية عشان ألغي: ").strip().lower()
    if answer not in ("نعم", "yes"):
        print_func("جارفيس: اتلغى — مفيش أي حاجة اتكتبت في Startup.")
        return False
    os.makedirs(startup_dir, exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(batch_content(project_dir))
    print_func(f"جارفيس: تمام! اتثبّت. جارفيس هيفتح لوحده مع بداية ويندوز. ({target})")
    print_func("للإزالة في أي وقت: python startup\\uninstall_startup.py")
    return True


if __name__ == "__main__":
    sys.exit(0 if install() else 1)
