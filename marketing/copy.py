# marketing/copy.py — مولّد نصوص الإعلانات (عناوين + وصف + CTA).
# 4 أساليب جاهزة: ودود (friendly) / عاجل (urgent) / فاخر (luxury) / خصم (discount).
# قوالب عربية بيتملّى فيها اسم المنتج — مش كتابة إبداعية حرة، فالنسخة
# لازم تتراجع قبل النشر، ومتحطّش ادعاءات مش حقيقية عن المنتج.

_STYLES = {
    "friendly": {
        "headlines": [
            "جرّب {product} النهاردة — هتحبه من أول مرة!",
            "ليه الكل بيتكلم عن {product}؟ جرّب بنفسك.",
            "{product} — ببساطة، أحسن اختيار ليك.",
            "يومك أحلى مع {product}.",
            "{product} — جودة تستاهلها، وسعر يناسبك.",
        ],
        "description": ("{product} اتعمل عشان يسهّل عليك يومك — جودة كويسة، "
                        "وسعر مناسب، وتجربة مريحة من أول مرة. جرّبه وقولنا رأيك!"),
        "cta": "جرّبه دلوقتي",
    },
    "urgent": {
        "headlines": [
            "عرض محدود! {product} — الحق قبل ما يخلص.",
            "آخر فرصة: {product} بخصم، الكمية محدودة!",
            "متستناش — {product} بيخلص بسرعة!",
            "اليوم بس: {product} بعرض ميتفوّتش.",
            "{product} — العرض بينتهي قريب، الحق مكانك.",
        ],
        "description": ("العرض على {product} لفترة محدودة وبكمية محدودة — "
                        "لو فاتك هتستنى كتير. احجز مكانك دلوقتي قبل ما العرض يخلص."),
        "cta": "احجز دلوقتي قبل ما يخلص",
    },
    "luxury": {
        "headlines": [
            "{product} — فخامة تستحقها.",
            "الاختيار الأول للناس اللي بتعرف تختار: {product}.",
            "{product} — تفاصيل صغيرة بتعمل فرق كبير.",
            "لما الجودة تبقى أسلوب حياة: {product}.",
            "{product} — مش مجرد منتج، دي تجربة.",
        ],
        "description": ("{product} للي بيدوّروا على الأفضل — خامات مختارة بعناية، "
                        "وتفاصيل معمولة صح، وتجربة مختلفة من أول لمسة."),
        "cta": "اكتشف التجربة",
    },
    "discount": {
        "headlines": [
            "خصم كبير على {product} — وفّر دلوقتي!",
            "{product} بسعر أقل — وفر فلوسك من غير ما تضحّي بالجودة.",
            "خصم + جودة = {product}.",
            "ليه تدفع أكتر؟ {product} بخصم النهاردة.",
            "{product} — العرض اللي كنت مستنيه.",
        ],
        "description": ("{product} دلوقتي بخصم حقيقي — نفس الجودة اللي تعرفها، "
                        "بسعر أقل. العرض لفترة محدودة، فاستغلّه قبل ما ينتهي."),
        "cta": "وفّر دلوقتي",
    },
}

# أسماء الأسلوب بالعربي -> المفتاح الإنجليزي (عشان "اكتب إعلان بأسلوب عاجل").
STYLE_ALIASES = {
    "ودود": "friendly", "عادي": "friendly", "friendly": "friendly",
    "عاجل": "urgent", "مستعجل": "urgent", "urgent": "urgent",
    "فاخر": "luxury", "فخم": "luxury", "luxury": "luxury",
    "خصم": "discount", "تخفيض": "discount", "discount": "discount",
}


def resolve_style(text):
    """يطلع الأسلوب من نص الأمر — الافتراضي ودود."""
    low = (text or "").lower()
    for alias, key in STYLE_ALIASES.items():
        if alias in low:
            return key
    return "friendly"


def generate_ad(product, style="friendly", lang="ar"):
    """يرجّع إعلان كامل: عناوين + وصف + CTA. style: اسم الأسلوب أو alias عربي."""
    product = (product or "").strip()
    if not product:
        return None
    style = STYLE_ALIASES.get((style or "").lower(), style) if style else "friendly"
    if style not in _STYLES:
        style = "friendly"
    tpl = _STYLES[style]
    return {
        "product": product,
        "style": style,
        "headlines": [h.format(product=product) for h in tpl["headlines"]],
        "description": tpl["description"].format(product=product),
        "cta": tpl["cta"],
    }


def format_ad(ad, lang="ar"):
    """ينسّق الإعلان كنص جاهز للعرض/النسخ."""
    if not ad:
        return "مفيش إعلان — اكتب مثلًا: اكتب إعلان لـ مطعم"
    lines = [f"إعلان: {ad['product']} (أسلوب: {ad['style']})", "العناوين:"]
    for i, h in enumerate(ad["headlines"], 1):
        lines.append(f"  {i}. {h}")
    lines.append(f"الوصف: {ad['description']}")
    lines.append(f"الدعوة (CTA): {ad['cta']}")
    return "\n".join(lines)
