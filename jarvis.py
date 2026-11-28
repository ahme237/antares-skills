# jarvis.py — جارفيس v1 (نسخة أولى للمبتدئين)
# بصراحة قبل أي حاجة:
# - ده مش نموذج ذكاء اصطناعي زي Muse، ومش شبكة عصبية، ومش بيتطوّر لوحده.
# - ده برنامج بايثون بسيط: بيسمع كلمة "جارفيس" (كتابةً في النسخة دي)،
#   بيرد من ملف knowledge.txt، وبينفذ أوامر جهاز بسيطة من commands.py،
#   وبيعمل هيكل موقع من webdev.py، وبيتعلّم مهارات جديدة بس بموافقتك من skills/learn_skill.py.
# - فيه شبكة عصبية صغيرة (neural_net/) بتصنّف نية الأمر لما يتقال بصياغة مختلفة،
#   وبيسجّل كل أمر في logs/learning_log.csv عشان إعادة التدريب (neural_net/retrain.py).
#   الشبكة دي مصنّف نوايا بس — مش LLM ومش بتعدّل نفسها.
# - الصوت الحقيقي والتسقيف (clap) محتاجين مايك على جهاز أحمد نفسه.
#   النسخة دي بتشتغل بالكتابة، والصوت موثّق كخطوة تانية في README.md — مش مدّعي إنه شغال.
# - التحكم الكامل (admin) مش مفتوح لوحده: الأوامر الخطيرة لازم "نعم" صريحة كل مرة.

import csv
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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


def log_event(text, intent, success):
    """يسجّل كل أمر في logs/learning_log.csv — ده وقود إعادة التدريب.
    success: True/False. التصحيح بيتضاف يدويًا في خانة corrected_intent."""
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        exists = os.path.exists(LOG_PATH)
        with open(LOG_PATH, "a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if not exists:
                writer.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
            writer.writerow([datetime.datetime.now().isoformat(timespec="seconds"),
                             text, intent, "yes" if success else "no", ""])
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
    if intent is None or conf < 0.5:
        return False
    if intent in DANGEROUS_INTENTS:
        # الشبكة فهمت إنها نية خطيرة — بس مش هننفذها من تخمين. لازم الأمر الكامل + موافقة.
        print_func("جارفيس:", "الشبكة فهمت إن ده أمر خطير — اكتب الأمر كامل بالظبط (مثلًا: امسح ملف test.txt) وهسألك عن الموافقة." if lang == "ar"
                   else "The network thinks this is a dangerous command — type the full command and I will ask for approval.")
        log_event(text, intent, False)
        return True
    if intent == "new_site":
        parts = text.replace("اعمل موقع", "").replace("new_site", "").replace("new site", "").strip().split()
        if not parts:
            return False
        create_site(parts[0])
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
    لو الملف مش موجود، بيرجّع قايمة فاضية برسالة ودية — مش بيوقّع البرنامج."""
    pairs = []
    question = None
    full = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    try:
        f = open(full, encoding="utf-8")
    except FileNotFoundError:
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
        "[..] Voice & clap — الصوت والتسقيف: خطوة تانية (محتاجين المايك)",
        "Good morning Ahmed — صباح الخير يا أحمد",
        "==============================================",
    ]


def print_boot_sequence(print_func=print):
    """يطبع سطور التشغيل في التيرمينال."""
    for line in boot_lines():
        print_func(line)


def find_answer(pairs, user_text):
    """يدوّر على سؤال فيه نفس كلام المستخدم (عربي أو إنجليزي)."""
    user_text = user_text.strip().lower()
    for question, answer in pairs:
        if user_text in question.lower() or question.lower() in user_text:
            return answer
    for question, answer in pairs:
        for word in question.lower().split():
            if len(word) > 3 and word in user_text:
                return answer
    return None


def handle_webdev(text, lang):
    """أوامر بناء المواقع: 'اعمل موقع mysite' أو 'new_site mysite'."""
    low = text.strip().lower()
    name = None
    if text.startswith("اعمل موقع"):
        name = text.replace("اعمل موقع", "").strip().split()[0] if text.replace("اعمل موقع", "").strip() else None
    elif low.startswith("new_site"):
        parts = low.split()
        name = parts[1] if len(parts) > 1 else None
    elif low.startswith("new site"):
        parts = low.split()
        name = parts[2] if len(parts) > 2 else None
    if name is None and ("اعمل موقع" in text or low.startswith(("new_site", "new site"))):
        print("جارفيس:", "اعمل موقع إيه؟ اكتب مثلًا: اعمل موقع mysite" if lang == "ar"
              else "What site name? Example: new_site mysite")
        return True
    if name:
        create_site(name)
        return True
    return False


def main(input_func=input, print_func=print, show_hud=False):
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
    awake = False
    print_func("جارفيس نايم... اكتب (جارفيس) أو (jarvis) عشان تصحّيه.")
    print_func(f"Jarvis is sleeping... type (jarvis) to wake him. | أنا عارف {len(pairs)} سؤال وجواب من knowledge.txt.")
    print_func("ملحوظة: النسخة دي بالكتابة. الصوت والتسقيف محتاجين المايك على جهازك — شوف README.md.")
    while True:
        try:
            user_text = input_func("أنت: ").strip()
        except EOFError:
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
                print_func("جارفيس:", "نعم يا أحمد؟ أنا صاحي. اديني مهمة." if lang == "ar"
                           else "Yes Ahmed? I am awake. Give me a task.")
            else:
                print_func("جارفيس: ... (نايم — اكتب جارفيس عشان تصحيني)" if lang == "ar"
                           else "Jarvis: ... (sleeping — type jarvis to wake me)")
            continue

        # وهو صاحي: لو قال جارفيس تاني، دي تحية مش أمر
        if is_wake(user_text) and len(user_text.strip()) <= 10:
            print_func("جارفيس:", "أنا صاحي يا أحمد، اديني مهمة." if lang == "ar" else "I am awake Ahmed, give me a task.")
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
        if handle_webdev(user_text, lang):
            continue
        # أوامر الجهاز (آمنة على طول / خطيرة بموافقة)
        if handle_command(user_text, lang, input_func):
            log_event(user_text, "command", True)
            continue
        # الأمر مش مكتوب حرفيًا؟ اسأل الشبكة العصبية عن نيته أولًا.
        if try_neural_intent(user_text, lang, input_func, print_func):
            continue
        # سؤال وجواب من ملف المعرفة
        answer = find_answer(pairs, user_text)
        if answer:
            log_event(user_text, "answer_question", True)
            print_func("جارفيس:", answer)
        else:
            log_event(user_text, "unknown", False)
            print_func("جارفيس:", "مش عارف الإجابة دي لسه — ضيفها في ملف knowledge.txt" if lang == "ar"
                       else "I do not know that yet — add it to knowledge.txt")


if __name__ == "__main__":
    main(show_hud="--hud" in sys.argv)
