# marketing/campaign.py — مخطط الحملات التسويقية (قواعد + تماثيل، مش LLM).
# المنتج -> الجمهور -> القنوات -> الرسالة -> تقسيم الميزانية -> جدول زمني.
# الجمهور والقنوات بيتحددوا من نوع المنتج (كلمات مفتاحية عربي/إنجليزي)،
# والميزانية بتتقسم بنسب ثابتة بتجمع 100% — لو مفيش ميزانية، بنعرض النسب بس.

# (كلمة مفتاحية في اسم المنتج، الجمهور، القنوات)
_PERSONAS = [
    (("أكل", "مطعم", "طعام", "قهوة", "حلويات", "مشروب", "عصير", "food", "restaurant", "coffee"),
     "عائلات وشباب بيحبوا يجربوا أكل جديد",
     ["فيسبوك", "إنستجرام", "تيك توك", "واتساب"]),
    (("تطبيق", "برنامج", "برمجة", "تقنية", "ذكاء", "سوفتوير", "موبايل", "app", "software", "tech"),
     "مبرمجين وطلبة وموظفين مهتمين بالتقنية",
     ["يوتيوب", "فيسبوك", "جوجل", "إنستجرام"]),
    (("ملابس", "موضة", "أزياء", "شنط", "حذاء", "عطور", "fashion", "clothes"),
     "شباب 18-35 مهتمين بالموضة والمظهر",
     ["إنستجرام", "تيك توك", "فيسبوك"]),
    (("كورس", "تعليم", "إنجليزي", "دورة", "مذاكرة", "تدريب", "مدرسة", "course", "english", "education"),
     "طلبة وموظفين عايزين يطوروا نفسهم",
     ["فيسبوك", "يوتيوب", "واتساب", "جوجل"]),
    (("عقار", "شقة", "فيلا", "عقارات", "real estate", "apartment"),
     "عائلات ومستثمرين بيدوروا على سكن أو استثمار",
     ["فيسبوك", "جوجل", "يوتيوب"]),
    (("سيارة", "عربية", "car",),
     "شباب وعائلات بيفكروا يشتروا أو يبدّلوا عربية",
     ["فيسبوك", "يوتيوب", "جوجل"]),
    # مقاولات وخدمات فلل: الجمهور أصحاب الفلل والمنازل في مكان الخدمة —
    # مش "جمهور عام" أبدًا (غلطة اتكشفت في تجربة حية 28 نوفمبر 2026).
    (("مقاولات", "انترلوك", "إنترلوك", "دهانات", "دهان", "صبغ",
      "نجارة", "حدادة", "حداد", "ترميم", "تشطيب", "فيلا", "فلل",
      "بناء", "contracting", "interlock", "painting", "renovation"),
     "أصحاب الفلل والمنازل في أبوظبي وكل الإمارات",
     ["فيسبوك", "واتساب", "جوجل", "إنستجرام"]),
]

_DEFAULT_AUDIENCE = "جمهور عام مهتم بالمنتج"
_DEFAULT_CHANNELS = ["فيسبوك", "إنستجرام", "واتساب", "جوجل"]

# تقسيم الميزانية حسب عدد القنوات (النسب بتجمع 100%).
_BUDGET_SPLITS = {
    2: [60, 40],
    3: [45, 35, 20],
    4: [40, 30, 20, 10],
}

_TIMELINE = [
    ("الأسبوع 1", "إطلاق وتشويق: بوستات تعريفية بالمنتج + فيديو قصير."),
    ("الأسبوع 2", "الإعلانات الرئيسية: أقوى رسالة + عرض الافتتاح."),
    ("الأسبوع 3", "عروض وتفاعل: خصم محدود + أسئلة للجمهور + إعادة نشر تعليقات العملاء."),
    ("الأسبوع 4", "إعادة استهداف + تقرير: إعلانات للي شافوا ومشتروش + قياس النتائج."),
]


