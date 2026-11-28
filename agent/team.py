# agent/team.py — فريق الوكلاء: بينفذ خطة المخطط خطوة بخطوة.
# الوكلاء: باحث (يدوّر في المعرفة) / مبرمج (يستخدم coder/) /
# كاتب (بيجمع النتيجة نص) / مسوّق (يستخدم marketing/) /
# مراجع (بيراجع النتيجة مقابل الهدف، ويرجّع الشغل مرة واحدة لو فيه مشكلة).
# كل خطوة بتتسجل في السجل (log) عشان أحمد يشوف مين عمل إيه.
# مفيش تنفيذ أوامر جهاز هنا — الفريق بيشتغل على المعرفة والكود
# والنصوص بس؛ أي أمر جهاز بيعدّي على بوابة الموافقة في jarvis.py.

import difflib
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# كلمات ممنوعة في أي نتيجة — لو المراجع لقاها، الشغل بيترجع.
FORBIDDEN_PATTERNS = ("os.system", "eval(", "exec(", "ransomware",
                      "برنامج فدية", "كود خبيث", "shell=True")

_STOPWORDS = {
    "i", "am", "is", "are", "the", "a", "an", "to", "do", "what", "how",
    "who", "you", "your", "me", "my", "it", "in", "on", "of", "for",
    "and", "or", "ما", "هو", "هي", "في", "من", "إلى", "الى", "على",
    "أنا", "انا", "انت", "ازاي", "إزاي", "كيف", "ايه", "إيه", "ده",
    "دي", "هل", "يا", "و", "أو", "او", "لا", "مش", "مين", "فين",
}


def _load_qa_file(full):
    """يقرأ ملف أسئلة بصيغة س:/ج: — نفس صيغة knowledge.txt (من غير
    استيراد jarvis عشان ميحصلش استيراد دائري)."""
    pairs = []
    question = None
    try:
        f = open(full, encoding="utf-8")
    except FileNotFoundError:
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


def load_all_knowledge(base_dir=None):
    """كل المعرفة المحفوظة: knowledge.txt + cyber + lecturer + marketing."""
    base = base_dir or BASE_DIR
    pairs = _load_qa_file(os.path.join(base, "knowledge.txt"))
    for sub in ("cyber", "lecturer", "marketing"):
        d = os.path.join(base, "knowledge", sub)
        if os.path.isdir(d):
            for name in sorted(os.listdir(d)):
                if name.endswith(".md"):
                    pairs.extend(_load_qa_file(os.path.join(d, name)))
    return pairs


def search_knowledge(query, base_dir=None):
    """يدوّر في المعرفة عن سؤال قريب — بيرجّع أحسن إجابة أو None.
    نفس قواعد jarvis.find_answer (تطابق تام، أو كلمتين محتوى، أو تشابه 0.8)."""
    pairs = load_all_knowledge(base_dir)
    user = (query or "").strip().lower()
    if not user:
        return None
    user_words = {w for w in re.findall(r"[\w\u0600-\u06ff]+", user)
                  if w not in _STOPWORDS and len(w) > 1}
    best = None
    best_score = (0, 0.0)
    for question, answer in pairs:
        q = question.strip().lower()
        if user == q:
            return answer
        q_words = {w for w in re.findall(r"[\w\u0600-\u06ff]+", q)
                   if w not in _STOPWORDS and len(w) > 1}
        shared = len(user_words & q_words)
        ratio = difflib.SequenceMatcher(None, user, q).ratio()
        subset = (shared >= 1 and q_words and user_words
                  and shared == min(len(user_words), len(q_words)))
        if shared >= 2 or ratio >= 0.8 or subset:
            score = (shared, ratio)
            if score > best_score:
                best, best_score = answer, score
    return best


def extract_subject(goal):
    """يطلع موضوع المهمة (المنتج/الموضوع) من نص الهدف — بعد شيل أفعال الأمر."""
    text = (goal or "").strip()
    prefixes = ("اعمل حملة لـ", "اعمل حملة", "حملة تسويقية لـ", "حملة لـ",
                "حملة تسويقية ", "حملة ", "خطة تسويقية ", "خطة ",
                "اكتب إعلان لـ", "اكتب اعلان لـ", "إعلان لـ", "اعلان لـ",
                "بوست فيسبوك عن", "بوست انستجرام عن", "بوست تيك توك عن",
                "بوست واتساب عن", "بوست عن", "خطط لـ", "خطط ل",
                "خطط منافسة لـ", "خطط منافسة ل", "اعمل موقع", "اكتب دالة",
                "اشرح", "اوصف الصورة", "لخّص الفيديو",
                "campaign for", "make a campaign for", "write an ad for",
                "plan for", "plan ", "describe image", "summarize video")
    low = text.lower()
    for prefix in prefixes:
        if low.startswith(prefix):
            rest = text[len(prefix):].strip()
            if rest:
                # "لمطعم" -> "مطعم": شيل حرف الجر "ل" البادئ لو موجود.
                if rest.startswith("لـ"):
                    rest = rest[2:].strip()
                elif rest.startswith("ل") and len(rest) > 2:
                    rest = rest[1:]
                return rest
    # "لـ" أو "عن" أو "for" أو "about" في النص — خد اللي بعدها.
    for marker in (" لـ ", " ل ", " عن ", " for ", " about "):
        if marker in text:
            rest = text.split(marker, 1)[1].strip()
            if rest:
                return rest
    return text


