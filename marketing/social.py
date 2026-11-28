# marketing/social.py — بوستات سوشيال ميديا حسب المنصة.
# كل منصة ليها أسلوبها: فيسبوك أطول، إنستجرام بصري وهاشتاجات كتير،
# تيك توك قصير وحماسي، واتساب مباشر وشخصي ومن غير هاشتاجات.
# الهاشتاجات من كلمات الموضوع نفسه + هاشتاجات عامة — مش نسخ من حد.

_PLATFORMS = {
    "facebook": {
        "label": "فيسبوك",
        "template": ("{topic} — تعرف إن فيه حاجة جديدة تستاهل تجربتها؟\n"
                     "{hook}\n"
                     "قولنا رأيك في التعليقات، ومتنساش تعمل لايك وشير لو عجبك البوست!"),
        "hook": "جربها بنفسك وقولنا تجربتك — إحنا بنسمعك.",
        "hashtags": 3,
    },
    "instagram": {
        "label": "إنستجرام",
        "template": ("{topic}\n"
                     "{hook}\n"
                     "تابعنا عشان يوصلك كل جديد!"),
        "hook": "جديد، مختلف، ويستاهل التجربة.",
        "hashtags": 6,
    },
    "tiktok": {
        "label": "تيك توك",
        "template": ("{topic}؟! شوف ده!\n"
                     "{hook}\n"
                     "تابعنا للجزء التاني!"),
        "hook": "هتتفاجئ من النتيجة.",
        "hashtags": 5,
    },
    "whatsapp": {
        "label": "واتساب",
        "template": ("أهلًا! عندنا جديد عن {topic}.\n"
                     "{hook}\n"
                     "ابعت لنا لو عايز تعرف التفاصيل."),
        "hook": "اسأل عن التفاصيل وهنرد عليك على طول.",
        "hashtags": 0,
    },
}

_GENERIC_HASHTAGS = ["تسويق", "عروض", "مصر", "جديد"]

# أسماء المنصات بالعربي/الإنجليزي -> المفتاح.
PLATFORM_ALIASES = {
    "فيسبوك": "facebook", "فيس": "facebook", "facebook": "facebook",
    "انستجرام": "instagram", "إنستجرام": "instagram", "انستا": "instagram",
    "instagram": "instagram",
    "تيك توك": "tiktok", "تك توك": "tiktok", "tiktok": "tiktok",
    "واتساب": "whatsapp", "واتس": "whatsapp", "whatsapp": "whatsapp",
}


def resolve_platform(text):
    """يطلع المنصة من نص الأمر — الافتراضي فيسبوك."""
    low = (text or "").lower()
    for alias, key in PLATFORM_ALIASES.items():
        if alias in low:
            return key
    return "facebook"


def _hashtags_for(topic, count):
    """هاشتاجات من كلمات الموضوع (الكلمات الطويلة بس) + عامة، من غير تكرار."""
    words = [w for w in (topic or "").replace(",", " ").split()
             if len(w.strip("؟?!.،")) > 2]
    tags = []
    for w in words:
        tag = "#" + w.strip("؟?!.،")
        if tag not in tags:
            tags.append(tag)
    for g in _GENERIC_HASHTAGS:
        if len(tags) >= count:
            break
        tag = "#" + g
        if tag not in tags:
            tags.append(tag)
    return tags[:count]


def social_post(topic, platform="facebook", lang="ar"):
    """يرجّع بوست جاهز لمنصة معينة: نص + هاشتاجات."""
    topic = (topic or "").strip()
    if not topic:
        return None
    platform = PLATFORM_ALIASES.get((platform or "").lower(), platform)
    if platform not in _PLATFORMS:
        platform = "facebook"
    tpl = _PLATFORMS[platform]
    text = tpl["template"].format(topic=topic, hook=tpl["hook"])
    hashtags = _hashtags_for(topic, tpl["hashtags"])
    if hashtags:
        text = text + "\n" + " ".join(hashtags)
    return {
        "topic": topic,
        "platform": platform,
        "label": tpl["label"],
        "text": text,
        "hashtags": hashtags,
    }


def format_post(post, lang="ar"):
    """ينسّق البوست كنص جاهز للنسخ والنشر."""
    if not post:
        return "مفيش بوست — اكتب مثلًا: بوست فيسبوك عن مطعم"
    return f"بوست {post['label']} عن {post['topic']}:\n{post['text']}"
