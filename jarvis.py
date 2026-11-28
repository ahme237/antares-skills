# jarvis.py — جارفيس v1 (نسخة أولى للمبتدئين)
# بصراحة قبل أي حاجة:
# - ده مش نموذج ذكاء اصطناعي زي Muse، ومش شبكة عصبية، ومش بيتطوّر لوحده.
# - ده برنامج بايثون بسيط: بيسمع كلمة "جارفيس" (كتابةً في النسخة دي)،
#   بيرد من ملف knowledge.txt، وبينفذ أوامر جهاز بسيطة من commands.py،
#   وبيعمل هيكل موقع من webdev.py، وبيتعلّم مهارات جديدة بس بموافقتك من skills/learn_skill.py.
# - فيه شبكة عصبية صغيرة (neural_net/) بتصنّف نية الأمر لما يتقال بصياغة مختلفة،
#   وبيسجّل كل أمر في logs/learning_log.csv عشان إعادة التدريب (neural_net/retrain.py).
#   الشبكة دي مصنّف نوايا بس — مش LLM ومش بتعدّل نفسها.
# - الصوت والتسقيف (clap) في voice/ من v2: شغّل بـ python jarvis.py --voice.
#   الكود جاهز ومختبَر على صوت اصطناعي، بس التجربة الحية بالمايك لازم
#   تتم على جهاز أحمد نفسه (الـ VM هنا مفيهوش مايك) — شوف voice/test_mic.py.
# - التحكم الكامل (admin) مش مفتوح لوحده: الأوامر الخطيرة لازم "نعم" صريحة كل مرة.

import csv
import datetime
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import commands  # noqa: E402 - عشان LAST_OUTCOME وSTOP_REQUESTED
from commands import handle_command  # noqa: E402
from webdev import create_site, list_sites  # noqa: E402

try:
    from skills.learn_skill import handle_learn_request
except Exception:  # noqa: BLE001 - لو مجلد skills فيه مشكلة، جارفيس يكمل من غير تعلّم مهارات
    handle_learn_request = None

try:
    from neural_net.model import predict_intent
except Exception:  # noqa: BLE001 - لو NumPy مش موجودة، جارفيس يكمل من غير الشبكة
    predict_intent = None

try:
    from coder.debug import apply_fix as coder_apply_fix
    from coder.debug import debug_file as coder_debug_file
    from coder.debug import debug_file_safe as coder_debug_file_safe
    from coder.explain import explain_file as coder_explain_file
    from coder.generate import generate_function as coder_generate_function
    from coder.generate import save_generated as coder_save_generated
    from coder.scan import scan_file as coder_scan_file
except Exception:  # noqa: BLE001 - لو مجلد coder فيه مشكلة، جارفيس يكمل من غير مساعد المبرمج
    coder_explain_file = None
    coder_debug_file = None
    coder_debug_file_safe = None
    coder_apply_fix = None
    coder_generate_function = None
    coder_save_generated = None
    coder_scan_file = None

try:
    from llm.client import LLMClient
except Exception:  # noqa: BLE001 - لو مجلد llm فيه مشكلة، جارفيس يكمل من غير موديل لغوي
    LLMClient = None

try:
    from memory import Memory
except Exception:  # noqa: BLE001 - لو memory.py فيه مشكلة، جارفيس يكمل من غير ذاكرة
    Memory = None

try:
    from media.image import describe_image as media_describe_image
    from media.image import format_description as media_format_description
    from media.image import short_summary as media_image_short_summary
    from media.video import format_summary as media_format_summary
    from media.video import short_summary as media_video_short_summary
    from media.video import summarize_video as media_summarize_video
except Exception:  # noqa: BLE001 - لو مجلد media فيه مشكلة، جارفيس يكمل من غير فهم صور/فيديو
    media_describe_image = None
    media_format_description = None
    media_image_short_summary = None
    media_summarize_video = None
    media_format_summary = None
    media_video_short_summary = None

# الموديل اللغوي والذاكرة بيتعملوا بتأجيل (lazy) — عشان جارفيس يشتغل
# حتى لو Ollama مش مثبّت، وعشان الاختبارات تقدر تستبدلهم ببدائل وهمية.
_LLM = None
_MEMORY = None
MEMORY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")


def _get_llm():
    """عميل Ollama الوحيد — بيتعمل مرة واحدة. None لو مجلد llm مش موجود."""
    global _LLM
    if _LLM is None and LLMClient is not None:
        try:
            _LLM = LLMClient()
        except Exception:  # noqa: BLE001 - العميل مش لازم يوقّع البرنامج
            _LLM = False
    return _LLM or None


def _get_memory():
    """ذاكرة جارفيس الوحيدة — ملف memory.json محلي. None لو memory.py مش موجود."""
    global _MEMORY
    if _MEMORY is None and Memory is not None:
        try:
            _MEMORY = Memory(MEMORY_PATH)
        except Exception:  # noqa: BLE001 - الذاكرة مش لازم توقّع البرنامج
            _MEMORY = False
    return _MEMORY or None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "logs", "learning_log.csv")

# النية -> الأمر القياسي اللي جارفيس يعرف ينفذه (الأوامر الخطيرة مش هنا عمدًا —
# الشبكة مش بتنفذ أمر خطير لوحدها أبدًا، لازم الأمر يتكتب كامل ويتوافق عليه).
INTENT_TO_COMMAND = {
    "open_youtube": "افتح يوتيوب",
    "open_chrome": "افتح كروم",
    "open_blog": "افتح المدونة",
    "open_google": "افتح جوجل",
    "tell_time": "الساعة كام",
    "tell_date": "التاريخ ايه",
    "volume_up": "ارفع الصوت",
    "screenshot": "سكرين شوت",
}
DANGEROUS_INTENTS = {"delete_file", "install_program", "change_settings"}