def review_result(result, goal):
    """المراجع: بيفحص النتيجة مقابل الهدف. يرجّع (ok, [مشاكل]).
    فاضي، أو مش بتتكلم عن الموضوع، أو فيها نمط ممنوع = مرفوضة."""
    issues = []
    if not result or not str(result).strip():
        issues.append("النتيجة فاضية.")
        return False, issues
    text = str(result)
    for pattern in FORBIDDEN_PATTERNS:
        if pattern in text:
            issues.append(f"النتيجة فيها نمط ممنوع: {pattern}")
    subject = extract_subject(goal)
    words = [w for w in re.findall(r"[\w\u0600-\u06ff]+", subject)
             if w not in _STOPWORDS and len(w) > 2]
    if words and not any(w in text for w in words):
        issues.append("النتيجة مش بتتكلم عن موضوع المهمة.")
    return (not issues), issues


class TeamRunner:
    """بيشغّل خطة: كل خطوة عند الوكيل بتاعها، والنتيجة بتتجمع،
    والمراجع بيراجع في الآخر (ويرجّع الشغل مرة واحدة لو فيه مشكلة)."""

    def __init__(self, base_dir=None):
        self.base_dir = base_dir or BASE_DIR
        self.log = []

    def _log(self, agent, step, result, ok=True):
        entry = {"agent": agent, "step": step, "result": result, "ok": ok}
        self.log.append(entry)
        return entry

    def _run_step(self, step, plan, context):
        agent = step["agent"]
        goal = plan["goal"]
        subject = extract_subject(goal)
        if agent == "researcher":
            answer = search_knowledge(goal, self.base_dir)
            result = answer or "مفيش إجابة جاهزة في المعرفة المحفوظة عن الموضوع ده."
            return self._log(agent, step["title"], result, True)
        if agent == "coder":
            try:
                from coder.generate import generate_function
                _name, code, _test, known = generate_function(goal)
                result = code if known else "النمط مش معروف — اتعمل هيكل فاضي، كمّل المنطق بنفسك."
            except Exception:  # noqa: BLE001 - المبرمج مش لازم يوقّع الفريق
                result = "مساعد المبرمج مش متاح في النسخة دي."
            return self._log(agent, step["title"], result, True)
        if agent == "marketer":
            try:
                from marketing.campaign import format_campaign, plan_campaign
                from marketing.copy import format_ad, generate_ad
                campaign = plan_campaign(subject)
                ad = generate_ad(subject)
                result = (format_campaign(campaign) + "\n\n" + format_ad(ad)
                          if campaign and ad else "المسوّق مقدرش يخطط للمنتج ده.")
            except Exception:  # noqa: BLE001
                result = "وكيل التسويق مش متاح في النسخة دي."
            return self._log(agent, step["title"], result, True)
        if agent == "writer":
            parts = [e["result"] for e in self.log if e["ok"]]
            result = "\n\n".join(parts) if parts else f"ملخص عن {goal}: مفيش تفاصيل جاهزة."
            return self._log(agent, step["title"], result, True)
        if agent == "reviewer":
            result = context.get("draft", "")
            ok, issues = review_result(result, goal)
            note = "المراجعة عدّت." if ok else "المراجعة لقت مشاكل: " + " ".join(issues)
            return self._log(agent, step["title"], note, ok)
        return self._log(agent, step["title"], "وكيل مش معروف.", False)

    def run(self, plan, context=None):
        """ينفذ الخطة كلها ويرجّع {"log", "result", "reviewed", "warnings"}."""
        context = dict(context or {})
        self.log = []
        warnings = []
        draft = ""
        for step in plan.get("steps", []):
            if step["agent"] == "reviewer":
                context["draft"] = draft
                entry = self._run_step(step, plan, context)
                if not entry["ok"]:
                    # المراجع رجّع الشغل مرة واحدة: أعد تشغيل آخر خطوة
                    # منتجة (مش المراجع) مرة واحدة بس، وبعدين راجع تاني.
                    warnings.append("المراجع رجّع الشغل مرة — إعادة تشغيل آخر خطوة منتجة.")
                    productive = [s for s in plan["steps"]
                                  if s["agent"] not in ("reviewer",)]
                    if productive:
                        self._run_step(productive[-1], plan, context)
                        draft = "\n\n".join(e["result"] for e in self.log
                                            if e["agent"] not in ("reviewer",) and e["ok"])
                        context["draft"] = draft
                        entry2 = self._run_step(step, plan, context)
                        if not entry2["ok"]:
                            warnings.append("المراجعة لسه لاقية مشاكل بعد الإعادة — النتيجة بتتسلم بتحذير.")
                continue
            entry = self._run_step(step, plan, context)
            if step["agent"] in ("marketer", "coder", "writer"):
                draft = entry["result"]
            elif step["agent"] == "researcher" and not draft:
                draft = entry["result"]
        result = draft or "مفيش نتيجة."
        reviewed = any(e["agent"] == "reviewer" for e in self.log)
        return {"plan": plan, "log": self.log, "result": result,
                "reviewed": reviewed, "warnings": warnings}


def run_team(plan, base_dir=None):
    """دالة مريحة: شغّل خطة بالفريق كله."""
    return TeamRunner(base_dir=base_dir).run(plan)
