# memory.py — ذاكرة جارفيس الدائمة (ملف JSON محلي).
# بيفتكر مشاريع أحمد وتفضيلاته وقراراته بين الجلسات — من غير ما
# يبعت أي حاجة لبرّه الجهاز.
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
SECRET_PATTERNS = [
    r"password", r"passwd", r"\bpwd\b", r"كلمة\s*السر", r"كلمة\s*المرور",
    r"باسورد", r"باسوورد", r"token", r"توكن", r"توكين", r"api[\s_-]?key", r"secret",
    r"bearer", r"private\s*key", r"مفتاح\s*خاص", r"رقم\s*سري",
    r"sk-[A-Za-z0-9]{8,}", r"ghp_[A-Za-z0-9]{10,}",
]
_SECRET_RE = re.compile("|".join(f"(?:{p})" for p in SECRET_PATTERNS),
                        re.IGNORECASE)

MAX_ENTRIES = 200

KINDS = ("fact", "project", "preference", "decision")


class Memory:
    """ذاكرة بسيطة: قايمة إدخالات {kind, text, timestamp} في ملف JSON."""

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
        """True لو النص شكله سرّ (باسورد/توكن/مفتاح) — مينفعش يتخزن."""
        return bool(_SECRET_RE.search(text or ""))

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
