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
# القايمة دي بأسامي الملفات (basename) لكل ملفات المشروع — مش بس الكود،
# كمان البيانات والنموذج والاختبارات والتوثيق. المقارنة بتتم بعد
# casefold() وتجريد النقط/المسافات الزايدة (ويندوز بيتجاهلها).
PROTECTED = {
    # جذر المشروع
    "jarvis.py", "commands.py", "webdev.py", "knowledge.txt",
    "readme.md", "requirements.txt", "license", "fixes.md",
    "review.md", "testing.md", "push_to_github.md", ".gitignore",
    # الباك-إند
    "app.py",
    # الشبكة العصبية + بياناتها + النموذج
    "model.py", "train.py", "retrain.py", "__init__.py",
    "model.npz", "intents.csv",
    # المهارات
    "learn_skill.py", "tools.json",
    # التشغيل التلقائي
    "hud.html", "install_startup.py", "uninstall_startup.py",
    # الاختبارات
    "test_jarvis.py", "test_neural_net.py", "test_startup.py",
}

# مجلد المشروع الحقيقي — المسح مسموح جواه بس، مش من مجلد التشغيل (cwd).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# نتيجة آخر أمر اتعاملنا معاه: النية الحقيقية + نجح ولا لأ.
# jarvis.py بيسجّل منها في السجل (مش "command" ومش yes على طول).
LAST_OUTCOME = {"intent": None, "success": False}
# اتقالت كلمة إيقاف أثناء سؤال الموافقة؟ jarvis.py بينيّم جارفيس ساعتها.
STOP_REQUESTED = False

# وضع الصوت: لو ANNOUNCE متظبطة (دالة بتاخد نص)، كل رسالة "جارفيس:"
# بتتقال بصوت كمان — مش بتتطبع بس. الوضع النصي بيسيبها None،
# فمفيش أي تغيير في السلوك العادي. jarvis_voice بيظبطها ويرجعها.
ANNOUNCE = None

# وضع الصوت (V2-H1): في وضع الصوت الموافقة على الأوامر الخطيرة لازم عبارة
# تأكيد أطول ("نعم، متأكد" / "yes, sure") مش "نعم" بس — عشان "نعم" ممكن
# تتقال في التلفزيون أو تتفهم غلط من الـ STT فتعدّي موافقة.
# voice/jarvis_voice.py بيشغّل الوضع ده في بداية الجلسة ويرجّعه في close().
# ملحوظة أمان باقية: مفيش تمييز للمتكلم — أي صوت قرب المايك (تلفزيون،
# شخص تاني) ممكن يقول العبارة ويعدّي؛ للأوامر الخطيرة يُفضَّل الوضع النصي.
VOICE_MODE = False

# عبارات القبول في وضع الصوت — لازم العبارة الكاملة، مش "نعم" لوحدها.
VOICE_APPROVAL_ANSWERS = (
    "نعم، متأكد", "نعم, متأكد", "نعم،متأكد", "نعم,متأكد", "نعم متأكد",
    "yes, sure", "yes sure", "yes,sure",
)


def set_voice_mode(on=True):
    """شغّل/اطفي وضع الصوت (بيرجّع الحالة الجديدة)."""
    global VOICE_MODE
    VOICE_MODE = bool(on)
    return VOICE_MODE


def _normalize_approval_answer(answer):
    """طبّع إجابة الموافقة: حروف صغيرة ومسافات واحدة — عشان
    "نعم،  متأكد" تتقبل زي "نعم، متأكد"."""
    return " ".join((answer or "").strip().lower().split())


def say(*parts):
    """يطبع رسالة 'جارفيس: ...'، ولو وضع الصوت شغال بينطقها كمان."""
    text = " ".join(str(p) for p in parts)
    print(text)
    if ANNOUNCE is not None:
        msg = text[len("جارفيس:"):].strip() if text.startswith("جارفيس:") else text
        if msg:
            try:
                ANNOUNCE(msg)
            except Exception:  # noqa: BLE001 - فشل النطق مش لازم يوقّع الأمر
                pass



