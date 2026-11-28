# commands.py — أوامر التحكم في الجهاز
# بصراحة: دي أوامر بسيطة في بايثون، مش تحكم سحري.
# الأوامر الآمنة SAFE بتتنفذ على طول.
# الأوامر الخطيرة DANGEROUS لازم موافقة صريحة (نعم / yes) قبل أي تنفيذ،
# ولو المستخدم قال "لا" أو أي حاجة تانية، مفيش أي حاجة بتتنفذ.
# كلمة الإيقاف: "قف" أو "stop" — بتوقف أي تنفيذ وتخلي جارفيس ينام تاني.

import datetime
import os
import subprocess
import sys
import webbrowser

# ملفات محمية: جارفيس مش هيمسحها أبدًا، حتى لو اتقالت له.
PROTECTED = {"jarvis.py", "commands.py", "webdev.py", "knowledge.txt",
             "README.md", "requirements.txt", "tools.json", "learn_skill.py"}


def _open_url(url, label_ar, label_en, lang):
    """يفتح رابط في المتصفح. مش بينجح دايمًا من غير واجهة، فبنبلّغ وبنكمل."""
    try:
        webbrowser.open(url)
        print("جارفيس:", label_ar if lang == "ar" else label_en)
    except Exception as e:  # noqa: BLE001 - عايزين البرنامج ميقعش أبدًا
        print("جارفيس:", "مقدرتش أفتح المتصفح دلوقتي:" if lang == "ar" else "Could not open the browser now:", e)


def _ask_approval(lang, what_ar, what_en, input_func):
    """يسأل عن الموافقة قبل أي أمر خطير، ويرجّع True بس لو قال نعم/yes."""
    print("جارفيس: ⚠️ " + (f"أمر خطير: {what_ar}" if lang == "ar" else f"Dangerous command: {what_en}"))
    if lang == "ar":
        print("جارفيس: ده ممكن يغيّر أو يمسح حاجة على جهازك. اكتب (نعم) عشان أوافق، أو (لا) عشان ألغي.")
    else:
        print("جارفيس: This can change or delete something on your PC. Type (yes) to approve, or (no) to cancel.")
    answer = input_func("أنت (نعم/لا): " if lang == "ar" else "You (yes/no): ").strip().lower()
    if answer in ("نعم", "yes", "y"):
        return True
    print("جارفيس:", "ألغيت الأمر. مفيش أي حاجة اتنفذت." if lang == "ar" else "Cancelled. Nothing was executed.")
    return False


def _safe_delete(filename, lang):
    """يمسح ملف — بس بعد الموافقة، وبس جوه مجلد المشروع، ومش الملفات المحمية."""
    name = os.path.basename(filename.strip().strip('"').strip("'"))
    if not name or name in PROTECTED or ".." in filename or "/" in filename or "\\" in filename:
        print("جارفيس:", "رفضت: الاسم ده محمي أو مش مسموح أمسحه." if lang == "ar" else "Refused: that name is protected or not allowed.")
        return True
    path = os.path.join(os.getcwd(), name)
    if not os.path.exists(path):
        print("جارفيس:", f"الملف {name} مش موجود أصلًا." if lang == "ar" else f"File {name} does not exist.")
        return True
    try:
        os.remove(path)
        print("جارفيس:", f"مسحت الملف {name}." if lang == "ar" else f"Deleted file {name}.")
    except Exception as e:  # noqa: BLE001
        print("جارفيس:", "مقدرتش أمسحه:" if lang == "ar" else "Could not delete it:", e)
    return True