HELP_TEXT_AR = (
    "الأوامر اللي أعرفها:\n"
    "• افتح يوتيوب / افتح كروم / افتح جوجل / افتح المدونة — فتح في المتصفح\n"
    "• الساعة كام / التاريخ ايه — الوقت والتاريخ\n"
    "• سكرين شوت / ارفع الصوت — من الجهاز\n"
    "• اعمل موقع <اسم> — يعمل موقع صغير (مثال: اعمل موقع mysite)\n"
    "• المواقع — يعرض المواقع اللي اتعملت\n"
    "• اتعلم مهارة <اسم> — يقترح مكتبة ويستنى موافقتك قبل التثبيت\n"
    "• امسح ملف <اسم> / ثبت برنامج / غير اعدادات — أوامر خطيرة، لازم (نعم)\n"
    "• وضع المحاضر / اشرح — شرح تعليمي خطوة بخطوة عن الأمن السيبراني + اختبار (اكتب: اختبرني)\n"
    "• اشرح الكود في demo/sample.py — شرح كود بايثون بالعربي سطر بسطر\n"
    "• شغّل demo/broken_example.py وصلّح الخطأ — يشغّل ملف ويشرح الغلط ويقترح إصلاحًا\n"
    "• اكتب دالة تجمع الأرقام الزوجية — يولّد دالة + اختبارها (بيستنى موافقتك قبل الحفظ)\n"
    "• افحص أمان demo/sample.py — فحص أمني دفاعي للكود (من غير كود هجومي)\n"
    "• اوصف الصورة media/sample.png — يوصف صورة بالعربي (أبعاد + ألوان + نص لو OCR مثبّت)\n"
    "• لخّص الفيديو media/sample.mp4 — يلخّص فيديو قصير (لحد 30 ثانية)\n"
    "• حالة الموديل — يقولك الموديل اللغوي (Ollama) شغال ولا لأ\n"
    "• افتكر ... — يحفظ حاجة عنك (مشروع/تفضيل/قرار) — عمره ما بيحفظ باسورد\n"
    "• إيه اللي فاكره عني؟ — يعرض كل اللي فاكره — انسى ... بيمسح\n"
    "• قف — يوقف أي تنفيذ وينام تاني\n"
    "• اخرج — يقفل جارفيس"
)
HELP_TEXT_EN = (
    "Commands I know:\n"
    "• open youtube / open chrome / open google / open blog — open in the browser\n"
    "• what time / what is the date — time and date\n"
    "• screenshot / volume up — device actions\n"
    "• new_site <name> — build a small site (example: new_site mysite)\n"
    "• list sites — show the sites you built\n"
    "• learn skill <name> — suggest a library, waits for your approval before installing\n"
    "• delete file <name> / install program / change system settings — dangerous, need (yes)\n"
    "• lecturer mode / explain — step-by-step cyber-awareness lessons + quiz (type: quiz me)\n"
    "• explain code in demo/sample.py — explain Python code in Arabic, line by line\n"
    "• run demo/broken_example.py and fix the error — run a file, explain the error, suggest a fix\n"
    "• write a function that sums even numbers — generate a function + its test (asks before saving)\n"
    "• security scan demo/sample.py — defensive security scan of code (no exploit code)\n"
    "• describe image media/sample.png — describe an image in Arabic (size + colors + text if OCR installed)\n"
    "• summarize video media/sample.mp4 — summarize a short video (up to 30 seconds)\n"
    "• model status — is the local language model (Ollama) running?\n"
    "• remember ... — save something about you (never a password)\n"
    "• what do you remember — show everything I remember — forget ... removes it\n"
    "• stop — stop everything and sleep again\n"
    "• exit — close Jarvis"
)


def _sleep_if_stop_requested():
    """لو اتقالت (قف) أثناء سؤال موافقة، نرجّع True عشان الحلقة تنيّم جارفيس."""
    if commands.STOP_REQUESTED:
        commands.STOP_REQUESTED = False
        return True
    return False


def log_event(text, intent, success):
    """يسجّل كل أمر في logs/learning_log.csv — ده وقود إعادة التدريب.
    success: True/False. التصحيح بيتضاف يدويًا في خانة corrected_intent.
    (V2-M5) تعقيم ضد حقن CSV: أي حقل يبدأ بـ = + - @ | % (بعد قصّ
    المسافات/التبويبات البادئة) بيتكتب ببادئة ' واحدة، عشان Excel
    ميعاملوش كصيغة ويتفّذها عند فتح الملف. النص بيفضل مقروءًا كما هو."""
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        exists = os.path.exists(LOG_PATH)
        # V2-M5: بادئة ' تمنع Excel من تنفيذ الحقل كصيغة (CSV Injection).
        safe_text = text if isinstance(text, str) else ""
        if safe_text.lstrip(" \t").startswith(("=", "+", "-", "@", "|", "%")):
            safe_text = "'" + safe_text
        safe_intent = intent if isinstance(intent, str) else ""
        if safe_intent.lstrip(" \t").startswith(("=", "+", "-", "@", "|", "%")):
            safe_intent = "'" + safe_intent
        with open(LOG_PATH, "a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if not exists:
                writer.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
            writer.writerow([datetime.datetime.now().isoformat(timespec="seconds"),
                             safe_text, safe_intent,
                             "yes" if success else "no", ""])
    except Exception:  # noqa: BLE001 - السجل مش لازم يوقّع البرنامج
        pass


def try_neural_intent(text, lang, input_func, print_func):
    """لما الأمر مش مكتوب حرفيًا، اسأل الشبكة عن نيته.
    يرجّع True لو نفذ حاجة، وFalse لو مفيش نموذج أو الثقة قليلة أو النية خطيرة."""
    if predict_intent is None:
        return False
    try:
        intent, conf = predict_intent(text)
    except Exception:  # noqa: BLE001
        return False
    if intent is None or conf < 0.6:
        return False
    if intent in DANGEROUS_INTENTS:
        # الشبكة فهمت إنها نية خطيرة — بس مش هننفذها من تخمين. لازم الأمر الكامل + موافقة.
        print_func("جارفيس:", "الشبكة فهمت إن ده أمر خطير — اكتب الأمر كامل بالظبط (مثلًا: امسح ملف test.txt) وهسألك عن الموافقة." if lang == "ar"
                   else "The network thinks this is a dangerous command — type the full command and I will ask for approval.")
        log_event(text, intent, False)
        return True
    if intent == "new_site":
        name = _extract_site_name(text)
        if not name:
            return False
        create_site(name, confirm_func=input_func)
        log_event(text, intent, True)
        return True
    if intent == "list_sites":
        sites = list_sites()
        print_func("جارفيس:", ("المواقع: " + (", ".join(sites) if sites else "لسه مفيش مواقع."))
                   if lang == "ar" else ("Sites: " + (", ".join(sites) if sites else "No sites yet.")))
        log_event(text, intent, True)
        return True
    command = INTENT_TO_COMMAND.get(intent)
    if not command:
        return False  # answer_question وغيرها: خلي knowledge.txt يتعامل معاها
    print_func("جارفيس:", f"(الشبكة فهمت قصدك: {intent} — ثقة {conf:.0%})" if lang == "ar"
               else f"(Network guessed your intent: {intent} — {conf:.0%} confidence)")
    handled = handle_command(command, lang, input_func)
    log_event(text, intent, handled)
    return handled


def detect_lang(text):
    """عربي لو فيه أي حرف عربي، غير كده إنجليزي."""
    for ch in text:
        if "\u0600" <= ch <= "\u06ff":
            return "ar"
    return "en"


def is_wake(text):
    """كلمة الصحيان: جارفيس / jarvis."""
    low = text.strip().lower()
    return "جارفيس" in text or "jarvis" in low


def load_knowledge(path="knowledge.txt"):
    """يقرأ ملف المعرفة ويرجّع قائمة (سؤال، جواب).
    لو الملف مش موجود، بيرجّع قايمة فاضية برسالة ودية — مش بيوقّع البرنامج.
    وبيضيف كمان أسئلة حزمة المعرفة السيبرانية من knowledge/cyber/*.md
    وأسئلة دروس وضع المحاضر من knowledge/lecturer/*.md
    (كل ملف فيه قسم أسئلة بصيغة س:/ج: نفس صيغة knowledge.txt)."""
    pairs = _load_qa_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), path))
    pairs.extend(load_cyber_knowledge())
    pairs.extend(load_lecturer_knowledge())
    return pairs


