# marketing/email.py — مسودات إيميل تسويقي (عناوين + جسم الرسالة).
# 3 عناوين للموضوع + جسم فيه ترحيب و3 فوائد ودعوة — الإيميل التسويقي
# لازم يتبعت لقايمة مشتركين وافقوا يستلموا (Opt-in) بس، مش سبام.

_SUBJECTS = [
    "جديد! {product} وصل — شوف العرض",
    "{product} بخصم لفترة محدودة — متفوّتش",
    "ليه {product} هو اختيارك الصح؟",
]


def marketing_email(product, lang="ar"):
    """يرجّع مسودة إيميل تسويقي: عناوين + جسم. مفيش أي إرسال بيحصل هنا."""
    product = (product or "").strip()
    if not product:
        return None
    subjects = [s.format(product=product) for s in _SUBJECTS]
    body = (
        f"أهلًا بيك!\n\n"
        f"عندنا خبر حلو: {product} بقى متاح دلوقتي، وعاملين عليه عرض خاص لفترة محدودة.\n\n"
        f"ليه {product}؟\n"
        f"• جودة تستاهلها — معمول بعناية عشان يعجبك.\n"
        f"• سعر مناسب — قيمة حقيقية مقابل اللي بتدفعه.\n"
        f"• تجربة سهلة — اطلب في دقايق وهيوصلك بسرعة.\n\n"
        f"اطلب دلوقتي من موقعنا أو رد على الإيميل ده لأي استفسار.\n\n"
        f"شكرًا لثقتك فينا!\n\n"
        f"— فريق التسويق\n"
        f"ملحوظة: الإيميل ده مسودة — راجع الأسعار والروابط قبل الإرسال، "
        f"وابعت لقايمة مشتركين وافقوا يستلموا بس."
    )
    return {"product": product, "subjects": subjects, "body": body}


def format_email(email, lang="ar"):
    """ينسّق مسودة الإيميل كنص جاهز."""
    if not email:
        return "مفيش إيميل — اكتب مثلًا: ايميل تسويقي لـ مطعم"
    lines = [f"إيميل تسويقي: {email['product']}", "عناوين مقترحة للموضوع:"]
    for i, s in enumerate(email["subjects"], 1):
        lines.append(f"  {i}. {s}")
    lines.append("\nجسم الرسالة:\n" + email["body"])
    return "\n".join(lines)
