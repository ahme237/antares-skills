# jarvis.py — جارفيس v1 (نسخة أولى للمبتدئين)
# بصراحة قبل أي حاجة:
# - ده مش نموذج ذكاء اصطناعي زي Muse، ومش شبكة عصبية، ومش بيتطوّر لوحده.
# - ده برنامج بايثون بسيط: بيسمع كلمة "جارفيس" (كتابةً في النسخة دي)،
#   بيرد من ملف knowledge.txt، وبينفذ أوامر جهاز بسيطة من commands.py،
#   وبيعمل هيكل موقع من webdev.py، وبيتعلّم مهارات جديدة بس بموافقتك من skills/learn_skill.py.
# - فيه شبكة عصبية صغيرة (neural_net/) بتصنّف نية الأمر لما يتقال بصياغة مختلفة،
#   وبيسجّل كل أمر في logs/learning_log.csv عشان إعادة التدريب (neural_net/retrain.py).
#   الشبكة دي مصنّف نوايا بس — مش LLM ومش بتعدّل نفسها.
# - مخه الحقيقي هو نظام وكلاء مبني من الصفر (agent/): مخطط بيقسّم المهمة
#   لخطوات، وفريق وكلاء (باحث/مبرمج/كاتب/مسوّق/مراجع) بينفذها، ومراجع
#   بيراجع النتيجة. ومعاه وكيل تسويق قوي (marketing/) من قواعد وتماثيل
#   ومعرفة من knowledge/marketing/. الموديل اللغوي المحلي (llm/) إضافة
#   اختيارية مطفية افتراضيًا — مش مخ جارفيس (شوف AGENT-BRAIN.md).
# - الصوت والتسقيف (clap) في voice/ من v2: شغّل بـ python jarvis.py --voice.
#   الكود جاهز ومختبَر على صوت اصطناعي، بس التجربة الحية بالمايك لازم
#   تتم على جهاز أحمد نفسه (الـ VM هنا مفيهوش مايك) — شوف voice/test_mic.py.
# - التحكم الكامل (admin) مش مفتوح لوحده: الأوامر الخطيرة لازم "نعم" صريحة كل مرة.

import csv
import datetime
import difflib
import json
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
    from agent.planner import format_plan as agent_format_plan
    from agent.planner import plan_summary as agent_plan_summary
    from agent.planner import plan_task as agent_plan_task
    from agent.router import decide as agent_decide
    from agent.router import route as agent_route
    from agent.team import run_team as agent_run_team
except Exception:  # noqa: BLE001 - لو مجلد agent فيه مشكلة، جارفيس يكمل من غير مخ الوكلاء
    agent_plan_task = None
    agent_format_plan = None
    agent_plan_summary = None
    agent_route = None
    agent_decide = None
    agent_run_team = None

try:
    from marketing.budget import format_budget as marketing_format_budget
    from marketing.budget import plan_budget as marketing_plan_budget
    from marketing.campaign import campaign_summary as marketing_campaign_summary
    from marketing.campaign import format_campaign as marketing_format_campaign
    from marketing.campaign import plan_campaign as marketing_plan_campaign
    from marketing.competitors import analyze_competitor as marketing_analyze_competitor
    from marketing.competitors import format_analysis as marketing_format_analysis
    from marketing.copy import format_ad as marketing_format_ad
    from marketing.copy import generate_ad as marketing_generate_ad
    from marketing.copy import resolve_style as marketing_resolve_style
    from marketing.email import format_email as marketing_format_email
    from marketing.email import marketing_email as marketing_marketing_email
    from marketing.seo import format_seo as marketing_format_seo
    from marketing.seo import seo_keywords as marketing_seo_keywords
    from marketing.social import format_post as marketing_format_post
    from marketing.social import resolve_platform as marketing_resolve_platform
    from marketing.social import social_post as marketing_social_post
except Exception:  # noqa: BLE001 - لو مجلد marketing فيه مشكلة، جارفيس يكمل من غير تسويق
    marketing_plan_campaign = None
    marketing_format_campaign = None
    marketing_campaign_summary = None
    marketing_generate_ad = None
    marketing_format_ad = None
    marketing_resolve_style = None
    marketing_social_post = None
    marketing_format_post = None
    marketing_resolve_platform = None
    marketing_seo_keywords = None
    marketing_format_seo = None
    marketing_marketing_email = None
    marketing_format_email = None
    marketing_analyze_competitor = None
    marketing_format_analysis = None
    marketing_plan_budget = None
    marketing_format_budget = None

try:
    from mcp.client import MCPClient, MCPError
    from mcp.registry import ToolRegistry, load_servers_config
