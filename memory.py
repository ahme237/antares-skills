# memory.py — ذاكرة جارفيس الدائمة (ملف JSON محلي).
# بيفتكر مشاريع أحمد وتفضيلاته وقراراته بين الجلسات — من غير ما
# يبعت أي حاجة لبرّه الجهاز.
#
# ⚠️ تحذير صادق: memory.json نص صريح (PLAINTEXT) على القرص — بلا أي تشفير.
# أي برنامج على الجهاز (أو أي حد يوصل للملف) يقدر يقرأ كل اللي فاكره جارفيس.
# الفلتر اللي تحت بيمنع تخزين كلمات السر والتوكنات المعروفة، لكنه مش بديل
# عن التشفير: متخزّنش في الذاكرة أي بيانات حساسة أصلًا، ولو لازم تشفير
# حقيقي فده شغل مستقبلي (V2-L10) مش متنفذ هنا.
#
# قواعد أمان صارمة:
# - ملف memory.json محلي بس، ومحطوط في .gitignore — عمره ما بيترفع GitHub.
# - ممنوع تمامًا تخزين كلمات سر أو توكنات أو مفاتيح API أو أي بيانات
#   سرية: أي نص فيه كلمة سر/توكن/مفتاح بيترفض وبيتقال كده صراحة.
# - لو الملف باظ (JSON مكسور)، جارفيس بيبدأ ذاكرة فاضية — مش بيوقّع.

import datetime
import json
import os
import re

# أي نص فيه واحدة من دول بيترفض — من غير ما يتخزن ولا يتسجّل.
# (V2-H2: القايمة اتوسعت بكل تجاوزات المراجعة المؤكدة — الكلمة العربية
# "السر" و"سري" ككلمة مستقلة، و"باس"/"pass" العارية، و"كلمه السر" بالهاء،
# و"credentials"، وبادئات التوكنات، والقيم عالية الإنتروبيا.)
# ملحوظة عن حدود الكلمات العربية: \b في بايثون بيفهم الحروف العربية كحروف
# كلمة، فـ \bسري\b مش بيطابق "سريع" و\bالسر\b مش بيطابق "السرية" — وده
# مقصود عشان الإيجابيات الكاذبة تفضل قليلة.
SECRET_PATTERNS = [
    r"password", r"passwd", r"\bpwd\b", r"كلمة\s*السر", r"كلمة\s*المرور",
    r"كلمه\s*السر", r"كلمه\s*المرور",
    r"باسورد", r"باسوورد", r"\bباس\b", r"\bالباس\b", r"\bpass\b",
    r"token", r"توكن", r"توكين", r"api[\s_-]?key", r"secret",
    r"credentials?",
    r"\bالسر\b", r"\bسري\b", r"\bالسري\b",
    r"bearer", r"private\s*key", r"مفتاح\s*خاص", r"رقم\s*سري",
    r"sk-[A-Za-z0-9]{8,}", r"gh[pousr]_[A-Za-z0-9]{10,}",
    r"xox[baprs]?-[A-Za-z0-9\-]{8,}", r"AKIA[0-9A-Z]{12,}",
    # قيمة عالية الإنتروبيا: توكن لاتيني/رقمي بلا مسافات، 12 حرفًا أو أكتر،
    # فيه حرفان لاتينيان على الأقل ورقم واحد على الأقل — زي 9f86d081884c7d65.
    # الشرطين دول مقصودين: كلمة إنجليزية طويلة بلا أرقام (زي
    # internationalization) مش بتترفض، وكسر زمني زي 2026-11-28T05 (حرف
    # واحد بس) مش بيترفض. توكن بحروف بس بلا أرقام مبيتمسكش — قيد معروف.
    r"\b(?=(?:[A-Za-z0-9_\-]*[A-Za-z]){2,})(?=[A-Za-z0-9_\-]*[0-9])[A-Za-z0-9_\-]{12,}\b",
]
_SECRET_RE = re.compile("|".join(f"(?:{p})" for p in SECRET_PATTERNS),
                        re.IGNORECASE)

# قيمة بعد "هو / يساوي / =" (أو ":") شكلها توكن: 8 حروف لاتينية/أرقام أو
# أكتر، وفيها حرف ورقم معًا — زي "الكود بتاعي هو AB12CD34". الشرط المزدوج
# (حرف + رقم) مقصود عشان تاريخ زي "2026-11-28" بعد ":" ميترفضش.
_VALUE_AFTER_EQUALS_RE = re.compile(
    r"(?:\bهو\b|\bيساوي\b|=|:)\s*[\"']?([A-Za-z0-9_\-]{8,})")