def load_cyber_knowledge():
    """أسئلة حزمة المعرفة السيبرانية (أمن دفاعي + شبكات + سحابة) من
    knowledge/cyber/*.md — كل ملف فيه أسئلة تدريب بصيغة س:/ج:."""
    pairs = []
    cyber_dir = os.path.join(BASE_DIR, "knowledge", "cyber")
    if not os.path.isdir(cyber_dir):
        return pairs
    for name in sorted(os.listdir(cyber_dir)):
        if name.endswith(".md"):
            pairs.extend(_load_qa_file(os.path.join(cyber_dir, name)))
    return pairs


# ---------- وضع المحاضر (Lecturer Mode) ----------
# شرح تعليمي دفاعي بالعربي من knowledge/lecturer/*.md — خطوة بخطوة،
# ومعاه اختبار سريع. مفيهوش أي كود هجومي ولا تعليمات لصنع برمجيات خبيثة.

LECTURER_LESSONS = [
    ("برنامج الفدية ببساطة", "01-ransomware-explained.md"),
    ("أساسيات الهندسة العكسية", "02-reverse-engineering-basics.md"),
    ("عائلات البرمجيات الخبيثة", "03-malware-families.md"),
    ("محاضرة توعية كاملة (10 دقايق)", "04-awareness-talk.md"),
]

LECTURER_TRIGGERS = ("وضع المحاضر", "وضع المعلم", "lecturer mode", "وضع الشرح")
LECTURER_OFF_PHRASES = ("اقفل وضع المحاضر", "اخرج من وضع المحاضر",
                        "اطفي وضع المحاضر", "الغي وضع المحاضر",
                        "turn off lecturer mode", "exit lecturer mode")
LECTURER_QUIZ_PHRASES = ("اختبرني", "اسألني", "quiz me", "quiz",
                         "اختبار سريع", "اعمل لي اختبار")
LECTURER_ANSWERS_PHRASES = ("وريني الإجابات", "وريني اجابات الاختبار",
                            "إجابات الاختبار", "اجابات الاختبار", "show answers")

# آخر اختبار اتعرض: قايمة (سؤال، جواب) — الإجابات بتظهر بأمر "وريني الإجابات".
_LAST_QUIZ = []


def load_lecturer_knowledge():
    """أسئلة دروس وضع المحاضر (توعية أمنية تعليمية دفاعية) من
    knowledge/lecturer/*.md — كل ملف فيه أسئلة تدريب بصيغة س:/ج:."""
    pairs = []
    lec_dir = os.path.join(BASE_DIR, "knowledge", "lecturer")
    if not os.path.isdir(lec_dir):
        return pairs
    for name in sorted(os.listdir(lec_dir)):
        if name.endswith(".md"):
            pairs.extend(_load_qa_file(os.path.join(lec_dir, name)))
    return pairs


def load_lecturer_lessons():
    """يرجّع قايمة (عنوان الدرس، أسئلة الدرس) لكل ملف في knowledge/lecturer/."""
    lessons = []
    lec_dir = os.path.join(BASE_DIR, "knowledge", "lecturer")
    if not os.path.isdir(lec_dir):
        return lessons
    for title, fname in LECTURER_LESSONS:
        full = os.path.join(lec_dir, fname)
        if os.path.isfile(full):
            lessons.append((title, _load_qa_file(full)))
    return lessons


def is_lecturer_trigger(text):
    """'وضع المحاضر' / 'lecturer mode' / 'اشرح ...' — بتشغّل وضع المحاضر."""
    low = (text or "").strip().lower()
    if any(t in low for t in LECTURER_TRIGGERS):
        return True
    return low.startswith("اشرح") or low.startswith("شرح") or low.startswith("explain")


def is_lecturer_off(text):
    low = (text or "").strip().lower()
    return any(t in low for t in LECTURER_OFF_PHRASES)


def is_quiz_request(text):
    low = (text or "").strip().lower()
    return any(t in low for t in LECTURER_QUIZ_PHRASES)


def is_quiz_answers_request(text):
    low = (text or "").strip().lower()
    return any(t in low for t in LECTURER_ANSWERS_PHRASES)


def lecturer_intro(lang="ar"):
    """رسالة دخول وضع المحاضر: الدروس الأربعة وإزاي تستخدمه."""
    if lang == "en":
        return ("Lecturer mode ON — I teach step by step, in Arabic, from the "
                "cyber-awareness lessons:\n"
                "1. Ransomware explained\n"
                "2. Reverse engineering basics\n"
                "3. Malware families\n"
                "4. Awareness talk (10 minutes)\n"
                "Ask about any lesson, or type: quiz me — for a quick quiz.\n"
                "To leave, type: turn off lecturer mode")
    return ("وضع المحاضر شغال — هشرح خطوة بخطوة بالعربي من دروس التوعية:\n"
            "1. برنامج الفدية ببساطة\n"
            "2. أساسيات الهندسة العكسية\n"
            "3. عائلات البرمجيات الخبيثة\n"
            "4. محاضرة توعية كاملة (10 دقايق)\n"
            "اسأل عن أي درس، أو اكتب: اختبرني — عشان اختبار سريع.\n"
            "للخروج من الوضع اكتب: اقفل وضع المحاضر")


