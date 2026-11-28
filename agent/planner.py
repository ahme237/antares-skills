# agent/planner.py — مخطط المهام: بيقسّم أي مهمة لخطوات واضحة
# (الهدف -> خطوات -> الوكيل المسؤول عن كل خطوة -> الأداة).
# التقسيم قواعد: نوع المهمة بيتحدد من كلمات مفتاحية عربي/إنجليزي،
# وكل نوع ليه تمثيل خطوات جاهز. الخطة بتتعرض على أحمد الأول،
# والتنفيذ بيستنى "نفّذ الخطة" — مفيش تنفيذ من غير موافقة.

# (نوع المهمة، كلمات مفتاحية، الوكلاء، الخطوات)
# كل خطوة: (عنوان الخطوة، الوكيل، الأداة)
_TASK_TYPES = [
    ("marketing",
     ("حملة", "إعلان", "تسويق", "بوست", "سوشيال", "seo", "سيو", "ايميل",
      "marketing", "campaign", "ad", "advertis", "social", "email"),
     ["researcher", "marketer", "marketer", "reviewer"],
     [("افهم المنتج والجمهور", "researcher", "knowledge/marketing"),
      ("خطّط الحملة: جمهور/قنوات/رسالة/ميزانية", "marketer", "marketing/campaign"),
      ("اكتب الإعلان والبوستات", "marketer", "marketing/copy + marketing/social"),
      ("راجع الحملة مقابل الهدف", "reviewer", "agent/team review")]),
    ("code",
     ("كود", "دالة", "برنامج", "بايثون", "صلّح", "شغّل ملف", "function",
      "code", "python", "debug", "program"),
     ["researcher", "coder", "coder", "reviewer"],
     [("افهم المطلوب من المعرفة", "researcher", "knowledge"),
      ("اكتب/اشرح/صلّح الكود", "coder", "coder/"),
      ("اختبر الكود", "coder", "coder/debug + pytest"),
      ("راجع النتيجة مقابل المطلوب", "reviewer", "agent/team review")]),
    ("site",
     ("موقع", "صفحة ويب", "site", "website", "webpage"),
     ["researcher", "coder", "writer", "reviewer"],
     [("افهم فكرة الموقع", "researcher", "knowledge"),
      ("ابنِ هيكل الموقع", "coder", "webdev"),
      ("اكتب محتوى الصفحات", "writer", "marketing/copy"),
      ("راجع الموقع قبل التسليم", "reviewer", "agent/team review")]),
    ("learn",
     ("اشرح", "شرح", "اتعلم", "علمني", "يعني ايه", "ما هو", "ما هي",
      "explain", "learn", "teach", "what is"),
     ["researcher", "writer", "reviewer"],
     [("دوّر في المعرفة عن الموضوع", "researcher", "knowledge"),
      ("اشرح خطوة بخطوة بالعربي", "writer", "knowledge/lecturer"),
      ("تأكد إن الشرح كامل ومفهوم", "reviewer", "agent/team review")]),
    ("security",
     ("أمن", "اختراق", "ثغرة", "فدية", "حماية", "فحص أمان", "security",
      "pentest", "vulnerability", "ransomware"),
     ["researcher", "coder", "writer", "reviewer"],
     [("دوّر في معرفة الأمن السيبراني", "researcher", "knowledge/cyber"),
      ("افحص الكود/النظام دفاعيًا", "coder", "coder/scan"),
      ("اكتب تقرير الإصلاح بالعربي", "writer", "knowledge/cyber"),
      ("راجع التقرير قبل التسليم", "reviewer", "agent/team review")]),
    ("media",
     ("صورة", "فيديو", "اوصف", "لخّص", "image", "video", "describe",
      "summarize"),
     ["researcher", "writer", "reviewer"],
     [("جهّز الملف للتحليل", "researcher", "media/"),
      ("اوصف/لخّص الوسائط بالعربي", "writer", "media/image + media/video"),
      ("تأكد إن الوصف مطابق للملف", "reviewer", "agent/team review")]),
]

_GENERAL_STEPS = [
    ("افهم المطلوب من المعرفة", "researcher", "knowledge"),
    ("نفّذ المطلوب خطوة بخطوة", "writer", "agent/team"),
    ("راجع النتيجة مقابل الهدف", "reviewer", "agent/team review"),
]


def detect_task_type(goal):
    """يحدد نوع المهمة من كلماتها — لو مفيش نوع معروف، 'general'."""
    low = (goal or "").lower()
    for task_type, keywords, _agents, _steps in _TASK_TYPES:
        if any(k in low for k in keywords):
            return task_type
    return "general"


def plan_task(goal, lang="ar"):
    """يقسّم الهدف لخطة: نوع + خطوات مرقمة + الوكلاء. مفيش تنفيذ هنا —
    الخطة بتتعرض الأول، والتنفيذ بأمر منفصل ('نفّذ الخطة')."""
    goal = (goal or "").strip()
    task_type = detect_task_type(goal)
    if task_type == "general":
        raw_steps = _GENERAL_STEPS
        agents = ["researcher", "writer", "reviewer"]
    else:
        for t, _kw, agents, raw_steps in _TASK_TYPES:
            if t == task_type:
                break
    steps = [
        {"n": i + 1, "title": title, "agent": agent, "tool": tool}
        for i, (title, agent, tool) in enumerate(raw_steps)
    ]
    return {
        "goal": goal,
        "type": task_type,
        "agents": agents,
        "steps": steps,
    }


def format_plan(plan, lang="ar"):
    """ينسّق الخطة كنص عربي جاهز للعرض على أحمد قبل التنفيذ."""
    if not plan:
        return "مفيش خطة — اكتب مثلًا: خطط لـ حملة تسويقية لمطعم"
    lines = [f"خطة: {plan['goal']}",
             f"النوع: {plan['type']} — الفريق: {', '.join(plan['agents'])}",
             "الخطوات:"]
    for step in plan["steps"]:
        lines.append(f"  {step['n']}. [{step['agent']}] {step['title']} ({step['tool']})")
    lines.append("للتنفيذ اكتب: نفّذ الخطة")
    return "\n".join(lines)


def plan_summary(plan, lang="ar"):
    """ملخص قصير للخطة (للوضع الصوتي — أقل من 200 حرف)."""
    if not plan:
        return "مفيش خطة."
    return (f"خطتي لـ {plan['goal']}: {len(plan['steps'])} خطوات، "
            f"الفريق: {', '.join(plan['agents'])}. قول: نفّذ الخطة.")