MAX_ENTRIES = 200

KINDS = ("fact", "project", "preference", "decision")


class Memory:
    """ذاكرة بسيطة: قايمة إدخالات {kind, text, timestamp} في ملف JSON.
    تحذير: الملف نص صريح بلا تشفير على القرص — انظر رأس الملف (V2-L10)."""

    def __init__(self, path=None):
        base = os.path.dirname(os.path.abspath(__file__))
        self.path = path or os.path.join(base, "memory.json")
        self.entries = []
        self.load()

    # ---------- التخزين ----------

    def load(self):
        """يقرأ الملف. ملف مش موجود أو مكسور = ذاكرة فاضية، من غير استثناء."""
        self.entries = []
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            self.entries = [e for e in data["entries"]
                            if isinstance(e, dict) and isinstance(e.get("text"), str)]

    def save(self):
        """يكتب الملف. فشل الكتابة مش بيوقّع البرنامج — بيرجّع False."""
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"entries": self.entries}, f, ensure_ascii=False, indent=2)
            return True
        except OSError:
            return False

    # ---------- العمليات ----------

    @staticmethod
    def looks_secret(text):
        """True لو النص شكله سرّ (باسورد/توكن/مفتاح) — مينفعش يتخزن.
        تحذير صادق: memory.json نص صريح بلا تشفير على القرص (V2-L10) —
        الفلتر ده بيقلل الخطر بس، مش بيلغيه.
        قيد معروف (V2-H2): تقسيم السر على رسالتين ("أول جزء: AB12" ثم
        "تاني جزء: CD34") مش بيتكشف — الأجزاء القصيرة لوحدها شكلها نص
        عادي، ورفض أي سلسلة قصيرة كان هيمنع كلام عادي كتير. أي جزء
        لوحده شكله توكن (12+ حرفًا بحروف وأرقام، أو بادئة توكن) بيترفض."""
        text = text or ""
        if _SECRET_RE.search(text):
            return True
        for m in _VALUE_AFTER_EQUALS_RE.finditer(text):
            value = m.group(1)
            if (any(c.isalpha() for c in value)
                    and any(c.isdigit() for c in value)):
                return True
        return False

    def remember(self, text, kind="fact"):
        """يفتكر نص. يرجّع (نجح؟، رسالة).
        نص فاضي أو سرّي بيترفض — والسرّي بيتقال ليه اترفض صراحة."""
        text = (text or "").strip()
        if not text:
            return False, "مفيش حاجة أفتكرها — اكتب بعد (افتكر) اللي عايزني أفتكره."
        if self.looks_secret(text):
            return False, "مقدرش أفتكر كلمات سر أو توكنات أو مفاتيح — دي بيانات سرية ومش بتتخزن أبدًا."
        if kind not in KINDS:
            kind = "fact"
        if any(e["text"] == text for e in self.entries):
            return True, "دي موجودة عندي أصلًا — فاكرها."
        self.entries.append({
            "kind": kind,
            "text": text,
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        })
        self.entries = self.entries[-MAX_ENTRIES:]
        self.save()
        return True, f"تمام، فاكر: {text}"

    def recall(self, kind=None):
        """كل اللي فاكره (أو نوع واحد) — قايمة نصوص."""
        return [e["text"] for e in self.entries
                if kind is None or e["kind"] == kind]

    def search(self, keyword):
        """إدخالات فيها الكلمة — بحث بسيط بالنص."""
        keyword = (keyword or "").strip().lower()
        if not keyword:
            return []
        return [e["text"] for e in self.entries if keyword in e["text"].lower()]

    def forget(self, text):
        """يمسح الإدخالات اللي فيها النص. يرجّع عدد اللي اتمسح."""
        text = (text or "").strip().lower()
        if not text:
            return 0
        before = len(self.entries)
        self.entries = [e for e in self.entries if text not in e["text"].lower()]
        removed = before - len(self.entries)
        if removed:
            self.save()
        return removed

    def summary_text(self, lang="ar"):
        """نص جاهز يتقال لأحمد: كل اللي فاكره، أو إنه مش فاكر حاجة."""
        items = self.recall()
        if not items:
            return ("لسه مش فاكر حاجة عنك — قولّي (افتكر ...) وأنا أفتكر." if lang == "ar"
                    else "I don't remember anything about you yet — tell me (remember ...) and I will.")
        lines = ["اللي فاكره عنك:" if lang == "ar" else "What I remember about you:"]
        for i, item in enumerate(items, 1):
            lines.append(f"{i}. {item}")
        return "\n".join(lines)