def lecturer_format_answer(answer, lang="ar"):
    """تغليف إجابة المحاضر بأسلوب تعليمي: خطوة بخطوة + دعوة للاختبار."""
    if lang == "en":
        return (f"Let's take it step by step:\n{answer}\n"
                "Want another point, or a quick quiz? Type: quiz me")
    return (f"خلينا ناخدها خطوة بخطوة:\n{answer}\n"
            "عايز نقطة تانية ولا أختبرك؟ اكتب: اختبرني")


def lecturer_quiz_text():
    """اختبار سريع: سؤال واحد من كل درس (من غير الإجابات).
    الإجابات بتتخزن في _LAST_QUIZ وبتظهر بأمر 'وريني الإجابات'."""
    global _LAST_QUIZ
    _LAST_QUIZ = []
    lines = ["اختبار سريع — سؤال من كل درس، جاوب من اللي اتعلمته:"]
    n = 0
    for title, pairs in load_lecturer_lessons():
        if not pairs:
            continue
        q, a = pairs[0]
        _LAST_QUIZ.append((q, a))
        n += 1
        lines.append(f"{n}. ({title}) {q}")
    lines.append("لما تخلص، اكتب: وريني الإجابات")
    return "\n".join(lines)


def lecturer_quiz_answers_text():
    """إجابات آخر اختبار اتعرض — لو مفيش اختبار شغال، بيقول كده."""
    if not _LAST_QUIZ:
        return "لسه مفيش اختبار شغال — اكتب: اختبرني الأول."
    lines = ["إجابات الاختبار:"]
    for i, (q, a) in enumerate(_LAST_QUIZ, 1):
        lines.append(f"{i}. {q}\n   الإجابة: {a}")
    return "\n".join(lines)


def _load_qa_file(full):
    """يقرأ ملف أسئلة بصيغة س:/ج: ويرجّع قائمة (سؤال، جواب).
    ملف مش موجود = قايمة فاضية، من غير ما يوقّع البرنامج."""
    pairs = []
    question = None
    try:
        f = open(full, encoding="utf-8")
    except FileNotFoundError:
        if os.path.basename(full) == "knowledge.txt":
            print("جارفيس: ملف knowledge.txt مش موجود — هكمّل من غير أسئلة جاهزة. رجّع الملف لمكانه.")
        return []
    with f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("س:"):
                question = line[2:].strip()
            elif line.startswith("ج:") and question is not None:
                pairs.append((question, line[2:].strip()))
                question = None
    return pairs


def boot_lines():
    """سطور تشغيل زي آيرون مان — نفس السطور اللي في startup/hud.html.
    بترجع قايمة سطور (عربي + إنجليزي) بحالة النظام الحالية."""
    import datetime

    backend_ok = os.path.isfile(os.path.join(BASE_DIR, "backend", "app.py"))
    neural_ok = predict_intent is not None
    try:
        knowledge_count = len(load_knowledge())
    except Exception:  # noqa: BLE001 - المعرفة مش لازم توقّع التشغيل
        knowledge_count = 0
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    return [
        "==============================================",
        "  J.A.R.V.I.S. ONLINE  —  جارفيس شغال",
        "==============================================",
        f"[OK] Systems check — فحص الأنظمة  |  {now}",
        "[OK] Backend — الباك-إند: موجود" if backend_ok else "[--] Backend — الباك-إند: مش موجود",
        "[OK] Neural net — الشبكة العصبية: جاهزة" if neural_ok else "[--] Neural net — الشبكة العصبية: مش مثبّتة (NumPy)",
        f"[OK] Knowledge — ملف المعرفة: {knowledge_count} سؤال وجواب",
        "[OK] Language — اللغة: عربي + English",
        "[OK] Voice & clap — الصوت والتسقيف: جاهز (شغّل: python jarvis.py --voice)",
        "Good morning Ahmed — صباح الخير يا أحمد",
        "==============================================",
    ]


def print_boot_sequence(print_func=print):
    """يطبع سطور التشغيل في التيرمينال."""
    for line in boot_lines():
        print_func(line)


def find_answer(pairs, user_text):
    """يدوّر على سؤال فيه نفس كلام المستخدم (عربي أو إنجليزي).
    مش أي كلمة مشتركة تكفي: لازم تطابق تام، أو كلمتين محتوى مشتركتين
    على الأقل، أو تشابه عالي (0.8) — عشان "ازاي افتح يوتيوب؟" متجاوبش
    بإجابة "ازاي اذاكر انجليزي؟"، و"I am" لوحدها مترجعش "أنا أحمد"."""
    user = user_text.strip().lower()
    if not user:
        return None
    user_words = _content_words(user)
    best = None
    best_score = (0, 0.0)
    for question, answer in pairs:
        q = question.strip().lower()
        if user == q:
            return answer
        q_words = _content_words(q)
        shared = len(user_words & q_words)
        ratio = difflib.SequenceMatcher(None, user, q).ratio()
        # F-NEW-1: سؤال بكلمة محتوى واحدة ("ما هو جارفيس؟" — كلمة المحتوى
        # الوحيدة "جارفيس") لازم يطابق سؤال بنفس الكلمة ("مين جارفيس؟").
        # القاعدة: لو أصغر مجموعة كلمات محتوى مغطاة بالكامل بالمشتركة،
        # دي إجابة — مش تخمين. "I am" لوحدها مفيهاش كلمات محتوى أصلًا،
        # فمبترجعش حاجة؛ و"ازاي افتح يوتيوب؟" مشتركتها صفر مع أسئلة المذاكرة.
        subset_covered = (
            shared >= 1 and q_words and user_words
            and shared == min(len(user_words), len(q_words))
        )
        if shared >= 2 or ratio >= 0.8 or subset_covered:
            score = (shared, ratio)
            if score > best_score:
                best, best_score = answer, score
    return best