except Exception:  # noqa: BLE001 - لو مجلد mcp فيه مشكلة، جارفيس يكمل من غير MCP
    MCPClient = None
    MCPError = Exception
    ToolRegistry = None
    load_servers_config = None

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
    """عميل Ollama الوحيد — بيتعمل مرة واحدة. None لو مجلد llm مش موجود.
    الموديل اللغوي إضافة اختيارية ومطفية افتراضيًا (شوف AGENT-BRAIN.md):
    مخ جارفيس هو نظام الوكلاء المبني من الصفر، مش الـ LLM.
    التفعيل الصريح بس: JARVIS_LLM_ENABLED=1. لو اتضبط قبل كده (مثلًا
    في اختبار بيحط _LLM يدويًا)، بنرجّعه زي ما هو."""
    global _LLM
    if _LLM is None:
        if os.environ.get("JARVIS_LLM_ENABLED") != "1":
            return None
        if LLMClient is not None:
            try:
                _LLM = LLMClient()
            except Exception:  # noqa: BLE001 - العميل مش لازم يوقّع البرنامج
                _LLM = False
    return _LLM or None


def _llm_enabled():
    """True لو الموديل اللغوي الاختياري متفعل صراحة (أو محطوط يدويًا)."""
    return _LLM is not None or os.environ.get("JARVIS_LLM_ENABLED") == "1"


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
    "• خطط لـ <مهمة> — المخطط بيقسّم المهمة لخطوات وفريق وكلاء — نفّذ الخطة بتنفذها\n"
    "• قرر بنفسك لـ <مهمة> — جارفيس يقرر بنفسه: إجابة سريعة ولا وكيل واحد ولا فريق كامل، ويسألك عن الناقص\n"
    "• اعمل حملة لـ <منتج> / اكتب إعلان لـ <منتج> / بوست فيسبوك عن <موضوع> / كلمات SEO لـ <موضوع> / ايميل تسويقي لـ <منتج>\n"
    "• حلّل منافس: <نص> — تحليل منافس من نص عام لصقته أنت (من غير زحف) / من غير نص: بيحلّل المنافسين المعروفين في أبوظبي\n"
    "• منافسين أبوظبي — مين المنافسين الحقيقيين المعروفين (فرسان، النجم الأول، الهدى، ستارز)\n"
    "• خطط منافسة لـ <منتج/موقع> — منافسين -> كلمات -> ميزانية صغيرة -> إعادة استثمار الأرباح\n"
    "• أدوات MCP — يعرض سيرفرات MCP المتصلة وأدواتها (فعّل سيرفراتك في mcp/servers.json)\n"
    "• شغّل أداة MCP <اسم> {\"وسائط\"} — يشغّل أداة MCP — الخطيرة لازم (نعم)\n"
    "• حالة الموديل — يقولك الموديل اللغوي الاختياري (Ollama) شغال ولا مطفي افتراضيًا\n"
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
    "• plan for <task> — the planner splits the task into steps and a team — execute the plan runs it\n"
    "• decide yourself for <task> — Jarvis decides: quick answer, one agent, or full team, and asks what's missing\n"
    "• campaign for <product> / write an ad for <product> / facebook post about <topic> / seo keywords for <topic> / marketing email for <product>\n"
    "• analyze competitor: <text> — competitor analysis from public text you paste (no scraping)\n"
    "• competition plan for <product/site> — competitors -> keywords -> small budget -> reinvest profits\n"
    "• mcp tools — list connected MCP servers and their tools (enable your servers in mcp/servers.json)\n"
    "• run mcp tool <name> {\"args\"} — run an MCP tool — dangerous ones need (yes)\n"
    "• model status — is the optional local language model (Ollama) running or off by default?\n"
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
    pairs.extend(load_marketing_knowledge())
    pairs.extend(load_competitor_knowledge())
    return pairs


def load_competitor_knowledge():
    """أسئلة معرفة المنافسين الحقيقيين في أبوظبي من
    knowledge/competitors-abu-dhabi.md — حقائق بحث حقيقي، مش مخترعة."""
    pairs = []
    full = os.path.join(BASE_DIR, "knowledge", "competitors-abu-dhabi.md")
    if os.path.isfile(full):
        pairs.extend(_load_qa_file(full))
    return pairs


def load_marketing_knowledge():
    """أسئلة حزمة المعرفة التسويقية من knowledge/marketing/*.md —
    أساسيات + قنوات رقمية + كتابة إعلانات + دراسات حالة عملية."""
    pairs = []
    mkt_dir = os.path.join(BASE_DIR, "knowledge", "marketing")
    if not os.path.isdir(mkt_dir):
        return pairs
    for name in sorted(os.listdir(mkt_dir)):
        if name.endswith(".md"):
            pairs.extend(_load_qa_file(os.path.join(mkt_dir, name)))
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

