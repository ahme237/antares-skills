# webdev.py — باني مواقع صغير (v2)
# بصراحة: ده مش "بيطوّر مواقع لوحده" زي مطوّر محترف.
# هو بيعمل هيكل موقع صغير جاهز (HTML + CSS + JS) بالعربي والإنجليزي،
# وأحمد يعدّل عليه بعد كده. ده خطوة أولى بس.
#
# v2 — الجديد عن v1:
#   - SEO في كل صفحة: meta description (بحد أقصى 160 حرف)، وmeta keywords
#     لما تتكتب، وOpen Graph (og:title / og:description / og:type)،
#     ولينك favicon.
#   - favicon.svg بيتولد في كل موقع (أول حرف من اسم الموقع).
#   - عنصر <nav> حقيقي في كل صفحة، و<h1> + <h2>، و<footer> باسم الموقع.
#   - 3 قوالب: "basic" (القديم + SEO)، و"blog"، و"landing".
#   - sitemap.xml وrobots.txt في كل موقع (بما فيه مواقع الخدمات).
#   - CSS v2: متجاوب (responsive)، حاوية في النص، nav متنسق،
#     وموبايل-فريندلي — والزرار الأخضر زي ما هو.
#   - كل ده متوافق رجعيًا: توقيع create_site وcreate_service_site
#     القديم زي ما هو، والإضافات kwargs اختيارية في الآخر بس.
#   - اللي لسه متعملش بصراحة: مفيش رفع/نشر تلقائي، ومفيش صور حقيقية،
#     والـ sitemap بيستخدم أسماء الملفات (مفيش دومين معروف لسه).

import html
import os
import re

try:
    from commands import say as _say  # في وضع الصوت، رسايل البناء بتتقال بصوت
except Exception:  # noqa: BLE001 - لو commands مش متاح، الطباعة العادية
    _say = print

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sites")

MAX_DESCRIPTION_LEN = 160
TEMPLATES = ("basic", "blog", "landing")


def _valid_name(name):
    """اسم الموقع لازم حروف/أرقام/شرطة بس، عشان مفيش حد يلعب في مسارات الملفات."""
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name or ""))


def _clean_description(description, title):
    """وصف SEO: لو مش مكتوب يتولد من العنوان، ويتقص لـ 160 حرف قبل الـ escape."""
    text = (description or "").strip()
    if not text:
        text = f"{title} — موقع صغير عمله جارفيس"
    return text[:MAX_DESCRIPTION_LEN]


def _seo_head(title, description, keywords=None):
    """قسم <head> كامل بـ SEO: description + keywords + Open Graph + favicon."""
    desc = html.escape(_clean_description(description, title))
    title_esc = html.escape(title)
    head = f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_esc}</title>
<meta name="description" content="{desc}">
"""
    if keywords:
        head += f'<meta name="keywords" content="{html.escape(keywords)}">\n'
    head += f"""<meta property="og:title" content="{title_esc}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css">
"""
    return head


def _favicon_svg(title):
    """أيقونة SVG بسيطة: أول حرف (أو رقم) من العنوان، على خلفية غامقة."""
    letter = "J"
    for ch in (title or ""):
        if ch.isalnum():
            letter = ch.upper()
            break
    letter = html.escape(letter)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">
<rect width="64" height="64" rx="12" fill="#0f172a"/>
<text x="32" y="43" font-size="36" font-family="Arial, sans-serif" font-weight="bold" fill="#22c55e" text-anchor="middle">{letter}</text>
</svg>
"""


def _nav(items):
    """عنصر <nav> حقيقي: items = قائمة (href, label)."""
    links = "".join(
        f'<li><a href="{html.escape(href)}">{html.escape(label)}</a></li>'
        for href, label in items
    )
    return f'<nav aria-label="التنقل الرئيسي"><ul>{links}</ul></nav>'