# كلمات وظيفية (مش محتوى): وجودها لوحدها مش دليل إن السؤال هو المقصود.
_STOPWORDS = {
    # إنجليزي
    "i", "am", "is", "are", "was", "were", "the", "a", "an", "to", "do", "does",
    "did", "what", "how", "who", "whom", "whose", "you", "your", "me", "my",
    "it", "its", "in", "on", "of", "for", "and", "or", "but", "he", "she", "we",
    "they", "this", "that", "there", "here", "can", "could", "would", "should",
    "will", "shall", "may", "might", "be", "been", "being", "have", "has", "had",
    "as", "at", "by", "from", "with", "about", "into", "over", "after", "before",
    "when", "where", "why", "which", "so", "if", "not", "no", "yes", "please",
    # عربي
    "ما", "هو", "هي", "في", "من", "إلى", "الى", "على", "أنا", "انا", "انت",
    "ازاي", "إزاي", "كيف", "ايه", "إيه", "ماذا", "ده", "دي", "هل", "يا",
    "و", "أو", "او", "لا", "مش", "مين", "فين", "امتى", "ليه",
}


def _content_words(text):
    """كلمات المحتوى في النص: حروف/أرقام، من غير كلمات وظيفية وحروف مفردة.
    علامات الترقيم (؟ ? ! . ،) بتتشال من آخر الكلمة — عشان "اسمك؟"
    و"اسمك" يبقوا نفس الكلمة (الـ ؟ العربية كانت بتلزق في الكلمة)."""
    words = re.findall(r"[\w\u0600-\u06ff]+", text.lower())
    return {w.strip("؟?!.،؛:") for w in words
            if w.strip("؟?!.،؛:") not in _STOPWORDS and len(w.strip("؟?!.،؛:")) > 1}


# بادئات أوامر بناء المواقع — الأطول الأول (عشان "create a site" قبل "create site").
_SITE_PREFIXES = ("اعمل موقع", "create a site", "create site", "make a site",
                  "build a site", "build site", "new_site", "new site")


def _extract_site_name(text):
    """يطلع اسم الموقع من الأمر بعد شيل فعل الأمر كله.
    "create site mysite" -> "mysite" (مش "create")."""
    t = (text or "").strip()
    low = t.lower()
    for prefix in _SITE_PREFIXES:
        if low.startswith(prefix):
            rest = t[len(prefix):].strip().split()
            return rest[0] if rest else None
    return None


def handle_webdev(text, lang, input_func=None):
    """أوامر بناء المواقع: 'اعمل موقع mysite' أو 'new_site mysite' أو 'create site mysite'."""
    name = _extract_site_name(text)
    low = text.strip().lower()
    if name is None and (low.startswith(_SITE_PREFIXES) or "اعمل موقع" in text):
        print("جارفيس:", "اعمل موقع إيه؟ اكتب مثلًا: اعمل موقع mysite" if lang == "ar"
              else "What site name? Example: new_site mysite")
        return True
    if name:
        create_site(name, confirm_func=input_func)
        return True
    return False


# ---------- مساعد المبرمج (coder/) ----------
# شرح/تصحيح/توليد/فحص أمني — قواعد + AST، مش LLM (شوف coder/__init__.py).
# في وضع الصوت: الملخص القصير بس اللي بيتقال صوت، والتفاصيل بتتطبع بس —
# عشان جارفيس ميقراش 200 سطر بصوت. (voice/jarvis_voice.py بينطق سطور
# "جارفيس:" بس، فالتفاصيل بتتطبع بأول مختلف.)

_CODER_AVAILABLE = coder_explain_file is not None


def _resolve_code_path(text):
    """يطلع مسار ملف .py من الأمر، جوّه مجلد المشروع بس.
    بيرفض '..' والمسارات المطلقة برّه المشروع — عشان مفيش حد يقرأ ملفات برّه."""
    for token in (text or "").replace(",", " ").split():
        token = token.strip("\"'").strip()
        if token.lower().endswith(".py"):
            if ".." in token:
                return None
            if os.path.isabs(token):
                full = os.path.realpath(token)
            else:
                full = os.path.realpath(os.path.join(BASE_DIR, token))
            # realpath قبل الفحص (V2-L5): بيحلّ الروابط الرمزية — رابط رمزي
            # جوّه المشروع يشير لملف برّه كان بيعدّي من abspath.
            if not full.startswith(os.path.realpath(BASE_DIR) + os.sep):
                return None
            return full
    return None


def _coder_reply(print_func, summary, details=None):
    """رد مساعد المبرمج: الملخص بيتقال (صوت) وبيتطبع، والتفاصيل بتتطبع بس."""
    print_func("جارفيس:", summary)
    if details:
        print_func(details)