# آخر خطة اتعرضت (من "خطط لـ ...") — "نفّذ الخطة" بتنفذها بالفريق.
_LAST_PLAN = None
# MCP: إعدادات السيرفرات + عملاء متصلين + سجل الأدوات (بيتعملوا بتأجيل).
MCP_CONFIG_PATH = os.path.join(BASE_DIR, "mcp", "servers.json")
_MCP_CLIENTS = {}
_MCP_REGISTRY = None
# قرار معلّق من "قرر بنفسك": {"task", "questions": [(key, q)], "answers": {}}
# إجابات أحمد اللي جاية بتتجمع فيه لحد ما الأسئلة تخلص.
_PENDING_DECISION = None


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


# ---------- مخ الوكلاء + التسويق (agent/ + marketing/) ----------
# مخ جارفيس المبني من الصفر: مخطط -> فريق وكلاء -> مراجع. التسويق
# قواعد وتماثيل + معرفة من knowledge/marketing/. مفيش أي LLM هنا —
# الموديل اللغوي إضافة اختيارية مطفية افتراضيًا (شوف AGENT-BRAIN.md).

_AGENT_AVAILABLE = agent_plan_task is not None
_MARKETING_AVAILABLE = marketing_plan_campaign is not None

_PLAN_TRIGGERS = ("خطط لـ", "خطط ل", "اعمل خطة لـ", "plan for", "plan ")
_EXECUTE_TRIGGERS = ("نفّذ الخطة", "نفذ الخطة", "نفذ", "execute the plan", "run the plan")
_DECIDE_TRIGGERS = ("قرر بنفسك", "قرر بنفسك لـ", "قرر بنفسك ل", "decide yourself", "decide for me")


def _subject_after(text, triggers):
    """يطلع الموضوع بعد عبارة الأمر (مثلًا: 'اعمل حملة لـ مطعم' -> 'مطعم')."""
    t = (text or "").strip()
    low = t.lower()
    for trigger in triggers:
        if low.startswith(trigger):
            rest = t[len(trigger):].strip().strip("؟?!.،")
            return rest or None
    return None


def handle_agent(text, lang, input_func, print_func):
    """أوامر مخ الوكلاء: 'خطط لـ ...' / 'نفّذ الخطة' / 'قرر بنفسك'.
    يرجّع True لو اتعامل مع الأمر."""
    global _LAST_PLAN, _PENDING_DECISION
    if not _AGENT_AVAILABLE:
        return False
    low = text.strip().lower()

    # --- قرر بنفسك: اطبع القرار + الأسئلة، واستنى إجابات أحمد ---
    if any(t in low for t in _DECIDE_TRIGGERS) or low in ("قرر بنفسك", "decide yourself"):
        task = _subject_after(text, ("قرر بنفسك لـ", "قرر بنفسك ل", "decide yourself for", "decide yourself"))
        if not task:
            if _LAST_PLAN:
                task = _LAST_PLAN["goal"]
            else:
                print_func("جارفيس:", "أقرر بنفسي في إيه؟ اكتب مثلًا: قرر بنفسك لـ حملة تسويقية لمطعم" if lang == "ar"
                           else "Decide about what? Example: decide yourself for a marketing campaign for a restaurant")
                return True
        decision = agent_decide(task, lang)
        lines = [f"قراري في: {task}",
                 f"الوضع: {decision['mode']} — {decision['reason']}"]
        if decision["agent"] != "unknown":
            lines.append(f"الوكيل: {decision['agent']}")
        # افتراضات مستنتجة من نص المهمة (مش أسئلة): بتتطبع عشان
        # أحمد يصححها لو غلط — والشغل مش بيقف عليها.
        if decision.get("inferred"):
            lines.append("افتراضات هستخدمها (قول لو غلط):")
            for _key, assumption in decision["inferred"]:
                lines.append(f"  • {assumption}")
        if decision["questions"]:
            lines.append("عشان أشتغل صح، محتاج إجابات — بدل ما أخمن:")
            for _key, q in decision["questions"]:
                lines.append(f"  • {q}")
            lines.append("جاوب على الأسئلة واحدة واحدة، وبعدين اكتب: نفّذ الخطة")
            _PENDING_DECISION = {"task": task, "questions": list(decision["questions"]), "answers": {}}
        else:
            lines.append("مفيش معلومات ناقصة — اكتب: نفّذ الخطة")
            _PENDING_DECISION = None
        _LAST_PLAN = agent_plan_task(task, lang)
        print_func("جارفيس:", "\n".join(lines))
        log_event(text, "agent_decide", True)
        return True

    # --- خطط لـ <مهمة>: اعرض الخطة واستنى موافقة ---
    if any(text.startswith(t) for t in _PLAN_TRIGGERS) or low.startswith("plan "):
        goal = _subject_after(text, _PLAN_TRIGGERS)
        if not goal:
            print_func("جارفيس:", "أخطط لإيه؟ اكتب مثلًا: خطط لـ حملة تسويقية لمطعم" if lang == "ar"
                       else "Plan what? Example: plan for a marketing campaign for a restaurant")
            return True
        _LAST_PLAN = agent_plan_task(goal, lang)
        print_func("جارفيس:", agent_plan_summary(_LAST_PLAN, lang))
        print_func(agent_format_plan(_LAST_PLAN, lang))
        log_event(text, "agent_plan", True)
        return True

    # --- نفّذ الخطة: الفريق كله بينفذ آخر خطة ---
    if low in _EXECUTE_TRIGGERS or any(t in low for t in _EXECUTE_TRIGGERS):
        if not _LAST_PLAN:
            print_func("جارفيس:", "مفيش خطة — اكتب الأول: خطط لـ ..." if lang == "ar"
                       else "No plan yet — first write: plan for ...")
            return True
        result = agent_run_team(_LAST_PLAN)
        lines = [f"الفريق نفّذ الخطة: {_LAST_PLAN.get('subject') or _LAST_PLAN['goal']}"]
        for entry in result["log"]:
            lines.append(f"  [{entry['agent']}] {entry['step']}: {'تمام' if entry['ok'] else 'فيه مشكلة'}")
        if result["warnings"]:
            lines.append("تحذيرات: " + " ".join(result["warnings"]))
        print_func("جارفيس:", "\n".join(lines))
        print_func(result["result"])
        log_event(text, "agent_execute", True)
        return True
    return False


