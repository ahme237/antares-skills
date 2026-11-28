# marketing/seo.py — اقتراحات SEO: كلمات بحث + عنوان + وصف ميتا.
# القاعدة بعد تجربتين حيّتين (28 نوفمبر 2026):
# - الخدمة مش منتج: "تركيب انترلوك في أبوظبي" مينفعش يبقى
#   "شراء ... أونلاين" ولا "في مصر" ولا "Egypt" ولا "buy".
# - والأهم: الموضوع اللي فيه كذا خدمة بيتفكك لخدمات، وكل خدمة
#   بتاخد كلماتها هي — مش بنكرر الجملة كلها 6 مرات بصيغ مختلفة.
#   "موقع مقاولات أبوظبي انترلوك ودهانات فلل" -> "تركيب انترلوك في
#   أبوظبي"، "صبغ فلل أبوظبي"، "نجارة أبوظبي"، "حداد أبوظبي"...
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

# (كلمات مفتاحية في النص، عبارة الخدمة زي ما الناس بتدوّر عليها)
_SERVICE_MAP = [
    (("انترلوك", "إنترلوك"), "تركيب انترلوك"),
    (("دهانات", "دهان", "صبغ", "صباغة"), "صبغ فلل"),
    (("نجارة", "نجار"), "نجارة"),
    (("حدادة", "حداد", "حديد"), "حداد"),
    (("ترميم",), "ترميم فلل"),
    (("تكسير",), "تكسير وترميم"),
    (("بناء", "مباني", "مقاولات"), "مقاولات عامة"),
    (("سيراميك",), "تركيب سيراميك"),
    (("رخام",), "تركيب رخام"),
    (("عزل",), "عزل أسطح"),
    (("جبس",), "تركيب جبس بورد"),
    (("سباكة",), "سباكة"),
    (("كهرباء",), "كهرباء"),
    (("تشطيب", "تشطيبات"), "تشطيب فلل"),
    (("باركيه",), "تركيب باركيه"),
    (("بورسلين",), "تركيب بورسلين"),
]

# مناطق أبوظبي الحقيقية (من صفحات المنافسين نفسها).
_ABU_DHABI_AREAS = [
    "مدينة خليفة", "بني ياس", "الشامخة", "مدينة محمد بن زايد",
    "الخالدية", "مصفح", "جزيرة الريم", "جزيرة السعديات",
]

_LOCATION_AREAS = {
    "أبوظبي": _ABU_DHABI_AREAS,
    "أبو ظبي": _ABU_DHABI_AREAS,
}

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


def is_service_topic(topic):
    """True لو الموضوع خدمة (تركيب/صيانة/مقاولات...) أو خدمة محلية
    بمكان مذكور (أبوظبي/دبي...) — مش منتج بيتشري أونلاين."""
    low = (topic or "").lower()
    return (any(w in low for w in _SERVICE_WORDS)
            or any(w in low for w in _LOCATION_WORDS))


def extract_location(topic):
    """المكان المذكور في الموضوع + مناطقه (أبوظبي -> مناطقها)، أو None."""
    text = topic or ""
    for loc, areas in _LOCATION_AREAS.items():
        if loc in text:
            return loc, list(areas)
    for loc in _LOCATION_WORDS:
        if loc in text:
            return loc, []
    return None, []


def extract_services(topic):
    """يفكك الموضوع لخدمات: 'انترلوك ودهانات ونجارة' ->
    ['تركيب انترلوك', 'صبغ فلل', 'نجارة'] — بترتيب الظهور في النص."""
    text = (topic or "")
    found = []
    for keywords, phrase in _SERVICE_MAP:
        if any(k in text for k in keywords) and phrase not in found:
            found.append(phrase)
    return found


def service_keywords(topic):
    """كلمات بحث لكل خدمة على حدة: خدمة + مكان (+ منطقة)، من غير
    تكرار الجملة كلها. بترجّع (كلمات، خدمات، مكان)."""
    topic = (topic or "").strip()
    services = extract_services(topic)
    location, areas = extract_location(topic)
    loc = location or ""
    keywords = []
    for service in services:
        variants = []
        if loc:
            variants.append(f"{service} في {loc}")
            variants.append(f"أفضل {service} في {loc}")
            variants.append(f"أفضل {service} {loc}")
            variants.append(f"شركة {service} في {loc}")
            variants.append(f"سعر {service} في {loc}")
        else:
            variants.append(service)
            variants.append(f"أفضل {service}")
            variants.append(f"سعر {service}")
        # منطقة أو اتنين لكل خدمة — كلمات طويلة منافستها أقل.
        for area in areas[:2]:
            variants.append(f"{service} {area}")
        for kw in variants:
            if kw not in keywords and not any(
                    b in kw.lower() for b in _BANNED_IN_SERVICE_KEYWORDS):
                keywords.append(kw)
    return keywords, services, loc


def seo_keywords(topic, lang="ar"):
    """يرجّع كلمات بحث + عنوان مقترح + وصف ميتا لموضوع/منتج.
    الخدمة بتتفكك لخدماتها، وكل خدمة بتاخد كلماتها هي —
    من غير 'في مصر' ولا 'شراء أونلاين' ولا تكرار الجملة كلها."""
    topic = (topic or "").strip()
    if not topic:
        return None
    service = is_service_topic(topic)
    if service:
        keywords, services, loc = service_keywords(topic)
        if not keywords:  # خدمة بس من غير كلمات مفتاحية معروفة
            keywords = [topic, f"أفضل {topic}", f"سعر {topic}"]
            services = []
        title_topic = services[0] + (f" في {loc}" if loc else "") if services else topic
        return {
            "topic": topic,
            "keywords": keywords,
            "services": services,
            "location": loc,
            "title": f"{title_topic} | أفضل الاختيارات 2026",
            "meta": (f"كل اللي محتاج تعرفه عن {title_topic}: أفضل الاختيارات، "
                     f"الأسعار، ونصائح مهمة قبل ما تبدأ. اقرأ الدليل الكامل."),
        }
    keywords = []
    for pattern in _KEYWORD_PATTERNS_PRODUCT:
        kw = pattern.format(topic=topic)
        if kw not in keywords:
            keywords.append(kw)
    return {
        "topic": topic,
        "keywords": keywords,
        "services": [],
        "location": "",
        "title": f"{topic} | دليل شامل وأفضل الاختيارات 2026",
        "meta": (f"كل اللي محتاج تعرفه عن {topic}: أفضل الاختيارات، "
                 f"الأسعار، ونصائح مهمة قبل ما تشتري أو تبدأ. اقرأ الدليل الكامل."),
    }


def format_seo(result, lang="ar"):
    """ينسّق اقتراحات SEO كنص جاهز — مجمّعة حسب الخدمة لو فيه خدمات."""
    if not result:
        return "مفيش اقتراحات — اكتب مثلًا: كلمات SEO لـ مطعم"
    lines = [f"SEO لـ: {result['topic']}",
             f"العنوان المقترح: {result['title']}",
             f"وصف الميتا: {result['meta']}"]
    services = result.get("services") or []
    if services:
        lines.append("الكلمات المقترحة (لكل خدمة على حدة):")
        for service in services:
            mine = [k for k in result["keywords"] if service in k]
            lines.append(f"  • {service}: " + (", ".join(mine) if mine else "—"))
    else:
        lines.append("الكلمات المقترحة:")
        for kw in result["keywords"]:
            lines.append(f"  • {kw}")
    lines.append("ملحوظة: دي اقتراحات صيغ بحث — اتأكد من حجم البحث بأداة رسمية قبل الاعتماد عليها.")
    return "\n".join(lines)