def handle_coder(text, lang, input_func, print_func):
    """أوامر مساعد المبرمج. يرجّع True لو اتعامل مع الأمر، وFalse لو مش أمر كود."""
    if not _CODER_AVAILABLE:
        return False
    low = text.strip().lower()

    # --- اشرح الكود في <file> ---
    if ("اشرح الكود" in text or "اشرح كود" in text
            or "explain code" in low or "explain the code" in low):
        path = _resolve_code_path(text)
        if not path:
            _coder_reply(print_func,
                         "اشرح كود إيه؟ اكتب مثلًا: اشرح الكود في demo/sample.py" if lang == "ar"
                         else "Explain which code? Example: explain code in demo/sample.py")
            return True
        full, short = coder_explain_file(path)
        if full is None:
            _coder_reply(print_func, short)
        else:
            _coder_reply(print_func, short, full)
        log_event(text, "coder_explain", full is not None)
        return True

    # --- شغّل <file> وصلّح الخطأ ---
    if ("صلّح الخطأ" in text or "صلح الخطا" in text or "صلح الغلط" in text
            or "debug" in low or "fix the error" in low
            or (".py" in text and any(w in low.split() for w in ("run", "شغّل", "شغل", "جرّب", "جرب")))):
        path = _resolve_code_path(text)
        if not path:
            _coder_reply(print_func,
                         "أشغّل ملف إيه؟ اكتب مثلًا: شغّل demo/broken_example.py وصلّح الخطأ" if lang == "ar"
                         else "Run which file? Example: run demo/broken_example.py and fix the error")
            return True
        # V2-C1: التشغيل بعد موافقة صريحة "نعم" (مرة واحدة لكل ملف في
        # الجلسة) — debug_file_safe بيسأل قبل أي تنفيذ، ولو اترفض بيرجّع
        # ApprovalRefused من غير ما يشغّل أي حاجة.
        result = coder_debug_file_safe(path, input_func=input_func, lang=lang)
        if result.get("error_type") == "ApprovalRefused":
            _coder_reply(print_func,
                         result.get("error_message")
                         or ("ألغيت التشغيل — مفيش أي حاجة اتنفذت." if lang == "ar"
                             else "Run cancelled — nothing was executed."))
            log_event(text, "coder_debug", False)
            return True
        if result["ok"]:
            out = (result.get("stdout") or "").strip()
            _coder_reply(print_func,
                         "الملف اشتغل تمام من غير أي غلط." if lang == "ar"
                         else "The file ran fine with no errors.",
                         f"المخرجات:\n{out}" if out else None)
            log_event(text, "coder_debug", True)
            return True
        err = result.get("error_type") or "Error"
        line = result.get("error_line")
        where = f" في السطر {line}" if line else ""
        _coder_reply(print_func,
                     f"الملف وقع بغلط {err}{where}." if lang == "ar"
                     else f"The file crashed with {err}{where}.",
                     f"{result['explanation']}\n\nالاقتراح: {result['fix']}")
        log_event(text, "coder_debug", False)
        fix_id = result.get("fix_id")
        if fix_id:
            try:
                answer = input_func("جارفيس: أطبّق الإصلاح الجاهز ده؟ (نعم/لا): ").strip().lower()
            except (EOFError, StopIteration):
                answer = ""
            if answer in ("نعم", "yes", "y"):
                ok, msg = coder_apply_fix(path, fix_id)
                _coder_reply(print_func, msg)
            else:
                _coder_reply(print_func,
                             "تمام — مفيش حاجة اتغيرت في الملف." if lang == "ar"
                             else "OK — nothing changed in the file.")
        return True

    # --- اكتب دالة ... ---
    if ("اكتب دالة" in text or "اعمل دالة" in text
            or "write a function" in low or "write function" in low):
        desc = text
        for prefix in ("اكتب دالة", "اعمل دالة", "write a function", "write function"):
            if prefix in desc.lower():
                idx = desc.lower().find(prefix)
                desc = desc[idx + len(prefix):].strip()
                break
        if not desc:
            _coder_reply(print_func,
                         "أكتب دالة بتعمل إيه؟ اكتب مثلًا: اكتب دالة تجمع الأرقام الزوجية" if lang == "ar"
                         else "Write a function that does what? Example: write a function that sums even numbers")
            return True
        name, code, test_code, known = coder_generate_function(desc)
        llm_used = False
        if not known:
            # النمط مش من الـ 9 الجاهزين — جرّب الموديل اللغوي (لو شغال).
            # لو مش شغال، بنرجع للهيكل الفاضي وبنقول كده صراحة.
            llm = _get_llm()
            if llm is not None and llm.is_available():
                generated = llm.ask_code(desc, lang=lang)
                if generated is not None and generated[0] == "refused":
                    # V2-M2: الموديل رفض التوليد (كود خطر) — اعرض الرفض فقط،
                    # ولا تعرضه ككود ولا تحفظه أبدًا.
                    _coder_reply(print_func, generated[1])
                    log_event(text, "coder_generate", False)
                    return True
                if generated is not None:
                    name, code, test_code = generated
                    known = True
                    llm_used = True
        summary = (f"ولّدت الدالة «{name}» — ودي معاها اختبار صغير." if known and lang == "ar"
                   else f"Generated the function '{name}' — with a small test." if known
                   else "النمط ده مش معروف عندي لسه — عملت هيكل دالة فاضي بالوصف، كمّل المنطق بنفسك." if lang == "ar"
                   else "I don't know that pattern yet — I made an empty function skeleton from your description; fill in the logic yourself.")
        if llm_used:
            summary = ("(من الموديل اللغوي) " + summary) if lang == "ar" else "(From the language model) " + summary
        _coder_reply(print_func, summary, f"الكود:\n{code}\nالاختبار:\n{test_code}")
        saved, msg = coder_save_generated(name, code, test_code, confirm_func=input_func)
        _coder_reply(print_func, msg)
        log_event(text, "coder_generate", saved)
        return True

    # --- افحص أمان <file> ---
    if ("افحص أمان" in text or "افحص امان" in text or "افحص الكود" in text
            or "security scan" in low or "scan security" in low):
        path = _resolve_code_path(text)
        if not path:
            _coder_reply(print_func,
                         "أفحص ملف إيه؟ اكتب مثلًا: افحص أمان demo/sample.py" if lang == "ar"
                         else "Scan which file? Example: security scan demo/sample.py")
            return True
        findings, report = coder_scan_file(path)
        if findings is None:
            _coder_reply(print_func, report)
            log_event(text, "coder_scan", False)
        else:
            high = sum(1 for f in findings if f["severity"] == "عالية")
            summary = ("الملف نضيف — مفيش أنماط خطيرة معروفة." if not findings and lang == "ar"
                       else "The file is clean — no known dangerous patterns." if not findings
                       else f"لقيت {len(findings)} مشكلة ({high} عالية الخطورة)." if lang == "ar"
                       else f"Found {len(findings)} issue(s) ({high} high severity).")
            _coder_reply(print_func, summary, report)
            log_event(text, "coder_scan", True)
        return True

    return False


# ---------- فهم الصور والفيديو (media/) ----------
# أوفلاين على جهاز أحمد: تحليل Pillow + OCR لو مثبّت + موديل رؤية
# محلي لو شغال. مفيش صورة بتتبعت للإنترنت، ومفيش تعرّف وشوش أبدًا.

_MEDIA_AVAILABLE = media_describe_image is not None
_MEDIA_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif",
               ".mp4", ".mov", ".mkv", ".webm", ".avi")
_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")


def _resolve_media_path(text):
    """يطلع مسار ملف وسائط من الأمر، جوّه مجلد المشروع بس.
    بيرفض '..' والمسارات المطلقة برّه المشروع — زي ملفات الكود."""
    for token in (text or "").replace(",", " ").split():
        token = token.strip("\"'").strip()
        if token.lower().endswith(_MEDIA_EXTS):
            if ".." in token:
                return None
            if os.path.isabs(token):
                full = os.path.realpath(token)
            else:
                full = os.path.realpath(os.path.join(BASE_DIR, token))
            # realpath قبل الفحص (V2-L5): بيحلّ الروابط الرمزية.
            if not full.startswith(os.path.realpath(BASE_DIR) + os.sep):
                return None
            return full
    return None


