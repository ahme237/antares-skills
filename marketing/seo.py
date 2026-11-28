# marketing/seo.py — اقتراحات SEO: كلمات بحث + عنوان + وصف ميتا.
# الكلمات بتتولد من الموضوع نفسه بصيغ بحث حقيقية بيستخدمها الناس
# (أفضل/سعر/شراء/تعلم/في مصر...) — مش إحصائيات بحث حقيقية، دي
# اقتراحات لازم تتأكد من حجم البحث بأداة زي Google Keyword Planner.

_KEYWORD_PATTERNS = [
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


def seo_keywords(topic, lang="ar"):
    """يرجّع كلمات بحث + عنوان مقترح + وصف ميتا لموضوع/منتج."""
    topic = (topic or "").strip()
    if not topic:
        return None
    keywords = []
    for pattern in _KEYWORD_PATTERNS:
        kw = pattern.format(topic=topic)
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