def handle_command(text, lang, input_func):
    """يرجّع True لو النص كان أمرًا واتعاملنا معاه، وFalse لو مش أمر.
    input_func هي دالة الإدخال (input) — بنمررها عشان سؤال الموافقة يشتغل في الاختبار كمان.
    """
    low = text.strip().lower()

    # ---------- أوامر آمنة SAFE — بتتنفذ على طول ----------
    if "افتح يوتيوب" in text or "open youtube" in low or "youtube" in low and "افتح" in text:
        _open_url("https://www.youtube.com", "فتحت يوتيوب.", "Opened YouTube.", lang)
        return True
    if "افتح المدونة" in text or "open blog" in low or "افتح مدونة" in text:
        _open_url("https://englishfromzero-ahmed.blogspot.com/",
                  "فتحت مدونتك: English From Zero.", "Opened your blog: English From Zero.", lang)
        return True
    if "افتح كروم" in text or "open chrome" in low:
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(["start", "chrome"], shell=True)
            else:
                webbrowser.open("https://www.google.com")
            print("جارفيس:", "فتحت كروم." if lang == "ar" else "Opened Chrome.")
        except Exception as e:  # noqa: BLE001
            print("جارفيس:", "مقدرتش أفتح كروم:" if lang == "ar" else "Could not open Chrome:", e)
        return True
    if "افتح جوجل" in text or "open google" in low:
        _open_url("https://www.google.com", "فتحت جوجل.", "Opened Google.", lang)
        return True
    if "الساعة" in text or "what time" in low or "time" in low and "what" in low:
        now = datetime.datetime.now().strftime("%H:%M")
        print("جارفيس:", f"الساعة دلوقتي {now}." if lang == "ar" else f"The time is {now}.")
        return True
    if "التاريخ" in text or "what is the date" in low or "today's date" in low:
        today = datetime.date.today().isoformat()
        print("جارفيس:", f"النهاردة {today}." if lang == "ar" else f"Today is {today}.")
        return True
    if "ارفع الصوت" in text or "علي الصوت" in text or "volume up" in low:
        try:
            import pyautogui  # مكتبة اختيارية — لو مش موجودة البرنامج بيكمل عادي
            pyautogui.press("volumeup")
            print("جارفيس:", "عليت الصوت." if lang == "ar" else "Volume up.")
        except ImportError:
            print("جارفيس:", "مكتبة pyautogui مش مثبّتة. شغّل: pip install pyautogui" if lang == "ar"
                  else "pyautogui is not installed. Run: pip install pyautogui")
        return True
    if "سكرين شوت" in text or "screenshot" in low:
        try:
            import pyautogui
            os.makedirs("screenshots", exist_ok=True)
            path = os.path.join("screenshots", "shot.png")
            pyautogui.screenshot(path)
            print("جارفيس:", f"خدت سكرين شوت وحفظتها في {path}." if lang == "ar" else f"Screenshot saved to {path}.")
        except ImportError:
            print("جارفيس:", "مكتبة pyautogui مش مثبّتة. شغّل: pip install pyautogui" if lang == "ar"
                  else "pyautogui is not installed. Run: pip install pyautogui")
        return True
    if "افتح مجلد" in text or "open folder" in low or "افتح المجلد" in text:
        print("جارفيس:", f"المجلد الحالي هو: {os.getcwd()}" if lang == "ar" else f"Current folder is: {os.getcwd()}")
        return True

    # ---------- أوامر خطيرة DANGEROUS — لازم موافقة "نعم" أولًا ----------
    if text.startswith("امسح ملف") or low.startswith("delete file"):
        filename = text.replace("امسح ملف", "").replace("delete file", "").strip()
        if not filename:
            print("جارفيس:", "امسح ملف إيه؟ اكتب مثلًا: امسح ملف test.txt" if lang == "ar"
                  else "Delete which file? Example: delete file test.txt")
            return True
        if _ask_approval(lang, f"مسح الملف {filename}", f"delete file {filename}", input_func):
            _safe_delete(filename, lang)
        return True
    if "ثبت برنامج" in text or "install program" in low or "install app" in low:
        # حتى بعد الموافقة، النسخة دي بتطبع الأمر بس ومش بتنفذ تثبيت لوحدها.
        # التثبيت الحقيقي خطوة أدمن ولازم أحمد يشوف الأمر الأول.
        if _ask_approval(lang, "تثبيت برنامج على جهازك", "install a program on your PC", input_func):
            print("جارفيس:", "تمام، وافقت. على ويندوز التثبيت بيكون بـ winget أو من الموقع الرسمي — قولي اسم البرنامج وأنا أجيبلك الأمر الصح." if lang == "ar"
                  else "OK, approved. On Windows install with winget or the official site — tell me the program name and I will give you the exact command.")
        return True
    if "غير اعدادات" in text or "change system settings" in low:
        if _ask_approval(lang, "تغيير إعدادات النظام", "change system settings", input_func):
            print("جارفيس:", "تمام، وافقت. قولي الإعداد اللي عايز تغيّره بالظبط، وأنا أقولك الخطوات قبل ما ننفذ أي حاجة." if lang == "ar"
                  else "OK, approved. Tell me exactly which setting, and I will show the steps before we change anything.")
        return True

    return False
