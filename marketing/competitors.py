# marketing/competitors.py — تحليل المنافسين من معلومات عامة
# بيديها أحمد بنفسه (نص صفحة عامة لصقه، أو قايمة روابط).
# بصراحة وقاعدة أمان:
# - جارفيس مش بيزحف (scrape) أي موقع لوحده، ومش بيفتح روابط من نفسه.
# - التحليل بيشتغل على النص اللي أحمد لصقه بس — معلومات عامة منشورة
#   (العروض والأسعار الظاهرة والكلمات اللي بيستخدموها).
# - ممنوع: سرقة محتوى، أو نسخ إعلاناتهم حرفيًا، أو جمع بيانات خاصة.

import re
from collections import Counter

# كلمات بتدل على تموضع (positioning) المنافس.
_POSITIONING = [
    (("خصم", "رخيص", "أرخص", "وفّر", "تخفيض", "discount", "cheap"),
     "منافسة بالسعر — بيركز على الخصومات والرخص"),
    (("فاخر", "فخم", "بريميوم", "راقي", "luxury", "premium"),
     "تموضع فاخر — بيركز على الجودة العالية والفخامة"),
    (("سريع", "توصيل سريع", "في نفس اليوم", "fast", "same day"),
     "تموضع بالسرعة — بيركز على التوصيل والتنفيذ السريع"),
    (("جودة", "أصلي", "مضمون", "quality", "original"),
     "تموضع بالجودة — بيركز على الأصالة والضمان"),
    (("الأكبر", "الأول", "الأفضل", "best", "biggest", "number one"),
     "تموضع بالريادة — بيدّعي إنه الأكبر أو الأول"),
]

# أنماط عروض ظاهرة في النص (عربي/إنجليزي).
_OFFER_PATTERNS = [
    (r"خصم\s*\d+\s*%", "خصم بالنسبة المئوية"),
    (r"توصيل مجاني", "توصيل مجاني"),
    (r"هدية", "هدية مع الشراء"),
    (r"تقسيط", "تقسيط"),
    (r"اشتر[ِ ]\w+\s+و?خد", "عرض اشترِ وخد"),
    (r"free delivery", "توصيل مجاني"),
    (r"\d+\s*%\s*off", "خصم بالنسبة المئوية"),
    (r"buy\s+\w+\s+get", "عرض اشترِ وخد"),
]

# حاجات لو مش مذكورة في نص المنافس، دي فجوة ممكن تستغلها.
_GAP_CHECKS = [
    ("ضمان", "مفيش ضمان مذكور — دي فرصة: قدّم ضمان واضح"),
    ("توصيل", "مفيش توصيل مذكور — دي فرصة: وضّح التوصيل والسرعة"),
    ("الدفع", "مفيش طرق دفع مذكورة — دي فرصة: وضّح الدفع عند الاستلام/أونلاين"),
    ("آراء العملاء", "مفيش آراء عملاء — دي فرصة: انشر تقييمات حقيقية"),
    ("تواصل", "مفيش قناة تواصل واضحة — دي فرصة: رقم واتساب ظاهر"),
    ("خصم", "مفيش خصم مذكور — دي فرصة: عرض افتتاحي"),
]

_AR_STOPWORDS = {
    "من", "في", "على", "إلى", "الى", "و", "أو", "او", "لا", "مش", "ده",
    "دي", "هو", "هي", "ما", "مع", "عن", "بعد", "قبل", "لدى", "لدي",
    "كل", "أي", "اي", "عند", "نحن", "نحنا", "التي", "الذي", "اللذين",
}
_EN_STOPWORDS = {
    "the", "and", "for", "with", "you", "your", "our", "are", "from",
    "this", "that", "more", "best", "free", "now", "all", "shop",
}


def _content_words(text, limit=12):
    """أكتر الكلمات تكرارًا في النص (كلمات محتوى بس) — دي الكلمات
    اللي المنافس بيستهدفها على الأرجح."""
    words = re.findall(r"[\w\u0600-\u06ff]+", (text or "").lower())
    words = [w.strip("؟?!.،") for w in words
             if len(w.strip("؟?!.،")) > 2
             and w not in _AR_STOPWORDS and w not in _EN_STOPWORDS]
    return [w for w, _ in Counter(words).most_common(limit)]


def analyze_competitor(text, name="منافس"):
    """يحلل نص عامة لصقه أحمد عن منافس: التموضع + العروض + الكلمات
    المستهدفة + الفجوات. مفيش أي زحف أو فتح روابط هنا."""
    text = (text or "").strip()
    if not text:
        return None
    low = text.lower()
    positioning = "تموضع مش واضح من النص — محتاج نص أطول"
    for keywords, label in _POSITIONING:
        if any(k in low for k in keywords):
            positioning = label
            break
    offers = []
    for pattern, label in _OFFER_PATTERNS:
        if re.search(pattern, low):
            offers.append(label)
    gaps = [gap for marker, gap in _GAP_CHECKS if marker not in text]
    return {
        "name": name,
        "positioning": positioning,
        "offers": offers,
        "keywords": _content_words(text),
        "gaps": gaps,
    }


def analyze_competitors(competitors):
    """يحلل كذا منافس: competitors = [(name, text), ...] — ويرجّع
    تحليل كل واحد + كلمات مشتركة بينهم + فجوات مشتركة."""
    results = []
    for name, text in competitors:
        item = analyze_competitor(text, name)
        if item:
            results.append(item)
    if not results:
        return {"competitors": [], "shared_keywords": [], "shared_gaps": []}
    all_keywords = [k for r in results for k in r["keywords"]]
    shared_keywords = [w for w, c in Counter(all_keywords).most_common()
                       if c >= 2]
    all_gaps = [g for r in results for g in r["gaps"]]
    shared_gaps = [g for g, c in Counter(all_gaps).most_common() if c >= 2]
    return {"competitors": results,
            "shared_keywords": shared_keywords,
            "shared_gaps": shared_gaps}


def format_analysis(analysis, lang="ar"):
    """ينسّق تحليل المنافسين كنص عربي جاهز.
    lang اختيارية (للتوافق مع باقي دوال التنسيق اللي بتاخد lang)."""
    if not analysis or not analysis.get("competitors"):
        return ("مفيش تحليل — الصق نص صفحة منافس عامة، مثلًا: "
                "حلّل منافس: <النص>")
    lines = ["تحليل المنافسين:"]
    for comp in analysis["competitors"]:
        lines.append(f"\n— {comp['name']}:")
        lines.append(f"  التموضع: {comp['positioning']}")
        lines.append("  العروض الظاهرة: " + (", ".join(comp["offers"]) if comp["offers"] else "مفيش عروض واضحة في النص"))
        lines.append("  الكلمات المستهدفة: " + (", ".join(comp["keywords"]) if comp["keywords"] else "—"))
        lines.append("  الفجوات (فرص ليك):")
        for gap in comp["gaps"]:
            lines.append(f"    • {gap}")
    if analysis.get("shared_keywords"):
        lines.append("\nكلمات بيتنافس عليها الكل: " + ", ".join(analysis["shared_keywords"]))
    if analysis.get("shared_gaps"):
        lines.append("فجوات مشتركة عند الكل (أكبر فرصة ليك):")
        for gap in analysis["shared_gaps"]:
            lines.append(f"  • {gap}")
    lines.append("\nملحوظة: التحليل من نص عام لصقته أنت — مش زحف، ومتنسخش إعلاناتهم حرفيًا.")
    return "\n".join(lines)