def handle_media(text, lang, input_func, print_func):
    """أوامر فهم الوسائط. يرجّع True لو اتعامل مع الأمر، وFalse لو مش أمر وسائط."""
    if not _MEDIA_AVAILABLE:
        return False
    low = text.strip().lower()
    is_image = ("اوصف الصورة" in text or "اوصف صورة" in text or "اوصف" in text and "صورة" in text
                or "describe image" in low or "describe the image" in low
                or "what is in this image" in low or "what's in this image" in low)
    is_video = ("لخّص الفيديو" in text or "لخص الفيديو" in text or "لخّص فيديو" in text
                or "summarize video" in low or "summarize the video" in low
                or "summarise video" in low)
    if not is_image and not is_video:
        return False
    path = _resolve_media_path(text)
    if not path:
        _coder_reply(print_func,
                     "أوصف/ألخّص ملف إيه؟ اكتب مثلًا: اوصف الصورة media/sample.png" if lang == "ar"
                     else "Describe/summarize which file? Example: describe image media/sample.png")
        return True
    if is_video or path.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".avi")):
        info = media_summarize_video(path)
        if "error" in info:
            _coder_reply(print_func, info["error"])
        else:
            _coder_reply(print_func, media_video_short_summary(info, lang),
                         media_format_summary(info, lang))
        log_event(text, "media_summarize_video", "error" not in info)
        return True
    info = media_describe_image(path)
    if "error" in info:
        _coder_reply(print_func, info["error"])
    else:
        _coder_reply(print_func, media_image_short_summary(info, lang),
                     media_format_description(info, lang))
    log_event(text, "media_describe_image", "error" not in info)
    return True


