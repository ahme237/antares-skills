# learn_skill.py — مساعد "تعلّم مهارة" بتاع جارفيس
# بصراحة: ده مش "تطوير ذاتي" حقيقي ولا ذكاء بيتعلم لوحده.
# اللي بيعمله: (1) يدوّر في سجل المهارات tools.json الأول،
# (2) لو المهارة مش موجودة يقترح مكتبة بايثون معروفة ليها، ويطبع أمر pip بالظبط،
# (3) يستنى موافقة أحمد (نعم / yes) — من غير موافقة مفيش أي تثبيت،
# (4) بعد التثبيت يجرّب الاستيراد، ولو نجح يسجّل المهارة في skills/ كملف JSON.
# قواعد ثابتة: مش بيثبّت لوحده أبدًا، مش بينزّل كود من روابط عشوائية،
# ومش بيعدّل jarvis.py ولا أي ملف كود تاني — بيسجّل مهارة بس.

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "tools.json")

# مكتبات معروفة لمهام شائعة — من PyPI بس، مش روابط عشوائية.
# (V2-L3) كل حزمة مثبّتة بإصدار معروف: pyautogui/pyttsx3/Pillow من
# requirements.txt، وPyPDF2==3.0.1 وopenpyxl==3.1.5 أحدث إصدار منشور
# على PyPI وقت الكتابة (28 نوفمبر 2026 — اتأكد بـ pip index versions).
# الصيغة: (اسم الحزمة، أمر التثبيت المثبّت، اسم الاستيراد، الوصف).
KNOWN = {
    "screenshot": ("pyautogui", "pyautogui==0.9.54", "pyautogui", "لقطة شاشة وتحريك الماوس"),
    "سكرين شوت": ("pyautogui", "pyautogui==0.9.54", "pyautogui", "لقطة شاشة وتحريك الماوس"),
    "صوت": ("pyttsx3", "pyttsx3==2.90", "pyttsx3", "تحويل النص لصوت على الجهاز"),
    "voice": ("pyttsx3", "pyttsx3==2.90", "pyttsx3", "تحويل النص لصوت على الجهاز"),
    "pdf": ("PyPDF2", "PyPDF2==3.0.1", "PyPDF2", "قراءة ملفات PDF"),
    "excel": ("openpyxl", "openpyxl==3.1.5", "openpyxl", "قراءة وكتابة ملفات Excel"),
    "إكسل": ("openpyxl", "openpyxl==3.1.5", "openpyxl", "قراءة وكتابة ملفات Excel"),
    "صور": ("Pillow", "Pillow==10.2.0", "PIL", "التعامل مع الصور"),
    "image": ("Pillow", "Pillow==10.2.0", "PIL", "التعامل مع الصور"),
}


def load_registry():
    try:
        with open(REGISTRY, encoding="utf-8") as f:
            return json.load(f).get("tools", [])
    except Exception:  # noqa: BLE001
        return []