def _footer(site_name, phone=None):
    """تذييل كل صفحة: اسم الموقع + تليفون لو موجود."""
    text = f"© {html.escape(site_name)} — موقع عمله جارفيس"
    if phone:
        text += f" — للتواصل: {html.escape(phone)}"
    return f"<footer><p>{text}</p></footer>"


def _sitemap_xml(pages):
    """sitemap.xml بسيط: كل صفحات الموقع بأسماء ملفاتها."""
    urls = "".join(f"<url><loc>{html.escape(p)}</loc></url>\n" for p in pages)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{urls}</urlset>
"""


_ROBOTS_TXT = "User-agent: *\nAllow: /\nSitemap: sitemap.xml\n"


def _write(folder, fname, content):
    with open(os.path.join(folder, fname), "w", encoding="utf-8") as f:
        f.write(content)


def _should_overwrite(name, folder, confirm_func):
    """يرجّع True لو مفيش موقع موجود أصلًا، أو لو أحمد أكّد الكتابة فوقه.
    لو موجود ومفيش تأكيد: بيطبع رسالة الرفض ويرجّع False — والمحتوى القديم
    بيفضل زي ما هو، عشان تعديلات أحمد متضيعش بصمت."""
    existing = os.path.join(folder, "index.html")
    if not os.path.isfile(existing):
        return True
    overwrite = False
    if confirm_func is not None:
        try:
            answer = confirm_func(
                "جارفيس: الموقع ده موجود أصلًا — أكتب فوقه؟ (نعم/لا): ").strip().lower()
        except (EOFError, StopIteration):
            # F-NEW-3: مفيش إجابة تأكيد (جلسة مكتوبة خلصت) — نرفض
            # الكتابة فوق الموقع بهدوء، من غير ما نوقّع البرنامج.
            _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
            return False
        overwrite = answer in ("نعم", "yes", "y")
    if not overwrite:
        _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
        return False
    return True


_CSS_V2 = """body { font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #f1f5f9; line-height: 1.7; }
.container { max-width: 860px; margin: 0 auto; padding: 0 16px; }
header { padding: 40px 20px; background: #1e293b; text-align: center; }
header h1 { margin: 0 0 8px; font-size: 2rem; }
nav { background: #16213a; }
nav ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 4px; justify-content: center; }
nav a { display: block; padding: 12px 16px; color: #4ade80; text-decoration: none; }
nav a:hover { background: #1e293b; text-decoration: underline; }
main { max-width: 860px; margin: 0 auto; padding: 24px 16px; }
main h2 { color: #4ade80; }
a { color: #4ade80; }
ul.services { list-style: none; padding: 0; }
ul.services li { margin: 8px 0; }
button { padding: 12px 24px; font-size: 18px; cursor: pointer; border: 0; border-radius: 8px; background: #22c55e; color: #052e16; font-weight: bold; }
footer { text-align: center; padding: 20px; color: #94a3b8; border-top: 1px solid #1e293b; }
@media (max-width: 600px) {
  header h1 { font-size: 1.5rem; }
  nav ul { flex-direction: column; align-items: stretch; text-align: center; }
  button { width: 100%; }
}
"""

_JS_BASIC = """document.getElementById('btn').addEventListener('click', function () {
  document.getElementById('msg').textContent = 'اشتغل! It works!';
});
"""

_JS_SERVICE = """document.getElementById('btn').addEventListener('click', function () {
  document.getElementById('msg').textContent = 'تمام! اتصل بينا أو واتساب لطلب المعاينة.';
});
"""


def _page(title, description, keywords, nav_items, body, site_name, phone=None):
    """صفحة HTML كاملة: SEO + nav + body + footer."""
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
{_seo_head(title, description, keywords)}</head>
<body>
<header><h1>{html.escape(title)}</h1></header>
{_nav(nav_items)}
<main>
{body}</main>
{_footer(site_name, phone)}
<script src="script.js"></script>
</body>
</html>
"""


def create_site(name, title=None, confirm_func=None, description=None,
                keywords=None, template="basic"):
    """يعمل موقع جديد في sites/<name>/ ويرجّع مساره، أو None لو الاسم غلط.
    لو الموقع موجود أصلًا: بيسأل عن تأكيد قبل الكتابة فوقه (بـ confirm_func)،
    ولو مفيش دالة تأكيد بيرفض الكتابة فوقه ويرجّع المجلد زي ما هو —
    عشان تعديلات أحمد متضيعش بصمت.
    العنوان بيتهرّب (escape) قبل ما يتحط في الـ HTML.
    v2: description وkeywords وtemplate (basic/blog/landing) اختيارية.
    كل قالب فيه SEO + favicon.svg + nav + h1/h2 + footer + sitemap/robots."""
    if not _valid_name(name):
        _say("جارفيس: اسم الموقع لازم حروف أو أرقام أو شرطة بس، مثلًا: mysite")
        return None
    if template not in TEMPLATES:
        template = "basic"
    title_raw = title or name
    title = html.escape(title_raw)
    folder = os.path.join(BASE, name)
    if not _should_overwrite(name, folder, confirm_func):
        return folder
    os.makedirs(folder, exist_ok=True)

    nav_items = [("index.html", "الرئيسية")]
    if template == "blog":
        body = """<p>أهلاً! Hello! دي صفحة البداية. عدّل النص ده من ملف index.html.</p>
<h2>أحدث المقالات</h2>
<article>
<h2>أول مقال</h2>
<p>اكتب هنا أول مقال في مدونتك — جملة أو جملتين عن الموضوع، وبعدين كمّل.</p>
</article>
<button id="btn">دوس هنا / Click me</button>
<p id="msg"></p>
"""
    elif template == "landing":
        body = f"""<p>أهلاً! Hello! دي صفحة البداية. عدّل النص ده من ملف index.html.</p>
<h2>ليه {title}؟</h2>
<p>اكتب هنا أهم 3 مميزات في سطور قصيرة — اللي يخلي الزائر يكمّل ويتواصل معاك.</p>
<button id="btn">ابدأ دلوقتي / Get started</button>
<p id="msg"></p>
"""
    else:  # basic — نفس محتوى v1 + nav وfooter وSEO
        body = """<p>أهلاً! Hello! دي صفحة البداية. عدّل النص ده من ملف index.html.</p>
<h2>عن الموقع</h2>
<p>موقع صغير عمله جارفيس — A small site built by Jarvis. عدّل النص ده من ملف index.html.</p>
<button id="btn">دوس هنا / Click me</button>
<p id="msg"></p>
"""
    index = _page(title_raw, description, keywords, nav_items, body, title_raw)
    _write(folder, "index.html", index)
    _write(folder, "style.css", _CSS_V2)
    _write(folder, "script.js", _JS_BASIC)
    _write(folder, "favicon.svg", _favicon_svg(title_raw))
    _write(folder, "sitemap.xml", _sitemap_xml(["index.html"]))
    _write(folder, "robots.txt", _ROBOTS_TXT)
    _say(f"جارفيس: عملت الموقع في {folder}")
    _say("جارفيس: عشان تشوفه، اكتب في التيرمينال من جوه المجلد: python -m http.server 8080")
    _say("جارفيس: وبعدين افتح في المتصفح: http://localhost:8080")
    _say("جارفيس: (المنفذ 8080 عشان الباك-إند شغال على 8000 — متشغلهمش على نفس المنفذ.)")
    return folder


def create_service_site(name, title=None, services=None, location=None,
                        confirm_func=None, description=None, keywords=None,
                        phone=None):
    """يبني مسودة موقع خدمات حقيقية: index + صفحة لكل خدمة.
    services: قائمة عبارات زي ['تركيب انترلوك', 'صبغ فلل'].
    location: مكان الخدمة ('أبوظبي') — بيتكتب في العناوين والمحتوى.
    بيرجّع (المجلد، [قائمة ملفات الصفحات]) أو (None, []) لو الاسم غلط.
    بيسأل عن تأكيد قبل الكتابة فوق موقع موجود (زي create_site).
    v2: كل صفحة (الرئيسية + كل خدمة) فيها SEO + nav + footer،
    وفوقها sitemap.xml بكل الصفحات وrobots.txt. description/keywords/phone
    اختيارية في الآخر بس — التوقيع القديم زي ما هو."""
    if not _valid_name(name):
        _say("جارفيس: اسم الموقع لازم حروف أو أرقام أو شرطة بس، مثلًا: mysite")
        return None, []
    title_raw = title or name
    title = html.escape(title_raw)
    location = (location or "").strip()
    services = [s for s in (services or []) if s and s.strip()]
    folder = os.path.join(BASE, name)
    if not _should_overwrite(name, folder, confirm_func):
        return folder, []
    os.makedirs(folder, exist_ok=True)
    loc_suffix = f" في {html.escape(location)}" if location else ""
    loc_suffix_raw = f" في {location}" if location else ""
    pages = []
    service_files = []
    for i, service in enumerate(services, start=1):
        safe = html.escape(service)
        fname = f"service-{i}.html"
        service_files.append((service, fname))
        pages.append(fname)
    nav_items = [("index.html", "الرئيسية")] + [
        (fname, s) for s, fname in service_files]
    # صفحة لكل خدمة — محتوى حقيقي من الخدمة والمكان، مش حشو عام.
    for service, fname in service_files:
        safe = html.escape(service)
        page_title = f"{service}{loc_suffix_raw} | {title_raw}"
        page_desc = description or f"خدمة {service}{loc_suffix_raw} — تنفيذ احترافي، والتزام بالمواعيد، وضمان واضح على الشغل."
        body = f"""<h2>عن الخدمة</h2>
<p>خدمة {safe}{loc_suffix} لأصحاب الفلل والمنازل — تنفيذ احترافي، والتزام بالمواعيد، وضمان واضح على الشغل.</p>
<p>اطلب معاينة مجانية واتساب أو اتصال — بنرد عليك في نفس اليوم.</p>
<p><a href="index.html">الصفحة الرئيسية</a></p>
"""
        _write(folder, fname, _page(page_title, page_desc, keywords,
                                    nav_items, body, title_raw, phone))
    nav_list = "".join(
        f'<li><a href="{fname}">{html.escape(s)}</a></li>'
        for s, fname in service_files)
    index_body = f"""<p>مقاولات وخدمات فلل{loc_suffix} — انترلوك ودهانات ونجارة وحدادة وترميم</p>
<h2>خدماتنا</h2>
<ul class="services">{nav_list}</ul>
<p>معاينة مجانية — اتصل أو واتساب، وبنحدد موعد المعاينة في نفس اليوم.</p>
<button id="btn">اطلب معاينة / اطلب عرض سعر</button>
<p id="msg"></p>
"""
    index_desc = description or f"{title_raw}{loc_suffix_raw} — مقاولات وخدمات فلل: انترلوك ودهانات ونجارة وحدادة وترميم. معاينة مجانية."
    _write(folder, "index.html", _page(title_raw, index_desc, keywords,
                                       nav_items, index_body, title_raw, phone))
    _write(folder, "style.css", _CSS_V2)
    _write(folder, "script.js", _JS_SERVICE)
    _write(folder, "favicon.svg", _favicon_svg(title_raw))
    all_pages = ["index.html"] + pages
    _write(folder, "sitemap.xml", _sitemap_xml(all_pages))
    _write(folder, "robots.txt", _ROBOTS_TXT)
    pages = all_pages
    _say(f"جارفيس: عملت الموقع في {folder} — {len(pages)} صفحة: {', '.join(pages)}")
    return folder, pages


def list_sites():
    """يرجّع أسماء المواقع اللي اتعملت."""
    if not os.path.isdir(BASE):
        return []
    return sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