def main(input_func=input, print_func=print, show_hud=False, voice_greeting_done=False):
    """voice_greeting_done: في وضع الصوت، VoiceSession.run() قالت تحية
    الصحيان خلاص — فأول صحيان جوّه main مبيقولهاش تاني (منع التكرار)."""
    if show_hud:
        # افتح شاشة التشغيل (HUD) في المتصفح — بس لو اتطلبت بـ --hud.
        try:
            import webbrowser
            hud = os.path.join(BASE_DIR, "startup", "hud.html")
            if os.path.isfile(hud):
                webbrowser.open("file://" + hud)
        except Exception:  # noqa: BLE001 - الـ HUD مش لازم يوقّع البرنامج
            pass
    print_boot_sequence(print_func)
    pairs = load_knowledge()
    lecturer_pairs = load_lecturer_knowledge()
    awake = False
    lecturer_mode = False
    print_func("جارفيس نايم... اكتب (جارفيس) أو (jarvis) عشان تصحّيه.")
    print_func(f"Jarvis is sleeping... type (jarvis) to wake him. | أنا عارف {len(pairs)} سؤال وجواب من knowledge.txt.")
    print_func("ملحوظة: دي النسخة الكتابية. للصوت والتسقيف شغّل: python jarvis.py --voice (شوف README.md).")
    print_func("اكتب (مساعدة) عشان تشوف الأوامر — و(قف) عشان أنيّمه، و(اخرج) عشان تقفل.")
    while True:
        try:
            user_text = input_func("أنت: ").strip()
        except (EOFError, StopIteration):
            # F-NEW-3: جلسة مكتوبة خلصت من غير إجابة تأكيد — نقفل بهدوء
            # بدل ما StopIteration توقّع الجلسة كلها.
            break
        if not user_text:
            continue
        lang = detect_lang(user_text)
        low = user_text.lower()

        # الخروج — في أي وقت
        if low in ("اخرج", "exit", "quit"):
            print_func("جارفيس:", "مع السلامة! ذاكر إنجليزي ساعتين النهاردة 😉" if lang == "ar"
                       else "Goodbye! Study English for two hours today 😉")
            break
        # كلمة الإيقاف — بتوقف أي تنفيذ وبتنيّم جارفيس تاني
        if low in ("قف", "stop"):
            awake = False
            print_func("جارفيس:", "وقفت. أنا نايم تاني — اكتب جارفيس عشان تصحيني." if lang == "ar"
                       else "Stopped. Sleeping again — type jarvis to wake me.")
            continue
        # الصحيان
        if not awake:
            if is_wake(user_text):
                awake = True
                # في وضع الصوت التحية اتقالت خلاص في VoiceSession.run() —
                # منقولهاش تاني هنا (بتتخطى مرة واحدة بس، وبعدها كل صحيان
                # بيحيّي عادي).
                if not voice_greeting_done:
                    print_func("جارفيس:", "نعم يا أحمد؟ أنا صاحي. اديني مهمة." if lang == "ar"
                               else "Yes Ahmed? I am awake. Give me a task.")
                voice_greeting_done = False
            else:
                print_func("جارفيس: ... (نايم — اكتب جارفيس عشان تصحيني)" if lang == "ar"
                           else "Jarvis: ... (sleeping — type jarvis to wake me)")
            continue

        # وهو صاحي: لو قال جارفيس تاني، دي تحية مش أمر
        if is_wake(user_text) and len(user_text.strip()) <= 10:
            print_func("جارفيس:", "أنا صاحي يا أحمد، اديني مهمة." if lang == "ar" else "I am awake Ahmed, give me a task.")
            continue
        # أمر المساعدة — قايمة الأوامر
        if low in ("مساعدة", "help", "المساعدة", "الأوامر"):
            print_func("جارفيس:", HELP_TEXT_AR if lang == "ar" else HELP_TEXT_EN)
            continue
        # مساعد المبرمج — قبل وضع المحاضر عشان "اشرح الكود" بتبدأ بـ "اشرح"
        # زي أمر المحاضر، فلازم الكود يتفحص الأول.
        if handle_coder(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # فهم الصور والفيديو — قبل وضع المحاضر عشان "اوصف" مش أمر محاضر.
        if handle_media(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # وضع المحاضر — تشغيل / إيقاف / اختبار سريع / إجابات الاختبار
        if is_lecturer_off(user_text):
            lecturer_mode = False
            print_func("جارفيس:", "قفلت وضع المحاضر — رجعت للوضع العادي." if lang == "ar"
                       else "Lecturer mode off — back to normal.")
            continue
        if is_lecturer_trigger(user_text):
            lecturer_mode = True
            log_event(user_text, "lecturer_mode", True)
            intro = lecturer_intro(lang)
            # لو الأمر نفسه فيه سؤال ("اشرح لي برنامج الفدية")،
            # نجاوبه مع المقدمة على طول بدل ما نستنى سؤال تاني.
            topic_answer = find_answer(lecturer_pairs, user_text)
            extra = f"\n\n{lecturer_format_answer(topic_answer, lang)}" if topic_answer else ""
            print_func("جارفيس:", intro + extra)
            continue
        if is_quiz_request(user_text):
            lecturer_mode = True
            log_event(user_text, "lecturer_quiz", True)
            print_func("جارفيس:", lecturer_quiz_text())
            continue
        if is_quiz_answers_request(user_text):
            log_event(user_text, "lecturer_quiz_answers", True)
            print_func("جارفيس:", lecturer_quiz_answers_text())
            continue
        # حالة الموديل اللغوي — بيقول الحقيقة: شغال ولا مش شغال (من غير تخمين).
        if low in ("حالة الموديل", "حالة النموذج", "model status", "llm status",
                   "الموديل شغال؟", "النموذج شغال؟", "حالة الـ llm"):
            llm = _get_llm()
            if llm is None:
                print_func("جارفيس:", "الموديل اللغوي مش مثبّت في النسخة دي — شوف LLM-SETUP.md." if lang == "ar"
                           else "The language model is not installed in this build — see LLM-SETUP.md.")
            else:
                print_func("جارفيس:", llm.status_text(lang))
            continue
        # الذاكرة الدائمة — "افتكر ..." / "إيه اللي فاكره عني؟" / "انسى ..."
        # (الباسوردات بتترفض في memory.py نفسه — من غير ما تتخزن.)
        if user_text.startswith("افتكر ") or low.startswith("remember "):
            mem = _get_memory()
            if mem is None:
                print_func("جارفيس:", "الذاكرة مش شغالة في النسخة دي." if lang == "ar"
                           else "Memory is not available in this build.")
            else:
                fact = user_text[len("افتكر "):].strip() if user_text.startswith("افتكر ") else user_text[len("remember "):].strip()
                ok, msg = mem.remember(fact)
                log_event(user_text, "memory_remember", ok)
                print_func("جارفيس:", msg)
            continue
        if low in ("إيه اللي فاكره عني؟", "ايه اللي فاكره عني؟", "فاكر إيه عني؟",
                   "فاكر ايه عني؟", "إيه اللي فاكره عني", "what do you remember",
                   "what do you remember about me", "what do you remember?"):
            mem = _get_memory()
            if mem is None:
                print_func("جارفيس:", "الذاكرة مش شغالة في النسخة دي." if lang == "ar"
                           else "Memory is not available in this build.")
            else:
                print_func("جارفيس:", mem.summary_text(lang))
            continue
        if user_text.startswith("انسى ") or low.startswith("forget "):
            mem = _get_memory()
            if mem is None:
                print_func("جارفيس:", "الذاكرة مش شغالة في النسخة دي." if lang == "ar"
                           else "Memory is not available in this build.")
            else:
                target = user_text[len("انسى "):].strip() if user_text.startswith("انسى ") else user_text[len("forget "):].strip()
                removed = mem.forget(target)
                log_event(user_text, "memory_forget", removed > 0)
                print_func("جارفيس:", f"تمام، نسيت {removed} حاجة." if lang == "ar"
                           else f"OK, I forgot {removed} item(s).")
            continue
        # تعلّم مهارة جديدة — بموافقة الأول (شوف skills/learn_skill.py)
        if ("اتعلم مهارة" in user_text or "learn skill" in low or "learn a skill" in low) and handle_learn_request:
            if handle_learn_request(user_text, lang, input_func):
                continue
        # عرض المواقع اللي اتعملت
        if "المواقع" in user_text or "list sites" in low or "my sites" in low:
            sites = list_sites()
            print_func("جارفيس:", ("المواقع: " + (", ".join(sites) if sites else "لسه مفيش مواقع."))
                       if lang == "ar" else ("Sites: " + (", ".join(sites) if sites else "No sites yet.")))
            continue
        # بناء موقع
        if handle_webdev(user_text, lang, input_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # أوامر الجهاز (آمنة على طول / خطيرة بموافقة)
        if handle_command(user_text, lang, input_func):
            # سجّل النية الحقيقية مش "command"، والرفض success=no (مش yes).
            outcome = commands.LAST_OUTCOME
            log_event(user_text, outcome.get("intent") or "command",
                      bool(outcome.get("success")))
            if _sleep_if_stop_requested():
                awake = False
            continue
        # الأمر مش مكتوب حرفيًا؟ اسأل الشبكة العصبية عن نيته أولًا.
        if try_neural_intent(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # سؤال وجواب من ملف المعرفة
        answer = find_answer(pairs, user_text)
        if answer:
            log_event(user_text, "answer_question", True)
            if lecturer_mode:
                # في وضع المحاضر: إجابة المحاضر بتتغلّف بأسلوب تعليمي
                # (خطوة بخطوة + دعوة للاختبار)؛ وغيرها بتترد زي ما هي.
                lec_answer = find_answer(lecturer_pairs, user_text)
                if lec_answer:
                    print_func("جارفيس:", lecturer_format_answer(lec_answer, lang))
                else:
                    print_func("جارفيس:", answer)
            else:
                print_func("جارفيس:", answer)
        else:
            # سؤال مفتوح مش في المعرفة — جرّب الموديل اللغوي (لو شغال).
            # لو مش شغال، بنقول كده صراحة وبنرجّع للمعرفة المحفوظة.
            llm = _get_llm()
            llm_reply = None
            if llm is not None and llm.is_available():
                llm_reply = llm.ask(user_text, lang=lang)
            if llm_reply:
                log_event(user_text, "llm_answer", True)
                print_func("جارفيس:", "(من الموديل اللغوي) " + llm_reply if lang == "ar"
                           else "(From the language model) " + llm_reply)
            else:
                log_event(user_text, "unknown", False)
                print_func("جارفيس:", "مش عارف الإجابة دي لسه — ضيفها في ملف knowledge.txt. (الموديل اللغوي مش شغال دلوقتي، بجاوب من المعرفة المحفوظة — شوف LLM-SETUP.md.)" if lang == "ar"
                           else "I do not know that yet — add it to knowledge.txt. (The language model is not running right now, so I am answering from saved knowledge — see LLM-SETUP.md.)")


if __name__ == "__main__":
    if "--voice" in sys.argv:
        # وضع الصوت (v2): صحيان بالتسقيف/كلمة + استماع + رد صوتي.
        # من غير --voice بيشتغل بالكتابة زي قبل كده بالظبط.
        from voice.jarvis_voice import run_voice
        run_voice(show_hud="--hud" in sys.argv)
    else:
        main(show_hud="--hud" in sys.argv)
