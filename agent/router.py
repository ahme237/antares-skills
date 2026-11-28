# agent/router.py — موجّه الطلبات + صانع القرار (decider):
# بيحدد أنهي وكيل (أو وكلاء) ينفذ طلب أحمد، من الكلمات المفتاحية +
# مصنّف النوايا (الشبكة العصبية). وdecide() بتقرر كمان: المهمة دي
# محتاجة (أ) إجابة سريعة، (ب) وكيل واحد، (ج) فريق كامل، ولا (د)
# الموديل اللغوي الاختياري — وبتسأل أسئلة توضيحية لما معلومات
# ناقصة (ميزانية؟ جمهور؟ هدف؟ موعد؟) بدل ما تخمن.
# لو مفيش وكيل مناسب، بيرجّع "unknown" بصراحة بدل ما يخمن وكيل غلط.

# (الوكيل، كلمات مفتاحية عربي/إنجليزي)
_AGENT_KEYWORDS = {
    "marketer": ("حملة", "إعلان", "تسويق", "بوست", "سوشيال", "seo", "سيو",
                 "ايميل", "خصم", "عرض", "marketing", "campaign", "ad",
                 "advertis", "social", "email", "discount", "offer"),
    "coder": ("كود", "دالة", "برنامج", "بايثون", "صلّح", "شغّل ملف", "موقع",
              "function", "code", "python", "debug", "program", "site",
              "website"),
    "lecturer": ("محاضر", "فدية", "هندسة عكسية", "برمجيات خبيثة", "اختراق",
                 "ransomware", "reverse engineering", "malware", "pentest"),
    "researcher": ("اشرح", "شرح", "اتعلم", "يعني ايه", "ما هو", "ما هي",
                   "إيه", "explain", "learn", "teach", "what is", "what are"),
    "writer": ("اكتب مقال", "اكتب نص", "اكتب قصة", "اكتب رسالة",
              "write an article", "write a story", "write a message"),
    "media": ("صورة", "فيديو", "اوصف", "لخّص", "image", "video",
             "describe", "summarize"),
}

# نية الشبكة العصبية -> الوكيل المناسب.
_INTENT_TO_AGENT = {
    "answer_question": "researcher",
    "new_site": "coder",
    "list_sites": "coder",
    "open_youtube": "device",
    "open_chrome": "device",
    "open_blog": "device",
    "open_google": "device",
    "tell_time": "device",
    "tell_date": "device",
    "volume_up": "device",
    "screenshot": "device",
}

AGENT_DESCRIPTIONS = {
    "marketer": "وكيل التسويق — حملات وإعلانات وسوشيال وSEO وإيميل",
    "coder": "وكيل البرمجة — شرح وتصحيح وتوليد وفحص كود",
    "lecturer": "وكيل المحاضر — شرح تعليمي للأمن السيبراني",
    "researcher": "وكيل الباحث — بيدوّر في المعرفة المحفوظة",
    "writer": "وكيل الكاتب — بيكتب نصوص ومقالات ورسائل",
    "media": "وكيل الوسائط — وصف صور وتلخيص فيديو",
    "device": "أوامر الجهاز — فتح وتشغيل من commands.py",
}


# ---------- صانع القرار (decider) ----------
# أسئلة توضيحية حسب نوع المهمة — بتتسأل لما المعلومة ناقصة، بدل التخمين.
# كل سؤال: (المفتاح، نص السؤال، كلمات بتدل إن المعلومة موجودة أصلًا)
_MISSING_INFO_QUESTIONS = [
    ("budget", "الميزانية قد إيه؟ (بالجنيه، أو قول: مفيش ميزانية محددة)",
     ("ميزانية", "جنيه", "دولار", "budget", "مبلغ")),
    ("audience", "الجمهور المستهدف مين؟ (شباب؟ عائلات؟ طلبة؟ مبرمجين؟)",
     ("جمهور", "شباب", "عائلات", "طلبة", "مبرمجين", "موظفين", "audience")),
    ("goal", "الهدف من المهمة دي إيه؟ (مبيعات؟ وعي بالعلامة؟ تعلّم؟)",
     ("هدف", "عايز أوصل", "مبيعات", "وعي", "تعلّم", "goal")),
    ("deadline", "الموعد النهائي إمتى؟ (أسبوع؟ شهر؟ تاريخ معين؟)",
     ("إمتى", "موعد", "أسبوع", "شهر", "تاريخ", "deadline", "قبل")),
]

# مهام الفريق الكامل (متعددة الخطوات) مقابل وكيل واحد.
_TEAM_TRIGGERS = ("حملة", "خطط", "خطة كاملة", "اعمل موقع", "موقع كامل",
                  "مشروع", "campaign", "full plan", "plan a", "project")
_QUICK_TRIGGERS = ("الساعة", "التاريخ", "ايه", "إيه", "ما هو", "ما هي",
                   "who", "what time", "what is the date")


def missing_info_questions(text, task_type=None):
    """أسئلة توضيحية للمعلومات الناقصة في المهمة.
    حملة/تسويق من غير ميزانية -> اسأل عن الميزانية، وهكذا.
    لو المهمة سؤال سريع، مفيش أسئلة أصلًا."""
    low = (text or "").lower()
    if any(t in low for t in _QUICK_TRIGGERS) and "حملة" not in low:
        return []
    questions = []
    # الميزانية والجمهور والهدف: بيتسألوا في الحملات والمشاريع الكبيرة بس،
    # مش في طلب صغير زي "اكتب إعلان" — عشان منزعجش أحمد بأسئلة ملهاش لازمة.
    is_campaign = "حملة" in low or "campaign" in low
    is_big = is_campaign or task_type == "site" or any(t in low for t in _TEAM_TRIGGERS)
    for key, question, present_words in _MISSING_INFO_QUESTIONS:
        if key in ("budget", "audience", "goal") and is_big:
            if not any(w in low for w in present_words):
                questions.append((key, question))
        elif key == "deadline" and is_big:
            if not any(w in low for w in present_words):
                questions.append((key, question))
    return questions