def _marketing_reply(print_func, summary, details=None):
    """رد التسويق: الملخص بيتقال (صوت) وبيتطبع، والتفاصيل بتتطبع بس."""
    print_func("جارفيس:", summary)
    if details:
        print_func(details)


def handle_marketing(text, lang, input_func, print_func):
    """أوامر التسويق. يرجّع True لو اتعامل مع الأمر."""
    if not _MARKETING_AVAILABLE:
        return False
    low = text.strip().lower()

    # --- اعمل حملة لـ <منتج> ---
    if ("اعمل حملة" in text or "حملة تسويقية" in text or "حملة لـ" in text
            or "campaign for" in low or "make a campaign" in low):
        product = _subject_after(text, ("اعمل حملة تسويقية لـ", "اعمل حملة لـ", "اعمل حملة",
                                        "حملة تسويقية لـ", "حملة لـ", "campaign for", "make a campaign for"))
        if not product:
            _marketing_reply(print_func,
                             "أعمل حملة لإيه؟ اكتب مثلًا: اعمل حملة لـ مطعم" if lang == "ar"
                             else "Campaign for what? Example: campaign for a restaurant")
            return True
        plan = marketing_plan_campaign(product)
        _marketing_reply(print_func, marketing_campaign_summary(plan, lang),
                         marketing_format_campaign(plan, lang))
        log_event(text, "marketing_campaign", True)
        return True

    # --- اكتب إعلان لـ <منتج> ---
    if ("اكتب إعلان" in text or "اكتب اعلان" in text or "إعلان لـ" in text
            or "write an ad" in low or "write ad" in low):
        product = _subject_after(text, ("اكتب إعلان لـ", "اكتب اعلان لـ", "إعلان لـ", "اعلان لـ",
                                        "write an ad for", "write ad for"))
        if not product:
            _marketing_reply(print_func,
                             "أكتب إعلان لإيه؟ اكتب مثلًا: اكتب إعلان لـ مطعم" if lang == "ar"
                             else "Ad for what? Example: write an ad for a restaurant")
            return True
        style = marketing_resolve_style(text)
        ad = marketing_generate_ad(product, style)
        _marketing_reply(print_func, f"إعلان: {product} (أسلوب: {style})",
                         marketing_format_ad(ad, lang))
        log_event(text, "marketing_ad", True)
        return True

    # --- بوست <منصة> عن <موضوع> ---
    if ("بوست" in text or "social post" in low or "facebook post" in low
            or "instagram post" in low or "tiktok post" in low):
        topic = _subject_after(text, ("بوست فيسبوك عن", "بوست انستجرام عن", "بوست تيك توك عن",
                                      "بوست واتساب عن", "بوست عن",
                                      "facebook post about", "instagram post about",
                                      "tiktok post about", "social post about"))
        if not topic:
            _marketing_reply(print_func,
                             "أكتب بوست عن إيه؟ اكتب مثلًا: بوست فيسبوك عن مطعم" if lang == "ar"
                             else "Post about what? Example: facebook post about a restaurant")
            return True
        platform = marketing_resolve_platform(text)
        post = marketing_social_post(topic, platform)
        _marketing_reply(print_func, f"بوست {post['label']} عن {topic}",
                         marketing_format_post(post, lang))
        log_event(text, "marketing_social", True)
        return True

    # --- كلمات SEO لـ <موضوع> ---
    if ("seo" in low or "سيو" in text or "كلمات بحث" in text):
        topic = _subject_after(text, ("كلمات seo لـ", "كلمات سيو لـ", "كلمات بحث لـ",
                                      "seo لـ", "seo keywords for", "seo for"))
        if not topic:
            _marketing_reply(print_func,
                             "كلمات SEO لإيه؟ اكتب مثلًا: كلمات SEO لـ مطعم" if lang == "ar"
                             else "SEO keywords for what? Example: seo keywords for a restaurant")
            return True
        result = marketing_seo_keywords(topic)
        _marketing_reply(print_func, f"كلمات SEO لـ {topic}: {', '.join(result['keywords'][:5])}",
                         marketing_format_seo(result, lang))
        log_event(text, "marketing_seo", True)
        return True

    # --- ايميل تسويقي لـ <منتج> ---
    if ("ايميل تسويقي" in text or "إيميل تسويقي" in text or "marketing email" in low
            or "ايميل لـ" in text):
        product = _subject_after(text, ("ايميل تسويقي لـ", "إيميل تسويقي لـ", "ايميل لـ",
                                        "marketing email for", "email for"))
        if not product:
            _marketing_reply(print_func,
                             "إيميل تسويقي لإيه؟ اكتب مثلًا: ايميل تسويقي لـ مطعم" if lang == "ar"
                             else "Marketing email for what? Example: marketing email for a restaurant")
            return True
        email = marketing_marketing_email(product)
        _marketing_reply(print_func, f"إيميل تسويقي: {product}",
                         marketing_format_email(email, lang))
        log_event(text, "marketing_email", True)
        return True

    # --- مين المنافسين في أبوظبي؟ — من المعرفة الحقيقية، من غير لصق نص ---
    if ("منافسين أبوظبي" in text or "منافسين ابوظبي" in text
            or "مين المنافسين" in text or "competitors in abu dhabi" in low
            or "abu dhabi competitors" in low):
        try:
            from marketing.known_competitors import known_competitors_summary
            summary = known_competitors_summary()
        except Exception:  # noqa: BLE001
            summary = "معرفة المنافسين مش متاحة في النسخة دي."
        _marketing_reply(print_func, "المنافسون المعروفون في أبوظبي", summary)
        log_event(text, "marketing_competitors_known", True)
        return True

    # --- حلّل منافس: <نص> ---
    if ("حلّل منافس" in text or "حلل منافس" in text or "تحليل منافس" in text
            or "analyze competitor" in low):
        pasted = _subject_after(text, ("حلّل منافس:", "حلل منافس:", "تحليل منافس:",
                                       "حلّل منافس", "حلل منافس", "analyze competitor:"))
        if not pasted:
            # من غير نص ملصوق: حلّل كل المنافسين المعروفين في أبوظبي.
            try:
                from marketing.known_competitors import (
                    known_analysis, known_competitors)
                analyses = [known_analysis(c["name"])
                            for c in known_competitors()]
                analyses = [a for a in analyses if a]
                if analyses:
                    from marketing.competitors import format_analysis as _fmt
                    _marketing_reply(
                        print_func, "تحليل المنافسين المعروفين في أبوظبي",
                        _fmt({"competitors": analyses,
                              "shared_keywords": [], "shared_gaps": []}))
                    log_event(text, "marketing_competitor", True)
                    return True
            except Exception:  # noqa: BLE001 - كمّل للرسالة العادية
                pass
            _marketing_reply(print_func,
                             "حلّل منافس إيه؟ الصق نص صفحة المنافس العامة بعد الأمر، مثلًا: حلّل منافس: خصم 30% وتوصيل مجاني..." if lang == "ar"
                             else "Analyze which competitor? Paste their public page text after the command.")
            return True
        # لو النص الملصوق عن منافس معروف بالاسم — استخدم بياناته الحقيقية
        # مع النص الملصوق (البيانات الحقيقية أدق من تحليل نص قصير).
        try:
            from marketing.known_competitors import find_known_competitor, known_analysis
            known = find_known_competitor(pasted)
            if known is not None:
                analysis = known_analysis(known["name"])
                _marketing_reply(print_func, f"تحليل المنافس: {analysis['positioning']}",
                                 marketing_format_analysis({"competitors": [analysis],
                                                            "shared_keywords": [], "shared_gaps": []}))
                log_event(text, "marketing_competitor", True)
                return True
        except Exception:  # noqa: BLE001 - كمّل للتحليل العادي من النص
            pass
        analysis = marketing_analyze_competitor(pasted)
        _marketing_reply(print_func, f"تحليل المنافس: {analysis['positioning']}",
                         marketing_format_analysis({"competitors": [analysis],
                                                    "shared_keywords": [], "shared_gaps": []}))
        log_event(text, "marketing_competitor", True)
        return True

    # --- خطط منافسة لـ <منتج/موقع>: منافسين -> كلمات -> ميزانية صغيرة -> إعادة استثمار ---
    if ("خطط منافسة" in text or "خطة منافسة" in text or "competition plan" in low):
        product = _subject_after(text, ("خطط منافسة لـ", "خطط منافسة ل", "خطة منافسة لـ",
                                        "competition plan for"))
        if not product:
            _marketing_reply(print_func,
                             "أخطط منافسة لإيه؟ اكتب مثلًا: خطط منافسة لـ موقع مول في أبوظبي" if lang == "ar"
                             else "Competition plan for what? Example: competition plan for a mall website in Abu Dhabi")
            return True
        seo = marketing_seo_keywords(product)
        keywords = seo["keywords"][:6]
        budget = marketing_plan_budget(product, keywords=keywords,
                                       monthly_profit=0, reinvest_pct=100)
        # سوق أبوظبي: المنافسون الحقيقيون المعروفون بيتضافوا للخطة —
        # مش "الصق نص منافس" بس.
        known_line = ""
        try:
            from marketing.known_competitors import (
                is_abu_dhabi_contracting, known_competitors_summary)
            if is_abu_dhabi_contracting(product):
                known_line = known_competitors_summary() + "\n"
        except Exception:  # noqa: BLE001 - الخطة بتكمل من غير المنافسين
            pass
        services = seo.get("services") or []
        kw_line = ("الكلمات اللي هتنافس عليها (لكل خدمة على حدة): "
                   + ", ".join(keywords) if services else
                   f"الكلمات اللي هتنافس عليها: {', '.join(keywords)}")
        details = (known_line
                   + f"1) {kw_line}\n"
                   f"2) ابدأ بميزانية صغيرة وقيس — والصق نص صفحة منافس بأمر 'حلّل منافس:' عشان تحليل أدق.\n"
                   + marketing_format_budget(budget, lang))
        _marketing_reply(print_func,
                         f"خطة منافسة لـ {product}: ابدأ بـ {budget['starting_budget']} {budget.get('currency_label', 'جنيه')}، وأعد استثمار {budget['reinvest_pct']}% من الأرباح.",
                         details)
        log_event(text, "marketing_competition", True)
        return True
    return False


