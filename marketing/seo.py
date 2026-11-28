# marketing/seo.py — اقتراحات SEO: كلمات بحث + عنوان + وصف ميتا.
# الكلمات بتتولد من الموضوع نفسه بصيغ بحث حقيقية بيستخدمها الناس.
# قاعدة بعد تجربة حية (28 نوفمبر 2026): الخدمة مش منتج —
# "تركيب انترلوك في أبوظبي" مينفعش يبقى "شراء ... أونلاين" ولا
# "في مصر" ولا "Egypt" ولا "buy". كلمات الخدمة: الموضوع نفسه،
# "أفضل"، "سعر"، "شركة"، "بالقرب مني"، "رقم". المنتج (مطعم، ملابس...)
# لسه بياخد صيغ المنتج العادية (سعر/شراء/أونلاين).
# دي اقتراحات مش إحصائيات بحث حقيقية — لازم تتأكد من حجم البحث
# بأداة زي Google Keyword Planner.

# كلمات بتدل إن الموضوع خدمة (مش منتج بيتشري أونلاين).
_SERVICE_WORDS = (
    "تركيب", "صيانة", "مقاولات", "دهانات", "دهان", "نجارة", "حدادة",
    "بناء", "تشطيب", "تشطيبات", "سباكة", "كهرباء", "تنظيف", "تصليح",
    "إصلاح", "اصلاح", "عزل", "تكسير", "ترميم", "سيراميك", "رخام",
    "جبس", "ألمنيوم", "المنيوم", "حديد", "انترلوك", "إنترلوك",
    "صبغ", "صباغة", "ديكور", "تكييف", "مكيفات", "بلاط", "سقالة",
    "خدمة", "خدمات",
)
# مكان مذكور في الموضوع -> خدمة محلية، مش منتج عام.
_LOCATION_WORDS = (
    "أبوظبي", "أبو ظبي", "دبي", "الإمارات", "الامارات", "الشارقة",
    "عجمان", "رأس الخيمة", "الفجيرة", "مصر", "القاهرة", "السعودية",
    "الرياض", "جدة",
)

# صيغ ممنوعة تمامًا في كلمات الخدمة (دفاع في العمق).
_BANNED_IN_SERVICE_KEYWORDS = (
    "مصر", "egypt", "شراء", "أونلاين", "اونلاين", "buy", "online",
    "توصيل", "شحن",
)

_KEYWORD_PATTERNS_PRODUCT = [
    "{topic}",
    "أفضل {topic}",
    "{topic} في مصر",
    "سعر {topic}",
    "شراء {topic}",
    "{topic} أونلاين",
    "تعلم {topic}",
    "{topic} للمبتدئين",
    "{topic} 2026",
    "{topic} Egypt",
    "best {topic}",
    "buy {topic}",
]

_KEYWORD_PATTERNS_SERVICE = [
    "{topic}",
    "أفضل {topic}",
    "سعر {topic}",
    "{topic} 2026",
    "شركة {topic}",
    "أفضل شركة {topic}",
    "{topic} بالقرب مني",
    "رقم {topic}",
    "{topic} للفلل والمنازل",
    "أفضل {topic} للفلل",
]


def is_service_topic(topic):
    """True لو الموضوع خدمة (تركيب/صيانة/مقاولات...) أو خدمة محلية
    بمكان مذكور (أبوظبي/دبي...) — مش منتج بيتشري أونلاين."""
    low = (topic or "").lower()
    return (any(w in low for w in _SERVICE_WORDS)
            or any(w in low for w in _LOCATION_WORDS))


def seo_keywords(topic, lang="ar"):
    """يرجّع كلمات بحث + عنوان مقترح + وصف ميتا لموضوع/منتج.
    الخدمة بتاخد صيغ خدمة بس — من غير "في مصر" ولا "شراء أونلاين"."""
    topic = (topic or "").strip()
    if not topic:
        return None
    service = is_service_topic(topic)
    patterns = (_KEYWORD_PATTERNS_SERVICE if service
                else _KEYWORD_PATTERNS_PRODUCT)
    keywords = []
    for pattern in patterns:
        kw = pattern.format(topic=topic)
        if service and any(b in kw.lower() for b in _BANNED_IN_SERVICE_KEYWORDS):
            continue  # دفاع في العمق: ولا كلمة خدمة ممنوعة تعدّي.
        if kw not in keywords:
            keywords.append(kw)
    return {
        "topic": topic,
        "keywords": keywords,
        "title": f"{topic} | دليل شامل وأفضل الاختيارات 2026",
        "meta": (f"كل اللي محتاج تعرفه عن {topic}: أفضل الاختيارات، "
                 f"الأسعار، ونصائح مهمة قبل ما تشتري أو تبدأ. اقرأ الدليل الكامل."),
    }


def format_seo(result, lang="ar"):
    """ينسّق اقتراحات SEO كنص جاهز."""
    if not result:
        return "مفيش اقتراحات — اكتب مثلًا: كلمات SEO لـ مطعم"
    lines = [f"SEO لـ: {result['topic']}",
             f"العنوان المقترح: {result['title']}",
             f"وصف الميتا: {result['meta']}",
             "الكلمات المقترحة:"]
    for kw in result["keywords"]:
        lines.append(f"  • {kw}")
    lines.append("ملحوظة: دي اقتراحات صيغ بحث — اتأكد من حجم البحث بأداة رسمية قبل الاعتماد عليها.")
    return "\n".join(lines)