def _detect_persona(product):
    """يطلع الجمهور والقنوات من نوع المنتج — لو مش معروف، جمهور عام.
    شخصية المقاولات بتظبط المكان من نص المنتج (أبوظبي/دبي/...) بدل
    جمهور ثابت — الجمهور لازم ييجي من المهمة نفسها."""
    low = (product or "").lower()
    for keywords, audience, channels in _PERSONAS:
        if any(k in low for k in keywords):
            if "أصحاب الفلل والمنازل في أبوظبي" in audience:
                if "دبي" in low:
                    audience = "أصحاب الفلل والمنازل في دبي وكل الإمارات"
                elif "الشارقة" in low:
                    audience = "أصحاب الفلل والمنازل في الشارقة وكل الإمارات"
                elif "أبوظبي" not in low and "أبو ظبي" not in low:
                    audience = "أصحاب الفلل والمنازل في الإمارات"
            return audience, list(channels)
    return _DEFAULT_AUDIENCE, list(_DEFAULT_CHANNELS)


def plan_campaign(product, audience=None, budget=None, currency=None, lang="ar"):
    """يرجّع خطة حملة كاملة كقاموس. budget: رقم اختياري — لو مفيش،
    بنعرض النسب بس. العملة بتتكشف من نص المنتج (أبوظبي -> درهم).
    مفيش أي إنفاق بيحصل — دي خطة على الورق بس."""
    product = (product or "").strip()
    if not product:
        return None
    from marketing.budget import detect_currency
    _code, currency_label = (detect_currency(product) if not currency
                             else (currency, {"AED": "درهم", "EGP": "جنيه",
                                              "SAR": "ريال", "USD": "دولار"}.get(currency, currency)))
    detected_audience, channels = _detect_persona(product)
    audience = (audience or "").strip() or detected_audience
    split = _BUDGET_SPLITS.get(len(channels), [100 // len(channels)] * len(channels))
    budget_split = []
    for channel, pct in zip(channels, split):
        entry = {"channel": channel, "percent": pct}
        if budget:
            entry["amount"] = round(budget * pct / 100)
        budget_split.append(entry)
    return {
        "product": product,
        "audience": audience,
        "channels": channels,
        "message": f"{product} — الحل اللي بتدوّر عليه، بجودة تستاهلها وسعر مناسب.",
        "budget": budget,
        "currency": _code,
        "currency_label": currency_label,
        "budget_split": budget_split,
        "timeline": [{"week": w, "action": a} for w, a in _TIMELINE],
        "goal": f"زيادة الوعي بـ {product} وتحويل المهتمين لعملاء خلال 4 أسابيع.",
    }


def format_campaign(plan, lang="ar"):
    """ينسّق خطة الحملة كنص عربي جاهز للعرض."""
    if not plan:
        return "مفيش خطة — اكتب مثلًا: اعمل حملة لـ مطعم"
    lines = [f"حملة تسويقية: {plan['product']}",
             f"الهدف: {plan['goal']}",
             f"الجمهور: {plan['audience']}",
             f"القنوات: {', '.join(plan['channels'])}",
             f"الرسالة الأساسية: {plan['message']}",
             "تقسيم الميزانية:"]
    cur = plan.get("currency_label", "جنيه")
    for entry in plan["budget_split"]:
        if "amount" in entry:
            lines.append(f"  • {entry['channel']}: {entry['percent']}% ({entry['amount']} {cur})")
        else:
            lines.append(f"  • {entry['channel']}: {entry['percent']}%")
    lines.append("الجدول الزمني:")
    for item in plan["timeline"]:
        lines.append(f"  • {item['week']}: {item['action']}")
    lines.append("ملحوظة: دي خطة على الورق — راجع الرسالة والأسعار قبل أي إنفاق فعلي.")
    return "\n".join(lines)


def campaign_summary(plan, lang="ar"):
    """ملخص قصير (للوضع الصوتي — أقل من 200 حرف)."""
    if not plan:
        return "مفيش خطة."
    return (f"حملة {plan['product']} للجمهور: {plan['audience']}، "
            f"على {', '.join(plan['channels'][:2])}، خلال 4 أسابيع.")
