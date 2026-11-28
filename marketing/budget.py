# marketing/budget.py — مخطط الميزانية التسويقية: ابدأ صغير،
# وقيس، وكبّر اللي شغال — وأعد استثمار الأرباح.
# القاعدة: الميزانية بتبدأ منخفضة (500 افتراضيًا)، والكلمات
# اللي منافستها قليلة بتاخد نصيب أكبر، والأرباح بترجع للميزانية
# بنسبة إعادة استثمار (لحد 100%) لحد ما الهدف يتحقق.
# العملة بتتحدد من نص المهمة: الإمارات/أبوظبي/دبي -> درهم (AED)،
# مصر -> جنيه، غير كده الافتراضي جنيه — ومفيش جنيه أبدًا لمهمة إماراتية.
# دي خطة على الورق — مفيش أي إنفاق أو تحويل فلوس بيحصل هنا.

STARTING_BUDGET = 500
STARTING_BUDGET_EGP = STARTING_BUDGET  # اسم قديم — للتوافق.
MAX_MONTHS = 12

_CURRENCIES = [
    (("أبوظبي", "أبو ظبي", "دبي", "الإمارات", "الامارات", "الشارقة",
      "عجمان", "درهم", "aed", "abu dhabi", "dubai", "uae"),
     "AED", "درهم"),
    (("السعودية", "الرياض", "جدة", "ريال", "sar", "saudi"),
     "SAR", "ريال"),
    (("دولار", "usd", "dollar"), "USD", "دولار"),
    (("مصر", "القاهرة", "جنيه", "egp", "egypt"), "EGP", "جنيه"),
]


def detect_currency(text):
    """(كود العملة، اسمها بالعربي) من نص المهمة.
    أبوظبي/الإمارات -> درهم. غير مذكور -> جنيه (الافتراضي)."""
    low = (text or "").lower()
    for keywords, code, label in _CURRENCIES:
        if any(k in low for k in keywords):
            return code, label
    return "EGP", "جنيه"

# كلمات منافستها عالية عادةً (قصيرة وعامة) — درجة المنافسة 1-10.
_HIGH_COMPETITION = {"مطعم", "ملابس", "موبايل", "عقارات", "سيارات",
                     "أكل", "كورس", "restaurant", "fashion", "mobile"}


def competition_score(keyword):
    """درجة منافسة بسيطة (1 قليلة — 10 عالية) من شكل الكلمة:
    كلمة واحدة عامة = منافسة عالية، كلمة طويلة محددة = منافسة قليلة."""
    kw = (keyword or "").strip()
    words = kw.split()
    if len(words) >= 3:
        return 3
    if len(words) == 2:
        return 5
    if kw.lower() in _HIGH_COMPETITION:
        return 9
    return 7


def plan_budget(product, keywords=None, starting_budget=None,
                monthly_profit=0, reinvest_pct=100, target_budget=None,
                currency=None, lang="ar"):
    """يرجّع خطة ميزانية كاملة:
    - starting_budget: لو مش متحدد، 500 (ابدأ صغير).
    - currency: كود العملة ("AED"/"EGP"...) — لو مش متحدد،
      بتتكشف من نص المنتج (أبوظبي -> درهم).
    - keywords: كلمات للمنافسة عليها (من تحليل المنافسين + SEO) —
      بتتوزع عليها الميزانية عكسيًا مع درجة المنافسة.
    - reinvest_pct: نسبة الأرباح اللي بترجع للميزانية (لحد 100%).
    - target_budget: الهدف — لما الميزانية توصله، بنوقف التكبير."""
    product = (product or "").strip()
    if not product:
        return None
    starting = starting_budget if starting_budget else STARTING_BUDGET
    code, label = (currency, None) if currency else (None, None)
    if currency:
        code, label = currency, {"AED": "درهم", "EGP": "جنيه",
                                 "SAR": "ريال", "USD": "دولار"}.get(currency, currency)
    else:
        code, label = detect_currency(product)
    keywords = list(keywords or [])
    scored = [{"keyword": k, "competition": competition_score(k)}
              for k in keywords]
    # التوزيع: المنافسة القليلة بتاخد نصيب أكبر (الوزن = 11 - الدرجة).
    total_weight = sum(11 - s["competition"] for s in scored) or 1
    allocation = []
    for s in scored:
        pct = round((11 - s["competition"]) / total_weight * 100)
        allocation.append({"keyword": s["keyword"],
                           "competition": s["competition"],
                           "percent": pct,
                           "amount": round(starting * pct / 100)})
    # خطة إعادة الاستثمار: كل شهر الربح بيرجع للميزانية بالنسبة المطلوبة.
    reinvest_pct = max(0, min(100, reinvest_pct))
    months = []
    budget = starting
    month = 0
    while month < MAX_MONTHS:
        month += 1
        reinvested = round(monthly_profit * reinvest_pct / 100)
        budget = budget + reinvested
        months.append({"month": month, "budget": budget,
                       "reinvested": reinvested})
        if target_budget and budget >= target_budget:
            break
        if monthly_profit <= 0:
            break
    return {
        "product": product,
        "starting_budget": starting,
        "currency": code,
        "currency_label": label,
        "keywords": scored,
        "allocation": allocation,
        "reinvest_pct": reinvest_pct,
        "monthly_profit": monthly_profit,
        "target_budget": target_budget,
        "months": months,
        "reached_target": bool(target_budget and budget >= target_budget),
    }


def format_budget(plan, lang="ar"):
    """ينسّق خطة الميزانية كنص عربي جاهز."""
    if not plan:
        return "مفيش خطة ميزانية — اكتب مثلًا: خطط منافسة لـ موقع مول"
    cur = plan.get("currency_label", "جنيه")
    lines = [f"خطة ميزانية: {plan['product']}",
             f"البداية منخفضة: {plan['starting_budget']} {cur} (ابدأ صغير، وقيس، وكبّر اللي شغال)."]
    if plan["allocation"]:
        lines.append("توزيع الميزانية على الكلمات (المنافسة القليلة بتاخد أكتر):")
        for a in plan["allocation"]:
            lines.append(f"  • {a['keyword']}: منافسة {a['competition']}/10 — "
                         f"{a['percent']}% ({a['amount']} {cur})")
    else:
        lines.append("مفيش كلمات محددة — حدد الكلمات من تحليل المنافسين + SEO الأول.")
    lines.append(f"إعادة الاستثمار: {plan['reinvest_pct']}% من الأرباح بترجع للميزانية كل شهر.")
    if plan["months"]:
        lines.append("الخطة الشهرية:")
        for m in plan["months"]:
            lines.append(f"  • الشهر {m['month']}: الميزانية {m['budget']} {cur} "
                         f"(أُضيف {m['reinvested']} من الأرباح)")
        if plan["reached_target"]:
            lines.append(f"الهدف اتحقق: الميزانية وصلت {plan['target_budget']} {cur}.")
        elif plan["monthly_profit"] <= 0:
            lines.append("مفيش أرباح شهرية محددة — حدد الربح الشهري عشان خطة إعادة الاستثمار تشتغل.")
    lines.append("ملحوظة: دي خطة على الورق — مفيش أي إنفاق بيحصل من جارفيس.")
    return "\n".join(lines)