# ---------- MCP — أي أداة خارجية (mcp/) ----------
# عميل JSON-RPC بمكتبة قياسية بس. السيرفرات من mcp/servers.json —
# فعّل اللي تثق فيه بس (السيرفرات بتشتغل بصلاحياتك). الأدوات الخطيرة
# (مسح/كتابة/تنفيذ) لازم "نعم" صريحة زي كل حاجة في جارفيس.

_MCP_AVAILABLE = MCPClient is not None


def _mcp_connect_all():
    """يتصل بكل سيرفرات MCP المفعّلة في servers.json ويسجّل أدواتها.
    بيرجّع (registry, failures) — السيرفر الميت بيتخطى بهدوء وبيتقال."""
    global _MCP_REGISTRY
    if _MCP_REGISTRY is None and ToolRegistry is not None:
        _MCP_REGISTRY = ToolRegistry()
    failures = []
    if not _MCP_AVAILABLE:
        return _MCP_REGISTRY, ["MCP مش متاح في النسخة دي."]
    for entry in load_servers_config(MCP_CONFIG_PATH):
        name = entry.get("name", "mcp-server")
        if name in _MCP_CLIENTS and _MCP_CLIENTS[name].running:
            continue
        try:
            client = MCPClient(command=entry["command"], args=entry.get("args") or [],
                               name=name)
            client.start()
            _MCP_CLIENTS[name] = client
            _MCP_REGISTRY.discover(client, name)
        except MCPError as e:
            failures.append(f"سيرفر '{name}' فشل: {e}")
        except Exception as e:  # noqa: BLE001 - سيرفر ميت مش لازم يوقّع جارفيس
            failures.append(f"سيرفر '{name}' فشل: {e}")
    return _MCP_REGISTRY, failures