def decide(text, lang="ar"):
    """صانع القرار: المهمة دي محتاجة إيه؟
    - "quick": إجابة سريعة واحدة من المعرفة (سؤال عن وقت/تعريف).
    - "single": وكيل واحد (إعلان واحد، شرح كود، وصف صورة...).
    - "team": فريق كامل (حملة كاملة، موقع كامل، مشروع).
    - "llm": الموديل اللغوي الاختياري — بس لو متفعل (JARVIS_LLM_ENABLED=1)،
      ولو مش متفعل بيرجع "team"/"single" مع ملحوظة إن الـ LLM مطفي.
    بيرجّع كمان أسئلة توضيحية للمعلومات الناقصة — من غير تخمين."""
    import os
    text = (text or "").strip()
    low = text.lower()
    routed = route(text, lang=lang)
    agent = routed["agent"]
    # نوع المهمة من المخطط (من غير استيراد دائري — استيراد محلي).
    try:
        from agent.planner import detect_task_type
        task_type = detect_task_type(text)
    except Exception:  # noqa: BLE001
        task_type = "general"
    questions = missing_info_questions(text, task_type)
    # سؤال سريع: وقت/تاريخ/تعريف قصير، من غير كلمات مهام كبيرة.
    if (any(t in low for t in _QUICK_TRIGGERS)
            and not any(t in low for t in _TEAM_TRIGGERS)
            and task_type not in ("marketing", "code", "site")):
        return {"mode": "quick", "agent": agent, "agents": [agent] if agent != "unknown" else [],
                "task_type": task_type, "questions": [],
                "reason": "سؤال سريع — إجابة واحدة من المعرفة تكفي."}
    # فريق كامل: حملة/مشروع/موقع كامل/خطة — مش أي مهمة تسويق.
    # "اكتب إعلان" وكيل واحد (مسوّق)، لكن "اعمل حملة كاملة" فريق.
    if any(t in low for t in _TEAM_TRIGGERS) or task_type == "site":
        return {"mode": "team", "agent": agent, "agents": routed["agents"],
                "task_type": task_type, "questions": questions,
                "reason": "مهمة متعددة الخطوات — محتاجة الفريق كله (مخطط + منفذين + مراجع)."}
    # سؤال مفتوح مش في المعرفة ومفيش وكيل واضح -> الموديل الاختياري
    # (بس لو متفعل؛ لو مطفي، بيرجع وكيل واحد مع ملحوظة).
    if agent == "unknown":
        if os.environ.get("JARVIS_LLM_ENABLED") == "1":
            return {"mode": "llm", "agent": "llm", "agents": ["llm"],
                    "task_type": task_type, "questions": questions,
                    "reason": "سؤال مفتوح من غير وكيل واضح — الموديل اللغوي الاختياري متفعل."}
        return {"mode": "single", "agent": "researcher", "agents": ["researcher"],
                "task_type": task_type, "questions": questions,
                "reason": "مفيش وكيل واضح — الباحث يدوّر في المعرفة المحفوظة (الموديل اللغوي مطفي افتراضيًا)."}
    # وكيل واحد.
    return {"mode": "single", "agent": agent, "agents": routed["agents"],
            "task_type": task_type, "questions": questions,
            "reason": f"مهمة وكيل واحد: {AGENT_DESCRIPTIONS.get(agent, agent)}."}


def route(text, lang=None):
    """يرجّع الوكيل المناسب للطلب: {"agent", "agents", "reason", "confidence"}.
    "unknown" يعني: مفيش وكيل يعرف يعمل دي — مع اقتراح واضح."""
    text = (text or "").strip()
    low = text.lower()
    scores = {}
    for agent, keywords in _AGENT_KEYWORDS.items():
        matched = [k for k in keywords if k in low]
        # كلمة جوّه كلمة تانية ("شرح" جوّه "اشرح") بتتعد مرة واحدة بس —
        # عشان التداخل ميزوّر النتيجة.
        matched = [k for k in matched
                   if not any(k != other and k in other for other in matched)]
        if matched:
            scores[agent] = len(matched)
    # مصنّف النوايا بيتدخل بس لما مفيش أي كلمة مفتاحية مطابقة —
    # الكلمات الصريحة أولًا (عشان "اشرح الكود" تروح للمبرمج مش للباحث،
    # حتى لو الشبكة خمّنت إنها سؤال عادي).
    if not scores:
        try:
            from neural_net.model import predict_intent
            intent, conf = predict_intent(text)
            if intent and conf >= 0.6:
                agent = _INTENT_TO_AGENT.get(intent)
                if agent:
                    scores[agent] = 1
        except Exception:  # noqa: BLE001 - الشبكة مش لازم توقّع التوجيه
            pass
    if not scores:
        return {
            "agent": "unknown",
            "agents": [],
            "reason": "مش عارف أعمل دي — جرّب: خطط لـ ... أو اكتب الأمر كامل.",
            "confidence": "low",
        }
    best = max(scores, key=lambda a: scores[a])
    ordered = sorted(scores, key=lambda a: -scores[a])
    return {
        "agent": best,
        "agents": ordered,
        "reason": AGENT_DESCRIPTIONS.get(best, best),
        "confidence": "high" if scores[best] >= 2 else "medium",
    }
