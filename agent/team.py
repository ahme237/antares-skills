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
    """كل المعرفة المحفوظة: knowledge.txt + cyber + lecturer + marketing
    + ملفات المعرفة في knowledge/ نفسها (زي competitors-abu-dhabi.md)."""
    base = base_dir or BASE_DIR
    pairs = _load_qa_file(os.path.join(base, "knowledge.txt"))
    kdir = os.path.join(base, "knowledge")
    if os.path.isdir(kdir):
        for name in sorted(os.listdir(kdir)):
            if name.endswith(".md"):
                pairs.extend(_load_qa_file(os.path.join(kdir, name)))
    for sub in ("cyber", "lecturer", "marketing"):
        d = os.path.join(base, "knowledge", sub)
        if os.path.isdir(d):
            for name in sorted(os.listdir(d)):
                if name.endswith(".md"):
                    pairs.extend(_load_qa_file(os.path.join(d, name)))
    return pairs


def _site_slug(goal):
    """اسم مجلد الموقع من الهدف — ثابت وحروفه آمنة."""
    low = (goal or "").lower()
    if ("أبوظبي" in low or "أبو ظبي" in low) and any(
            k in low for k in ("مقاولات", "انترلوك", "إنترلوك", "دهانات",
                              "نجارة", "حدادة", "ترميم", "فلل")):
        return "contracting-abu-dhabi"
    if "مول" in low:
        return "mall-site"
    return "mysite"


def _site_services(goal):
    """خدمات المهمة + مكانها — من marketing/seo (نفس التفكيك بتاع الكلمات)."""
    try:
        from marketing.seo import extract_location, extract_services
        services = extract_services(goal)
        location, _areas = extract_location(goal)
        return services, location or ""
    except Exception:  # noqa: BLE001 - من غير خدمات، الموقع بيتعمل عام
        return [], ""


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


def extract_product_name(goal):
    """اسم قصير للمنتج/النشاط من نص المهمة — مش الجملة كلها.
    'انا شغال في المقاولات في أبوظبي: تركيب انترلوك ...، عايز موقع
    إلكتروني والمنافسين...' -> 'شركة مقاولات في أبوظبي'.
    الاسم القصير هو اللي بيروح للحملة والإعلان وسطر الخطة —
    الجملة الكاملة كانت بتتكرر حرفيًا في العناوين والرسايل."""
    text = extract_subject(goal or "")
    low = text.lower()
    stripped = False
    for prefix in _PRODUCT_PREFIXES:
        if low.startswith(prefix):
            text = text[len(prefix):].strip()
            low = text.lower()
            stripped = True
            break
    for marker in _REQUEST_MARKERS:
        if marker in text:
            text = text.split(marker, 1)[0].strip()
            break
    # "لمطعم" -> "مطعم" — بس لو اتشالت بادئة أمر قبلها، عشان
    # منتج اسمه بيبدأ بـ "ل" أصلًا (زي "لبن") ميتقصّش.
    if stripped:
        if text.startswith("لـ"):
            text = text[2:].strip()
        elif text.startswith("ل") and len(text) > 2:
            text = text[1:]
    # نشاط خدمات بمكان -> اسم مختصر: "شركة مقاولات في أبوظبي".
    try:
        from marketing.seo import extract_location, extract_services
        services = extract_services(text)
        location, _areas = extract_location(text)
        if services and location:
            if "مقاولات" in text:
                return f"شركة مقاولات في {location}"
            return f"{services[0]} في {location}"
    except Exception:  # noqa: BLE001 - من غير خدمات، كمّل للبديل
        pass
    # آخر حل: أول عبارة بس، بحد أقصى 60 حرف.
    for sep in ("،", ":", " - "):
        if sep in text:
            text = text.split(sep, 1)[0].strip()
            break
    return text[:60].strip() if len(text) > 60 else text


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


# بادئات أوامر/وصف بتتشال قبل استخراج اسم المنتج القصير.
_PRODUCT_PREFIXES = (
    "اعمل حملة تسويقية لـ", "اعمل حملة تسويقية ", "حملة تسويقية لـ",
    "حملة تسويقية ", "اعمل حملة لـ", "اعمل حملة ", "حملة لـ", "حملة ",
    "اعمل خطة تسويقية لـ", "خطة تسويقية لـ", "خطة تسويقية ",
    "تسويقية لـ", "تسويقية ",
    "خطط لـ", "خطط ل", "اكتب إعلان لـ", "اكتب اعلان لـ",
    "إعلان لـ", "اعلان لـ", "اعمل موقع ", "اعمل موقع",
    "أنا شغال في ", "انا شغال في ", "أنا بشتغل في ", "انا بشتغل في ",
    "شغال في ", "بشتغل في ",
)