def _normalize_name(name):
    """يطبّع اسم ملف زي ما ويندوز بيشوفه: بلا مسافات/نقط زايدة في الآخر،
    وبحروف صغيرة — عشان "JARVIS.PY" و"jarvis.py." يتعرفوا كـ jarvis.py."""
    n = (name or "").strip().strip('"').strip("'").strip()
    while n.endswith(".") or n.endswith(" "):
        n = n[:-1]
    return n.casefold()


def _record_outcome(intent, success):
    LAST_OUTCOME["intent"] = intent
    LAST_OUTCOME["success"] = bool(success)


# V2-C2: كمّل PROTECTED تلقائيًا من شجرة المشروع نفسها وقت الاستيراد —
# أي ملف .py/.json/.md/.csv/.txt/.html/.npz موجود في المشروع يبقى محمي
# باسمه، فملف جديد (زي memory.py أو coder/generate.py أو test_voice.py)
# ميتسابش برّه القايمة اليدوية. بنستثني logs/ و__pycache__/ وscreenshots/.
# ملحوظة: الملفات اللي بتتخلق بعد الاستيراد (زي test-delete-me.txt في
# الاختبار) مش في القايمة — والمسح مسموح ليها عادي لو مش محمية باسمها.
_PROTECTED_EXTS = (".py", ".json", ".md", ".csv", ".txt", ".html", ".npz")
_PROTECTED_SKIP_DIRS = {"logs", "__pycache__", "screenshots"}


def _build_protected_from_tree():
    """يمشي شجرة المشروع ويرجّع أسماء (basenames) كل الملفات المحمية."""
    found = set()
    for root, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs
                   if d not in _PROTECTED_SKIP_DIRS and not d.startswith(".")]
        for name in files:
            if name.lower().endswith(_PROTECTED_EXTS):
                found.add(_normalize_name(name))
    return found


PROTECTED |= _build_protected_from_tree()


def _open_url(url, label_ar, label_en, lang):
    """يفتح رابط في المتصفح. مش بينجح دايمًا من غير واجهة، فبنبلّغ وبنكمل."""
    try:
        webbrowser.open(url)
        say("جارفيس:", label_ar if lang == "ar" else label_en)
    except Exception as e:  # noqa: BLE001 - عايزين البرنامج ميقعش أبدًا
        say("جارفيس:", "مقدرتش أفتح المتصفح دلوقتي:" if lang == "ar" else "Could not open the browser now:", e)


def _ask_approval(lang, what_ar, what_en, input_func):
    """يسأل عن الموافقة قبل أي أمر خطير، ويرجّع True بس لو قال نعم/yes.
    في وضع الصوت (VOICE_MODE) لازم العبارة الكاملة "نعم، متأكد" / "yes, sure" —
    "نعم" لوحدها بتترفض (V2-H1)."""
    global STOP_REQUESTED
    say("جارفيس: ⚠️ " + (f"أمر خطير: {what_ar}" if lang == "ar" else f"Dangerous command: {what_en}"))
    if lang == "ar":
        if VOICE_MODE:
            say("جارفيس: ده ممكن يغيّر أو يمسح حاجة على جهازك. في وضع الصوت لازم تقول (نعم، متأكد) عشان أوافق، أو (لا) عشان ألغي.")
        else:
            say("جارفيس: ده ممكن يغيّر أو يمسح حاجة على جهازك. اكتب (نعم) عشان أوافق، أو (لا) عشان ألغي.")
    else:
        if VOICE_MODE:
            say("جارفيس: This can change or delete something on your PC. In voice mode say (yes, sure) to approve, or (no) to cancel.")
        else:
            say("جارفيس: This can change or delete something on your PC. Type (yes) to approve, or (no) to cancel.")
    answer = None
    try:
        answer = input_func("أنت (نعم/لا): " if lang == "ar" else "You (yes/no): ").strip().lower()
    except (EOFError, StopIteration):
        # مفيش إدخال (جلسة مكتوبة خلصت) — يتلغي من غير ما يوقّع البرنامج.
        say("جارفيس:", "ألغيت الأمر. مفيش أي حاجة اتنفذت." if lang == "ar" else "Cancelled. Nothing was executed.")
        return False
    if answer in ("قف", "stop"):
        STOP_REQUESTED = True
        say("جارفيس:", "وقفت. أنا نايم تاني — اكتب جارفيس عشان تصحيني." if lang == "ar"
              else "Stopped. Sleeping again — type jarvis to wake me.")
        return False
    if VOICE_MODE:
        # وضع الصوت: "نعم" لوحدها مرفوضة — لازم العبارة الكاملة.
        if _normalize_approval_answer(answer) in {
                _normalize_approval_answer(a) for a in VOICE_APPROVAL_ANSWERS}:
            return True
    elif answer in ("نعم", "yes", "y"):
        return True
    say("جارفيس:", "ألغيت الأمر. مفيش أي حاجة اتنفذت." if lang == "ar" else "Cancelled. Nothing was executed.")
    return False


