# webdev.py — باني مواقع صغير
# بصراحة: ده مش "بيطوّر مواقع لوحده" زي مطوّر محترف.
# هو بيعمل هيكل موقع صغير جاهز (HTML + CSS + JS) بالعربي والإنجليزي،
# وأحمد يعدّل عليه بعد كده. ده خطوة أولى بس.

import html
import os
import re

try:
    from commands import say as _say  # في وضع الصوت، رسايل البناء بتتقال بصوت
except Exception:  # noqa: BLE001 - لو commands مش متاح، الطباعة العادية
    _say = print

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sites")


def _valid_name(name):
    """اسم الموقع لازم حروف/أرقام/شرطة بس، عشان مفيش حد يلعب في مسارات الملفات."""
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name or ""))


def create_site(name, title=None, confirm_func=None):
    """يعمل موقع جديد في sites/<name>/ ويرجّع مساره، أو None لو الاسم غلط.
    لو الموقع موجود أصلًا: بيسأل عن تأكيد قبل الكتابة فوقه (بـ confirm_func)،
    ولو مفيش دالة تأكيد بيرفض الكتابة فوقه ويرجّع المجلد زي ما هو —
    عشان تعديلات أحمد متضيعش بصمت.
    العنوان بيتهرّب (escape) قبل ما يتحط في الـ HTML."""
    if not _valid_name(name):
        _say("جارفيس: اسم الموقع لازم حروف أو أرقام أو شرطة بس، مثلًا: mysite")
        return None
    title = html.escape(title or name)
    folder = os.path.join(BASE, name)
    existing = os.path.join(folder, "index.html")
    if os.path.isfile(existing):
        overwrite = False
        if confirm_func is not None:
            try:
                answer = confirm_func(
                    "جارفيس: الموقع ده موجود أصلًا — أكتب فوقه؟ (نعم/لا): ").strip().lower()
            except (EOFError, StopIteration):
                # F-NEW-3: مفيش إجابة تأكيد (جلسة مكتوبة خلصت) — نرفض
                # الكتابة فوق الموقع بهدوء، من غير ما نوقّع البرنامج.
                _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
                return folder
            overwrite = answer in ("نعم", "yes", "y")
        if not overwrite:
            _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
            return folder
    os.makedirs(folder, exist_ok=True)

    index = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header><h1>{title}</h1><p>موقع صغير عمله جارفيس — A small site built by Jarvis</p></header>