def _load_learned_skill_files():
    """المهارات المتعلمة المحفوظة كملفات skills/<package>.json،
    وحزمة المعرفة السيبرانية skills/cyber.json (قايمة مهارات دفاعية).
    ملف بايظ مش لازم يوقّع البحث."""
    found = []
    try:
        names = os.listdir(HERE)
    except OSError:
        return found
    for name in sorted(names):
        if name.endswith(".json") and name != "tools.json":
            try:
                with open(os.path.join(HERE, name), encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:  # noqa: BLE001
                continue
            # cyber.json بصيغة {"skills": [...]} — كل مهارة فيها مدخل مستقل.
            items = data.get("skills") if isinstance(data, dict) else data
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and item.get("name"):
                        found.append(_skill_entry(item, f"skills/{name}"))
                continue
            if isinstance(data, dict):
                found.append(_skill_entry(data, f"skills/{name}"))
    return found


def _skill_entry(data, module):
    """مدخل مهارة موحّد من أي صيغة ملف (متعلمة أو سيبرانية)."""
    return {"name": data.get("name", ""),
            "ar": data.get("ar", data.get("name", "")),
            "en": data.get("en", data.get("library", "")),
            "kind": data.get("kind", "safe"),
            "module": module,
            "library": data.get("library", ""),
            "keywords": data.get("keywords", [])}


def find_in_registry(text):
    low = text.lower()
    for tool in load_registry() + _load_learned_skill_files():
        if tool["name"] in low or tool.get("ar", "") in text:
            return tool
        if any(kw and kw.lower() in low for kw in tool.get("keywords", [])):
            return tool
    return None


def register_skill(wanted, package, what, skill_file):
    """يسجّل المهارة المتعلمة في tools.json نفسه (مش في ملف منفصل بس)،
    عشان جارفيس يلاقيها تاني يوم ومايقترحش تثبيتها من جديد.
    يرجّع True لو اتسجلت أو كانت موجودة أصلًا."""
    try:
        try:
            with open(REGISTRY, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:  # noqa: BLE001
            data = {"tools": []}
        tools = data.setdefault("tools", [])
        if any(t.get("name") == wanted or t.get("library") == package for t in tools):
            return True
        tools.append({"name": wanted, "ar": f"{what} (مهارة متعلمة)",
                      "en": f"{what} (learned skill)", "kind": "safe",
                      "module": f"skills/{os.path.basename(skill_file)}",
                      "library": package})
        with open(REGISTRY, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:  # noqa: BLE001 - فشل التسجيل مش لازم يوقّع التعلّم
        return False


def handle_learn_request(text, lang, input_func):
    """يرجّع True لو النص كان طلب تعلّم مهارة واتعاملنا معاه."""
    low = text.lower()
    if "اتعلم مهارة" not in text and "learn skill" not in low and "learn a skill" not in low:
        return False
    # المهارة المطلوبة هي الكلام بعد "اتعلم مهارة" / "learn skill"
    wanted = text.replace("اتعلم مهارة", "").replace("learn skill", "").replace("learn a skill", "").strip()
    if not wanted:
        print("جارفيس:", "اتعلم مهارة إيه؟ اكتب مثلًا: اتعلم مهارة pdf" if lang == "ar"
              else "Learn which skill? Example: learn skill pdf")
        return True
    existing = find_in_registry(wanted)
    if existing:
        print("جارفيس:", f"المهارة دي موجودة أصلًا: {existing['name']} — {existing['ar']}" if lang == "ar"
              else f"That skill already exists: {existing['name']} — {existing['en']}")
        return True
    key = next((k for k in KNOWN if k in wanted.lower() or k in wanted), None)
    if not key:
        print("جارفيس:", f"مش عارف مكتبة جاهزة لـ '{wanted}' لسه. قولي المهمة بالظبط وأنا أدور معاك، ومش هثبّت أي حاجة من غير موافقتك." if lang == "ar"
              else f"I do not know a ready library for '{wanted}' yet. Tell me the exact task and we will look together; I will not install anything without your approval.")
        return True
    package, pip_spec, import_name, what = KNOWN[key]
    cmd = f"pip install {pip_spec}"
    print("جارفيس:", f"المهارة '{wanted}' مش موجودة. أقترح مكتبة {package} ({what})." if lang == "ar"
          else f"Skill '{wanted}' is missing. I suggest library {package} ({what}).")
    print("جارفيس:", f"أمر التثبيت هو: {cmd}" if lang == "ar" else f"The install command is: {cmd}")
    try:
        answer = input_func("أنت (نعم/لا): " if lang == "ar" else "You (yes/no): ").strip().lower()
    except (EOFError, StopIteration):
        # مفيش إجابة (جلسة مكتوبة خلصت) — يتلغي من غير ما يوقّع البرنامج.
        print("جارفيس:", "تمام، ملغية. مفيش أي حاجة اتثبّتت." if lang == "ar" else "OK, cancelled. Nothing was installed.")
        return True
    if answer not in ("نعم", "yes", "y"):
        print("جارفيس:", "تمام، ملغية. مفيش أي حاجة اتثبّتت." if lang == "ar" else "OK, cancelled. Nothing was installed.")
        return True
    print("جارفيس:", f"بنثبّت {pip_spec}..." if lang == "ar" else f"Installing {pip_spec}...")
    result = subprocess.run([sys.executable, "-m", "pip", "install", pip_spec],
                            capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        print("جارفيس:", "التثبيت فشل. جرّب الأمر بنفسك في التيرمينال:" if lang == "ar"
              else "Install failed. Try the command yourself in the terminal:", cmd)
        return True
    try:
        __import__(import_name)
    except ImportError:
        print("جارفيس:", f"اتثبّتت بس الاستيراد فشل — جرب {cmd} تاني." if lang == "ar"
              else f"Installed but import failed — try {cmd} again.")
        return True
    skill_file = os.path.join(HERE, f"{package.lower()}.json")
    with open(skill_file, "w", encoding="utf-8") as f:
        json.dump({"name": wanted, "library": package, "pip": cmd, "status": "installed-and-tested",
                   "note": "Saved only after approval + successful import test. Never auto-installed."},
                  f, ensure_ascii=False, indent=2)
    registered = register_skill(wanted, package, what, skill_file)
    print("جارفيس:", f"تمام! اتعلمت مهارة {wanted} بمكتبة {package}، وسجلتها في {skill_file}." if lang == "ar"
          else f"Done! Learned skill {wanted} with library {package}, saved in {skill_file}.")
    if registered:
        print("جارفيس:", "وسجلتها في tools.json — هلاقيها تاني يوم من غير ما أقترح تثبيتها تاني." if lang == "ar"
              else "And registered it in tools.json — I will find it again tomorrow.")
    return True


if __name__ == "__main__":
    print("اكتب مهارة عايز جارفيس يتعلمها، مثلًا: اتعلم مهارة pdf")
    try:
        handle_learn_request(input("أنت: "), "ar", input)
    except EOFError:
        pass