def _safe_delete(filename, lang):
    """يمسح ملف — بس بعد الموافقة، وبس جوه مجلد المشروع (BASE_DIR)، ومش الملفات المحمية.
    يرجّع True لو اتمسح (أو مش موجود أصلًا)، وFalse لو مرفوض كملف محمي أو فشل المسح."""
    raw = (filename or "").strip().strip('"').strip("'")
    name = _normalize_name(raw)
    if (not name or name in PROTECTED or name.startswith(".")
            or ".." in raw or "/" in raw or "\\" in raw):
        say("جارفيس:", "رفضت: الاسم ده محمي أو مش مسموح أمسحه." if lang == "ar" else "Refused: that name is protected or not allowed.")
        return False
    path = os.path.join(BASE_DIR, name)
    if not os.path.exists(path):
        say("جارفيس:", f"الملف {name} مش موجود أصلًا." if lang == "ar" else f"File {name} does not exist.")
        return True
    try:
        os.remove(path)
        say("جارفيس:", f"مسحت الملف {name}." if lang == "ar" else f"Deleted file {name}.")
        return True
    except Exception as e:  # noqa: BLE001
        say("جارفيس:", "مقدرتش أمسحه:" if lang == "ar" else "Could not delete it:", e)
        return False


def handle_command(text, lang, input_func):
    """يرجّع True لو النص كان أمرًا واتعاملنا معاه، وFalse لو مش أمر.
    input_func هي دالة الإدخال (input) — بنمررها عشان سؤال الموافقة يشتغل في الاختبار كمان.
    """
    low = text.strip().lower()

    # ---------- أوامر آمنة SAFE — بتتنفذ على طول ----------
    if "افتح يوتيوب" in text or "open youtube" in low or "youtube" in low and "افتح" in text:
        _open_url("https://www.youtube.com", "فتحت يوتيوب.", "Opened YouTube.", lang)
        _record_outcome("open_youtube", True)
        return True
    if "افتح المدونة" in text or "open blog" in low or "افتح مدونة" in text:
        _open_url("https://englishfromzero-ahmed.blogspot.com/",
                  "فتحت مدونتك: English From Zero.", "Opened your blog: English From Zero.", lang)
        _record_outcome("open_blog", True)
        return True
    if "افتح كروم" in text or "open chrome" in low:
        # V2-L1: بلا shell=True — webbrowser.open كفاية على ويندوز وغيره.
        _open_url("https://www.google.com", "فتحت كروم.", "Opened Chrome.", lang)
        _record_outcome("open_chrome", True)
        return True
    if "افتح جوجل" in text or "open google" in low:
        _open_url("https://www.google.com", "فتحت جوجل.", "Opened Google.", lang)
        _record_outcome("open_google", True)
        return True
    if "الساعة" in text or "what time" in low or "time" in low and "what" in low:
        now = datetime.datetime.now().strftime("%H:%M")
        say("جارفيس:", f"الساعة دلوقتي {now}." if lang == "ar" else f"The time is {now}.")
        _record_outcome("tell_time", True)
        return True
    if "التاريخ" in text or "what is the date" in low or "today's date" in low:
        today = datetime.date.today().isoformat()
        say("جارفيس:", f"النهاردة {today}." if lang == "ar" else f"Today is {today}.")
        _record_outcome("tell_date", True)
        return True
    if "ارفع الصوت" in text or "علي الصوت" in text or "volume up" in low:
        try:
            import pyautogui  # مكتبة اختيارية — لو مش موجودة البرنامج بيكمل عادي
            pyautogui.press("volumeup")
            say("جارفيس:", "عليت الصوت." if lang == "ar" else "Volume up.")
        except ImportError:
            say("جارفيس:", "مكتبة pyautogui مش مثبّتة. شغّل: pip install pyautogui" if lang == "ar"
                  else "pyautogui is not installed. Run: pip install pyautogui")
        _record_outcome("volume_up", True)
        return True
    if "سكرين شوت" in text or "screenshot" in low:
        try:
            import pyautogui
            # V2-L2: المسار جوّه مجلد المشروع (BASE_DIR) مش مجلد التشغيل (cwd).
            shot_dir = os.path.join(BASE_DIR, "screenshots")
            os.makedirs(shot_dir, exist_ok=True)
            path = os.path.join(shot_dir, "shot.png")
            pyautogui.screenshot(path)
            say("جارفيس:", f"خدت سكرين شوت وحفظتها في {path}." if lang == "ar" else f"Screenshot saved to {path}.")
        except ImportError:
            say("جارفيس:", "مكتبة pyautogui مش مثبّتة. شغّل: pip install pyautogui" if lang == "ar"
                  else "pyautogui is not installed. Run: pip install pyautogui")
        _record_outcome("screenshot", True)
        return True
    if "افتح مجلد" in text or "open folder" in low or "افتح المجلد" in text:
        say("جارفيس:", f"المجلد الحالي هو: {os.getcwd()}" if lang == "ar" else f"Current folder is: {os.getcwd()}")
        _record_outcome("open_folder", True)
        return True

    # ---------- أوامر خطيرة DANGEROUS — لازم موافقة "نعم" أولًا ----------
    # "احذف ملف" مرادف لـ "امسح ملف" — نفس المسار ونفس الموافقة (مش مسار تاني).
    if text.startswith(("امسح ملف", "احذف ملف")) or low.startswith("delete file"):
        filename = (text.replace("امسح ملف", "").replace("احذف ملف", "")
                    .replace("delete file", "").strip())
        if not filename:
            say("جارفيس:", "امسح ملف إيه؟ اكتب مثلًا: امسح ملف test.txt" if lang == "ar"
                  else "Delete which file? Example: delete file test.txt")
            _record_outcome("delete_file", False)
            return True
        if _ask_approval(lang, f"مسح الملف {filename}", f"delete file {filename}", input_func):
            _record_outcome("delete_file", _safe_delete(filename, lang))
        else:
            _record_outcome("delete_file", False)
        return True
    if "ثبت برنامج" in text or "install program" in low or "install app" in low:
        # حتى بعد الموافقة، النسخة دي بتطبع الأمر بس ومش بتنفذ تثبيت لوحدها.
        # التثبيت الحقيقي خطوة أدمن ولازم أحمد يشوف الأمر الأول.
        if _ask_approval(lang, "تثبيت برنامج على جهازك", "install a program on your PC", input_func):
            say("جارفيس:", "تمام، وافقت. على ويندوز التثبيت بيكون بـ winget أو من الموقع الرسمي — قولي اسم البرنامج وأنا أجيبلك الأمر الصح." if lang == "ar"
                  else "OK, approved. On Windows install with winget or the official site — tell me the program name and I will give you the exact command.")
            _record_outcome("install_program", True)
        else:
            _record_outcome("install_program", False)
        return True
    if "غير اعدادات" in text or "change system settings" in low:
        if _ask_approval(lang, "تغيير إعدادات النظام", "change system settings", input_func):
            say("جارفيس:", "تمام، وافقت. قولي الإعداد اللي عايز تغيّره بالظبط، وأنا أقولك الخطوات قبل ما ننفذ أي حاجة." if lang == "ar"
                  else "OK, approved. Tell me exactly which setting, and I will show the steps before we change anything.")
            _record_outcome("change_settings", True)
        else:
            _record_outcome("change_settings", False)
        return True

    return False