<main>
<p>أهلاً! Hello! دي صفحة البداية. عدّل النص ده من ملف index.html.</p>
<button id="btn">دوس هنا / Click me</button>
<p id="msg"></p>
</main>
<script src="script.js"></script>
</body>
</html>
"""
    css = """body { font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #f1f5f9; text-align: center; }
header { padding: 40px 20px; background: #1e293b; }
button { padding: 12px 24px; font-size: 18px; cursor: pointer; border: 0; border-radius: 8px; background: #22c55e; }
"""
    js = """document.getElementById('btn').addEventListener('click', function () {
  document.getElementById('msg').textContent = 'اشتغل! It works!';
});
"""
    for fname, content in (("index.html", index), ("style.css", css), ("script.js", js)):
        with open(os.path.join(folder, fname), "w", encoding="utf-8") as f:
            f.write(content)
    _say(f"جارفيس: عملت الموقع في {folder}")
    _say("جارفيس: عشان تشوفه، اكتب في التيرمينال من جوه المجلد: python -m http.server 8080")
    _say("جارفيس: وبعدين افتح في المتصفح: http://localhost:8080")
    _say("جارفيس: (المنفذ 8080 عشان الباك-إند شغال على 8000 — متشغلهمش على نفس المنفذ.)")
    return folder


def create_service_site(name, title=None, services=None, location=None,
                        confirm_func=None):
    """يبني مسودة موقع خدمات حقيقية: index + صفحة لكل خدمة.
    services: قائمة عبارات زي ['تركيب انترلوك', 'صبغ فلل'].
    location: مكان الخدمة ('أبوظبي') — بيتكتب في العناوين والمحتوى.
    بيرجّع (المجلد، [قائمة ملفات الصفحات]) أو (None, []) لو الاسم غلط.
    بيسأل عن تأكيد قبل الكتابة فوق موقع موجود (زي create_site)."""
    if not _valid_name(name):
        _say("جارفيس: اسم الموقع لازم حروف أو أرقام أو شرطة بس، مثلًا: mysite")
        return None, []
    title = html.escape(title or name)
    location = (location or "").strip()
    services = [s for s in (services or []) if s and s.strip()]
    folder = os.path.join(BASE, name)
    existing = os.path.join(folder, "index.html")
    if os.path.isfile(existing):
        overwrite = False
        if confirm_func is not None:
            try:
                answer = confirm_func(
                    "جارفيس: الموقع ده موجود أصلًا — أكتب فوقه؟ (نعم/لا): ").strip().lower()
            except (EOFError, StopIteration):
                _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
                return folder, []
            overwrite = answer in ("نعم", "yes", "y")
        if not overwrite:
            _say(f"جارفيس: الموقع {name} موجود أصلًا — مكتبتش فوقه. غيّر الاسم أو امسحه الأول.")
            return folder, []
    os.makedirs(folder, exist_ok=True)
    loc_suffix = f" في {html.escape(location)}" if location else ""
    pages = []
    # صفحة لكل خدمة — محتوى حقيقي من الخدمة والمكان، مش حشو عام.
    service_files = []
    for i, service in enumerate(services, start=1):
        safe = html.escape(service)
        fname = f"service-{i}.html"
        service_files.append((service, fname))
        page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe}{loc_suffix} | {title}</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header><h1>{safe}{loc_suffix}</h1><p><a href="index.html">الصفحة الرئيسية</a></p></header>
<main>
<p>خدمة {safe}{loc_suffix} لأصحاب الفلل والمنازل — تنفيذ احترافي، والتزام بالمواعيد، وضمان واضح على الشغل.</p>
<p>اطلب معاينة مجانية واتساب أو اتصال — بنرد عليك في نفس اليوم.</p>
</main>
<script src="script.js"></script>
</body>
</html>
"""
        with open(os.path.join(folder, fname), "w", encoding="utf-8") as f:
            f.write(page)
        pages.append(fname)
    nav = "".join(
        f'<li><a href="{fname}">{html.escape(s)}</a></li>'
        for s, fname in service_files)
    index = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header><h1>{title}</h1><p>مقاولات وخدمات فلل{loc_suffix} — انترلوك ودهانات ونجارة وحدادة وترميم</p></header>
<main>
<h2>خدماتنا</h2>
<ul>{nav}</ul>
<p>معاينة مجانية — اتصل أو واتساب، وبنحدد موعد المعاينة في نفس اليوم.</p>
<button id="btn">اطلب معاينة / اطلب عرض سعر</button>
<p id="msg"></p>
</main>
<script src="script.js"></script>
</body>
</html>
"""
    css = """body { font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #f1f5f9; text-align: center; }
header { padding: 40px 20px; background: #1e293b; }
a { color: #4ade80; }
ul { list-style: none; padding: 0; }
li { margin: 8px; }
button { padding: 12px 24px; font-size: 18px; cursor: pointer; border: 0; border-radius: 8px; background: #22c55e; }
"""
    js = """document.getElementById('btn').addEventListener('click', function () {
  document.getElementById('msg').textContent = 'تمام! اتصل بينا أو واتساب لطلب المعاينة.';
});
"""
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(index)
    with open(os.path.join(folder, "style.css"), "w", encoding="utf-8") as f:
        f.write(css)
    with open(os.path.join(folder, "script.js"), "w", encoding="utf-8") as f:
        f.write(js)
    pages = ["index.html"] + pages
    _say(f"جارفيس: عملت الموقع في {folder} — {len(pages)} صفحة: {', '.join(pages)}")
    return folder, pages


def list_sites():
    """يرجّع أسماء المواقع اللي اتعملت."""
    if not os.path.isdir(BASE):
        return []
    return sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
