# marketing/known_competitors.py — المنافسون الحقيقيون المعروفون في أبوظبي.
# بيانات من بحث ويب حقيقي (28 نوفمبر 2026): زيارة المواقع نفسها.
# مفيش أسعار مخترعة — مفيش أي منافس ناشر أسعاره؛ اللي ظاهر بس خصم فرسان 40%.
# جارفيس بيحلّل من البيانات دي من غير ما يلصق أحمد أي نص، ومن غير زحف.

KNOWN_COMPETITORS = [
    {
        "name": "فرسان الإبداع",
        "site": "forsan-uae.com",
        "phone": "0502603206",
        "services": ["تركيب انترلوك", "صبغ ودهانات", "نجارة", "حدادة مظلات",
                     "تكسير وترميم فلل وحمامات", "قص خرسانة", "عزل أسطح",
                     "تركيب سيراميك ورخام", "جبس بورد"],
        "areas": ["الخالدية", "مدينة خليفة", "بني ياس", "الشامخة",
                  "مدينة محمد بن زايد", "مصفح", "جزيرة الريم", "جزيرة السعديات"],
        "offers": ["خصم 40% على كل خدمة تقريبًا"],
        "positioning": "منافسة بالسعر — بيركز على الخصومات والرخص",
        "pattern": "كل صفحة = خدمة + 'في أبوظبي' + التليفون + 'خصم 40%'",
        "keywords": ["تركيب انترلوك في أبوظبي", "شركة صبغ في أبوظبي",
                     "نجارة أبوظبي", "حداد أبوظبي",
                     "تكسير وترميم فلل في أبوظبي", "أفضل شركة صيانة عامة بأبوظبي"],
        "gaps": ["مفيش ضمان مذكور — دي فرصة: قدّم ضمان واضح",
                 "مفيش آراء عملاء ظاهرة — دي فرصة: انشر تقييمات حقيقية"],
    },
    {
        "name": "النجم الأول",
        "site": "alnajmalawlmaintenance.com",
        "phone": "0565405680",
        "services": ["جبس بورد", "سباكة", "باركيه", "سيراميك", "صبغ",
                     "عزل", "كهرباء", "نجارة", "بورسلين", "تكسير وترميم حمامات"],
        "areas": ["الشارقة", "عجمان", "دبي"],
        "offers": [],
        "positioning": "تموضع بالريادة — بيدّعي إنه الأول، بس بلا صفحة أبوظبي",
        "pattern": "خدمة + الإمارة + التليفون في العنوان",
        "keywords": ["شركة تركيب بورسلين في الشارقة",
                     "تكسير وترميم حمامات في الرميلة بعجمان",
                     "أفضل شركة تركيب بورسلين في دبي"],
        "gaps": ["ملوش أي صفحة لأبوظبي أصلًا — دي أكبر ثغرة: اظهر مكانه في أبوظبي",
                 "مفيش عنده انترلوك ولا حدادة ولا مباني — قدّمها أنت",
                 "مفيش خصم ولا أسعار ظاهرة"],
    },
    {
        "name": "رمز الهدى",
        "site": "",
        "phone": "+971503319037",
        "services": ["أعمال البناء والتشطيب"],
        "areas": ["مصفح", "بني ياس"],
        "offers": [],
        "positioning": "غايب من الإنترنت — مجرد إدراج على خريطة",
        "pattern": "لا موقع ولا واتساب ولا مراجعات",
        "keywords": [],
        "gaps": ["ملوش موقع أصلًا — دي فرصة: موقعك يظهر مكانه في 'الهدى للمقاولات أبوظبي'",
                 "صفر مراجعات — انشر تقييماتك من أول يوم"],
    },
    {
        "name": "ستارز",
        "site": "starscollc.com",
        "phone": "+97126225040",
        "services": ["تصميم وبناء", "إنشاء جديد", "ترميم", "MEP",
                     "صيانة مرافق", "إصلاح خرسانة"],
        "areas": ["أبوظبي", "العين", "الظفرة"],
        "offers": [],
        "positioning": "تموضع فاخر بالثقة — فئة أولى من 1992، ISO، عملاء حكوميون",
        "pattern": "شهادات ورخصة وعملاء كبار، بلا خصومات",
        "keywords": ["مقاول فئة أولى أبوظبي", "شركة مقاولات أبوظبي 1992"],
        "gaps": ["مفيش عنده انترلوك ولا نجارة ولا حدادة — مش منافس مباشر في شغل الفلل"],
    },
]

# أي نص فيه الكلمات دي يبقى عن سوق أبوظبي للمقاولات — وهنا نستخدم المعرفة دي.
_ABU_DHABI_CONTRACTING = ("أبوظبي", "أبو ظبي", "مقاولات", "انترلوك",
                          "إنترلوك", "دهانات", "ترميم فلل", "فلل")


def is_abu_dhabi_contracting(text):
    """True لو النص عن مقاولات/خدمات فلل في أبوظبي."""
    low = (text or "").lower()
    return ("أبوظبي" in low or "أبو ظبي" in low) and any(
        k in low for k in ("مقاولات", "انترلوك", "إنترلوك", "دهانات",
                          "صبغ", "نجارة", "حدادة", "ترميم", "فلل", "فيلا"))


def known_competitors():
    """قائمة المنافسين المعروفين (نسخة — عشان مفيش حد يعدّل الأصل)."""
    return [dict(c, services=list(c["services"]), areas=list(c["areas"]),
                 offers=list(c["offers"]), keywords=list(c["keywords"]),
                 gaps=list(c["gaps"])) for c in KNOWN_COMPETITORS]


def find_known_competitor(text):
    """يرجّع بيانات منافس معروف لو اسمه مذكور في النص، أو None."""
    low = (text or "").strip()
    if not low:
        return None
    for comp in KNOWN_COMPETITORS:
        if comp["name"] in low or (comp["site"] and comp["site"] in low):
            return comp
    # "الهدى" لوحدها = رمز الهدى (الهدى التانية في مصر — مش أبوظبي).
    if "الهدى" in low or "الهدي" in low:
        return KNOWN_COMPETITORS[2]
    return None


def known_competitor_text(comp):
    """نص عام عن المنافس — يصلح لتحليل competitors.analyze_competitor."""
    parts = [comp["name"], comp["positioning"]]
    parts.extend(comp["services"])
    parts.extend(comp["offers"])
    parts.extend(comp["keywords"])
    return " ".join(parts)


def known_competitors_summary():
    """ملخص قصير بالمنافسين المعروفين — للباحث في الفريق ولخطة المنافسة."""
    lines = ["المنافسون المعروفون في أبوظبي (بحث حقيقي 28 نوفمبر 2026):"]
    for comp in KNOWN_COMPETITORS:
        site = comp["site"] or "بلا موقع"
        lines.append(
            f"  • {comp['name']} ({site}، {comp['phone']}): "
            f"{', '.join(comp['services'][:4])}. {comp['positioning']}.")
    lines.append("الثغرة الأكبر: النجم الأول ملوش صفحة أبوظبي، ورمز الهدى ملوش موقع أصلًا.")
    return "\n".join(lines)


def known_analysis(name):
    """تحليل جاهز لمنافس معروف — بنفس شكل analyze_competitor."""
    comp = find_known_competitor(name)
    if comp is None:
        return None
    return {
        "name": comp["name"],
        "positioning": comp["positioning"],
        "offers": list(comp["offers"]),
        "keywords": list(comp["keywords"]),
        "gaps": list(comp["gaps"]),
    }