def handle_mcp(text, lang, input_func, print_func):
    """أوامر MCP: 'أدوات MCP' (عرض السيرفرات والأدوات) و
    'شغّل أداة MCP <اسم> {وسائط JSON}'. يرجّع True لو اتعامل مع الأمر."""
    if not _MCP_AVAILABLE:
        return False
    low = text.strip().lower()

    if low in ("أدوات mcp", "ادوات mcp", "mcp tools", "أدوات الـ mcp",
               "mcp servers", "سيرفرات mcp"):
        registry, failures = _mcp_connect_all()
        lines = []
        if _MCP_CLIENTS:
            lines.append("سيرفرات MCP المتصلة: " + ", ".join(sorted(_MCP_CLIENTS)))
        else:
            lines.append("مفيش سيرفرات MCP متصلة.")
        tools = registry.list_tools() if registry else []
        if tools:
            lines.append("الأدوات:")
            for t in tools:
                mark = " ⚠️ خطيرة — لازم (نعم)" if t["dangerous"] else ""
                lines.append(f"  • {t['name']} ({t['server']}) — {t['description']}{mark}")
        else:
            lines.append("مفيش أدوات — فعّل سيرفر في mcp/servers.json (enabled: true).")
        for f in failures:
            lines.append(f"ملحوظة: {f}")
        print_func("جارفيس:", "\n".join(lines))
        log_event(text, "mcp_tools", True)
        return True

    if ("شغّل أداة mcp" in low or "شغل أداة mcp" in low
            or "run mcp tool" in low):
        rest = _subject_after(text, ("شغّل أداة mcp", "شغل أداة mcp", "run mcp tool"))
        if not rest:
            print_func("جارفيس:", "شغّل أداة إيه؟ اكتب مثلًا: شغّل أداة MCP read_file {\"path\": \"README.md\"}" if lang == "ar"
                       else "Run which MCP tool? Example: run mcp tool read_file {\"path\": \"README.md\"}")
            return True
        parts = rest.split(None, 1)
        tool_name = parts[0].strip()
        arguments = {}
        if len(parts) > 1:
            try:
                arguments = json.loads(parts[1])
                if not isinstance(arguments, dict):
                    arguments = {}
            except Exception:  # noqa: BLE001 - وسائط مش JSON = مفيش وسائط
                arguments = {}
        registry, failures = _mcp_connect_all()
        if tool_name not in (registry.tools if registry else {}):
            print_func("جارفيس:", f"الأداة '{tool_name}' مش معروفة — اكتب: أدوات MCP عشان تشوف الأدوات المتاحة." if lang == "ar"
                       else f"Tool '{tool_name}' is unknown — type: mcp tools to see available tools.")
            log_event(text, "mcp_call", False)
            return True
        if registry.is_dangerous(tool_name):
            try:
                answer = input_func(f"جارفيس: الأداة '{tool_name}' خطيرة (بتغيّر حاجة أو بتنفذ كود) — متأكد؟ اكتب (نعم) عشان تنفذها، أو أي حاجة تانية للإلغاء: ").strip().lower()
            except (EOFError, StopIteration):
                answer = ""
            if answer not in ("نعم", "yes", "y"):
                print_func("جارفيس:", "ألغيت — الأداة متنفذتش." if lang == "ar"
                           else "Cancelled — the tool was not executed.")
                log_event(text, "mcp_call", False)
                return True
        server = registry.server_for(tool_name)
        client = _MCP_CLIENTS.get(server)
        if client is None or not client.running:
            print_func("جارفيس:", f"سيرفر '{server}' مش شغال دلوقتي." if lang == "ar"
                       else f"Server '{server}' is not running right now.")
            log_event(text, "mcp_call", False)
            return True
        result = client.call_tool(tool_name, arguments)
        if result is None:
            print_func("جارفيس:", f"الأداة '{tool_name}' مردّتش — السيرفر ممكن يكون مات." if lang == "ar"
                       else f"Tool '{tool_name}' did not respond — the server may have died.")
            log_event(text, "mcp_call", False)
            return True
        print_func("جارفيس:", result[:2000])
        log_event(text, "mcp_call", True)
        return True
    return False