# علامات بداية الطلب الفعلي — اللي قبلها وصف النشاط، واللي بعدها
# طلبات ("عايز موقع..."، "والمنافسين...") مش جزء من اسم المنتج.
_REQUEST_MARKERS = (
    "، عايز", " عايز", "، عاوز", " عاوز", "، أريد", " أريد",
    "، اريد", " اريد", "، محتاج", " محتاج", "، والمنافسين",
    " والمنافسين", "، وتكلفة", " وتكلفة", "، والكلمات", " والكلمات",
)


def _dedupe_lines(text):
    """يشيل السطور المكررة بالظبط من النتيجة — الفشل بيتقال مرة واحدة."""
    seen = set()
    out = []
    for line in str(text or "").split("\n"):
        if line.strip() and line in seen:
            continue
        seen.add(line)
        out.append(line)
    return "\n".join(out)


class TeamRunner:
    """بيشغّل خطة: كل خطوة عند الوكيل بتاعها، والنتيجة بتتجمع،
    والمراجع بيراجع في الآخر (ويرجّع الشغل مرة واحدة لو فيه مشكلة)."""

    def __init__(self, base_dir=None):
        self.base_dir = base_dir or BASE_DIR
        self.log = []

    def _log(self, agent, step, result, ok=True):
        entry = {"agent": agent, "step": step, "result": result, "ok": ok}
        # نفس السطر بالظبط ميتسجلش مرتين ورا بعض — الفشل بيتقال مرة واحدة.
        if (self.log and self.log[-1]["agent"] == agent
                and self.log[-1]["step"] == step
                and self.log[-1]["result"] == result):
            return self.log[-1]
        self.log.append(entry)
        return entry

    def _run_step(self, step, plan, context):
        agent = step["agent"]
        goal = plan["goal"]
        subject = extract_product_name(goal)
        if agent == "researcher":
            # مهمة مقاولات في أبوظبي — أي نوع خطة (تسويق/موقع/عام):
            # الباحث بيجيب المنافسين الحقيقيين المعروفين من المعرفة،
            # مش "مفيش إجابة جاهزة". (كان مربوط بنوع "site" بس،
            # فمهمة تسويق زي مهمة أحمد كانت بتفشل.)
            try:
                from marketing.known_competitors import (
                    is_abu_dhabi_contracting, known_competitors_summary)
                if is_abu_dhabi_contracting(goal):
                    return self._log(agent, step["title"],
                                     known_competitors_summary(), True)
            except Exception:  # noqa: BLE001 - كمّل للبحث العادي
                pass
            answer = search_knowledge(goal, self.base_dir)
            if not answer:
                # جرّب بالاسم القصير — الجملة الكاملة نادرًا ما تطابق
                # سؤال محفوظ، والاسم القصير بيطابق أكتر.
                answer = search_knowledge(subject, self.base_dir)
            if answer:
                return self._log(agent, step["title"], answer, True)
            # مفيش إجابة: فشل واضح مرة واحدة، مش سطر بيتكرر في النتيجة.
            return self._log(agent, step["title"],
                             "مفيش إجابة جاهزة في المعرفة المحفوظة عن الموضوع ده.",
                             False)
        if agent == "coder":
            # مهمة موقع: المبرمج بيبني مسودة موقع حقيقية — صفحة لكل
            # خدمة مذكورة في الهدف — مش هيكل فاضي ولا "فيه مشكلة" بس.
            # نوع "site" أو خطة مركّبة معلّمة needs_site (تسويق + موقع).
            if plan.get("type") == "site" or plan.get("needs_site"):
                try:
                    import webdev
                    services, location = _site_services(goal)
                    slug = _site_slug(goal)
                    if services:
                        folder, pages = webdev.create_service_site(
                            slug, title=subject, services=services,
                            location=location)
                    else:
                        folder = webdev.create_site(slug, title=subject)
                        pages = ["index.html"] if folder else []
                    if folder and pages:
                        context["site_path"] = folder
                        context["site_pages"] = pages
                        context["site_services"] = services
                        return self._log(
                            agent, step["title"],
                            f"الموقع اتبنى في {folder} — {len(pages)} صفحة: "
                            f"{', '.join(pages)}"
                            + (f" — الخدمات: {', '.join(services)}"
                               if services else ""), True)
                    return self._log(agent, step["title"],
                                     "المبرمج مقدرش يبني الموقع — اسم المجلد مش صالح.", False)
                except Exception as e:  # noqa: BLE001 - فشل واضح مرة واحدة
                    return self._log(agent, step["title"],
                                     f"المبرمج مقدرش يبني الموقع: {e}", False)
            try:
                from coder.generate import generate_function
                _name, code, _test, known = generate_function(goal)
                if known:
                    return self._log(agent, step["title"], code, True)
                # نمط مش معروف: فشل واضح مرة واحدة — مش هيكل فاضي بيتكرر.
                return self._log(
                    agent, step["title"],
                    "المبرمج مقدرش يولّد كود للمهمة دي — النمط مش من "
                    "الأنماط التسعة الجاهزة، ومحتاج الموديل الاختياري "
                    "أو كود يتكتب يدويًا.", False)
            except Exception:  # noqa: BLE001 - المبرمج مش لازم يوقّع الفريق
                return self._log(agent, step["title"],
                                 "مساعد المبرمج مش متاح في النسخة دي.", False)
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
            # موقع اتبنى: الكاتب بيلخّص الموقع الحقيقي — المسار والصفحات
            # والخدمات — مش "مفيش تفاصيل جاهزة".
            if context.get("site_pages"):
                pages = context["site_pages"]
                services = context.get("site_services") or []
                result = (f"الموقع جاهز في {context.get('site_path')}: "
                          f"{len(pages)} صفحة ({', '.join(pages)})")
                if services:
                    result += f" — الخدمات: {', '.join(services)}"
                return self._log(agent, step["title"], result, True)
            parts = [e["result"] for e in self.log if e["ok"]]
            result = "\n\n".join(parts) if parts else f"ملخص عن {goal}: مفيش تفاصيل جاهزة."
            return self._log(agent, step["title"], result, True)
        # أي وكيل تاني: النتيجة الفاشلة مبتتجمعش في المسودة.
        if agent == "reviewer":
            result = context.get("draft", "")
            ok, issues = review_result(result, goal)
            # موقع اتبنى: المراجع بيتأكد إن الملفات موجودة فعلًا على
            # القرص وفيها أسماء الخدمات — مش بيعتمد على النص بس.
            if context.get("site_path"):
                folder = context["site_path"]
                for fname in context.get("site_pages") or []:
                    full = os.path.join(folder, fname)
                    if not os.path.isfile(full):
                        ok = False
                        issues.append(f"صفحة ناقصة على القرص: {fname}")
                for service in context.get("site_services") or []:
                    found = False
                    for fname in context.get("site_pages") or []:
                        try:
                            with open(os.path.join(folder, fname),
                                      encoding="utf-8") as f:
                                if service in f.read():
                                    found = True
                                    break
                        except OSError:
                            pass
                    if not found:
                        ok = False
                        issues.append(f"الخدمة مش موجودة في صفحات الموقع: {service}")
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
                    # منتجة (مش المراجع) مرة واحدة بس — وبس لو كانت ناجحة.
                    # خطوة فاشلة أصلًا مش بتتعاد: تكرار الفشل نفسه مش حل.
                    productive = [s for s in plan["steps"]
                                  if s["agent"] not in ("reviewer",)]
                    last_ok = [e for e in self.log
                               if e["agent"] not in ("reviewer",) and e["ok"]]
                    if productive and last_ok:
                        warnings.append("المراجع رجّع الشغل مرة — إعادة تشغيل آخر خطوة منتجة.")
                        self._run_step(productive[-1], plan, context)
                        draft = "\n\n".join(e["result"] for e in self.log
                                            if e["agent"] not in ("reviewer",) and e["ok"])
                        context["draft"] = draft
                        entry2 = self._run_step(step, plan, context)
                        if not entry2["ok"]:
                            warnings.append("المراجعة لسه لاقية مشاكل بعد الإعادة — النتيجة بتتسلم بتحذير.")
                    else:
                        warnings.append("المراجعة لقت مشاكل وآخر خطوة منتجة فشلت أصلًا — مش هتتعاد، النتيجة بتتسلم بتحذير.")
                continue
            entry = self._run_step(step, plan, context)
            # المسودة بتتجمع من كل النتائج الناجحة — المنافسين +
            # الحملة + الموقع — مش آخر خطوة بس (كانت بتضيّع اللي
            # قبلها، فالنتيجة النهائية كانت ملخص الموقع بس).
            # الفشل مبيتجمعش فيها، والنتيجة المكررة (الكاتب بيجمع
            # اللي قبله) مبتتضافش مرتين.
            if entry["ok"] and step["agent"] in (
                    "researcher", "marketer", "coder", "writer"):
                result_text = entry["result"]
                if result_text and result_text not in draft:
                    draft = (draft + "\n\n" + result_text) if draft else result_text
        result = _dedupe_lines(draft) if draft else "مفيش نتيجة."
        reviewed = any(e["agent"] == "reviewer" for e in self.log)
        return {"plan": plan, "log": self.log, "result": result,
                "reviewed": reviewed, "warnings": warnings}


def run_team(plan, base_dir=None):
    """دالة مريحة: شغّل خطة بالفريق كله."""
    return TeamRunner(base_dir=base_dir).run(plan)