def main(input_func=input, print_func=print, show_hud=False, voice_greeting_done=False):
    """voice_greeting_done: في وضع الصوت، VoiceSession.run() قالت تحية
    الصحيان خلاص — فأول صحيان جوّه main مبيقولهاش تاني (منع التكرار).
    جلسة جديدة = قرار معلّق فاضي: سؤال معلّق من جلسة قديمة مينفعش
    يبلع أول إدخال في الجلسة الجديدة (كان بيحصل في الاختبارات)."""
    global _PENDING_DECISION
    _PENDING_DECISION = None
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
        # إجابات على أسئلة "قرر بنفسك" المعلقة — بتتجمع لحد ما تخلص.
        # (الـ global فوق في أول main() — مينفعش يتكرر هنا بعد التعيين.)
        if _PENDING_DECISION:
            remaining = [q for q in _PENDING_DECISION["questions"]
                         if q[0] not in _PENDING_DECISION["answers"]]
            if remaining and not any(t in low for t in ("خطط", "نفذ", "نفّذ", "قرر",
                                                        "مساعدة", "help", "اخرج", "exit",
                                                        "قف", "stop")):
                key, _q = remaining[0]
                _PENDING_DECISION["answers"][key] = user_text
                log_event(user_text, "agent_decide_answer", True)
                rest = [q for q in _PENDING_DECISION["questions"]
                        if q[0] not in _PENDING_DECISION["answers"]]
                if rest:
                    print_func("جارفيس:", f"تمام، سجّلت: {user_text}\nالسؤال اللي بعده: {rest[0][1]}")
                else:
                    print_func("جارفيس:", "تمام، كملت كل المعلومات — اكتب: نفّذ الخطة")
                    _PENDING_DECISION = None
                continue
        # مخ الوكلاء — "خطط لـ ..." / "نفّذ الخطة" / "قرر بنفسك" (قبل الكود).
        if handle_agent(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # التسويق — قبل الكود عشان "اكتب إعلان" مش "اكتب دالة".
        if handle_marketing(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
            continue
        # MCP — أدوات خارجية (قبل الكود؛ الأدوات الخطيرة لازم "نعم").
        if handle_mcp(user_text, lang, input_func, print_func):
            if _sleep_if_stop_requested():
                awake = False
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
        # الموديل إضافة اختيارية مطفية افتراضيًا: مخ جارفيس هو نظام
        # الوكلاء المبني من الصفر (شوف AGENT-BRAIN.md) — مش الـ LLM.
        if low in ("حالة الموديل", "حالة النموذج", "model status", "llm status",
                   "الموديل شغال؟", "النموذج شغال؟", "حالة الـ llm"):
            llm = _get_llm()
            if llm is not None:
                print_func("جارفيس:", llm.status_text(lang))
            elif LLMClient is None:
                print_func("جارفيس:", "الموديل اللغوي مش مثبّت في النسخة دي — شوف LLM-SETUP.md." if lang == "ar"
                           else "The language model is not installed in this build — see LLM-SETUP.md.")
            else:
                print_func("جارفيس:", "الموديل اللغوي مطفي افتراضيًا — مخ جارفيس هو نظام الوكلاء المبني من الصفر (شوف AGENT-BRAIN.md). لتفعيل الموديل الاختياري: JARVIS_LLM_ENABLED=1 — شوف LLM-SETUP.md." if lang == "ar"
                           else "The language model is off by default — Jarvis's brain is its own from-scratch agent system (see AGENT-BRAIN.md). To enable the optional model: JARVIS_LLM_ENABLED=1 — see LLM-SETUP.md.")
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
            # سؤال مفتوح مش في المعرفة — جرّب الموديل اللغوي الاختياري
            # (لو متفعل وشغال). لو مطفي افتراضيًا، بنقول كده صراحة —
            # مخ جارفيس هو نظام الوكلاء، مش الـ LLM.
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
                if _LLM is not None:
                    # الـ LLM كان متفعل (أو محطوط يدويًا) بس مش شغال.
                    print_func("جارفيس:", "مش عارف الإجابة دي لسه — ضيفها في ملف knowledge.txt. (الموديل اللغوي مش شغال دلوقتي، بجاوب من المعرفة المحفوظة — شوف LLM-SETUP.md.)" if lang == "ar"
                               else "I do not know that yet — add it to knowledge.txt. (The language model is not running right now, so I am answering from saved knowledge — see LLM-SETUP.md.)")
                else:
                    print_func("جارفيس:", "مش عارف الإجابة دي لسه — ضيفها في ملف knowledge.txt. (الموديل اللغوي الاختياري مطفي افتراضيًا — مخ جارفيس هو نظام الوكلاء المبني من الصفر، شوف AGENT-BRAIN.md.)" if lang == "ar"
                               else "I do not know that yet — add it to knowledge.txt. (The optional language model is off by default — Jarvis's brain is its own from-scratch agent system, see AGENT-BRAIN.md.)")


if __name__ == "__main__":
    if "--voice" in sys.argv:
        # وضع الصوت (v2): صحيان بالتسقيف/كلمة + استماع + رد صوتي.
        # من غير --voice بيشتغل بالكتابة زي قبل كده بالظبط.
        from voice.jarvis_voice import run_voice
        run_voice(show_hud="--hud" in sys.argv)
    else:
        main(show_hud="--hud" in sys.argv)
