# tests/test_webdev_v2.py — اختبارات باني المواقع v2
# بتتشغل من مجلد webdev-v2:  python3 -m pytest tests/ -v
# كل اختبار بيكتب في مجلد مؤقت (webdev.BASE متعاد توجيهه) مش في sites/ الحقيقية.

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import webdev  # noqa: E402
from webdev import create_service_site, create_site, list_sites  # noqa: E402


def _read(folder, fname):
    return Path(folder, fname).read_text(encoding="utf-8")


def _meta_content(html_text, name):
    m = re.search(rf'<meta name="{name}" content="([^"]*)"', html_text)
    return m.group(1) if m else None


# --- regression: سلوك v1 القديم لازم يفضل زي ما هو ---

def test_regression_old_behaviour_mysite(tmp_path, monkeypatch):
    # نفس تأكيدات test_webdev_creates_site القديم حرفيًا.
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("mysite")
    assert folder is not None
    assert os.path.isfile(os.path.join(folder, "index.html"))
    assert os.path.isfile(os.path.join(folder, "style.css"))
    assert os.path.isfile(os.path.join(folder, "script.js"))
    html_text = _read(folder, "index.html")
    assert "mysite" in html_text and "Hello" in html_text
    assert "mysite" in list_sites()
    assert create_site("bad name!") is None  # اسم غلط يترفض


def test_regression_escape_and_overwrite(tmp_path, monkeypatch):
    # نفس تأكيدات test_webdev_escapes_title_and_confirms_overwrite القديم.
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("esc", title='<script>alert("x")</script>')
    html_text = _read(folder, "index.html")
    assert "<script>alert" not in html_text
    assert "&lt;script&gt;" in html_text
    Path(folder, "index.html").write_text("MY EDITS — keep me", encoding="utf-8")
    again = create_site("esc")
    assert again == folder
    assert Path(folder, "index.html").read_text(encoding="utf-8") == "MY EDITS — keep me"
    again = create_site("esc", confirm_func=lambda prompt="": "نعم")
    assert "MY EDITS" not in Path(folder, "index.html").read_text(encoding="utf-8")


# --- v2: SEO + favicon + nav + footer ---

def test_basic_has_seo_og_favicon_nav_footer(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("mysite", description="موقع تجريبي قصير",
                         keywords="تجربة, جارفيس")
    html_text = _read(folder, "index.html")
    assert _meta_content(html_text, "description") == "موقع تجريبي قصير"
    assert _meta_content(html_text, "keywords") == "تجربة, جارفيس"
    assert '<meta property="og:title" content="mysite">' in html_text
    assert '<meta property="og:description" content="موقع تجريبي قصير">' in html_text
    assert '<meta property="og:type" content="website">' in html_text
    assert '<link rel="icon" href="favicon.svg"' in html_text
    assert "<nav" in html_text and "index.html" in html_text
    assert "<h1>mysite</h1>" in html_text
    assert "<h2>" in html_text
    assert "<footer>" in html_text and "mysite" in html_text
    assert Path(folder, "favicon.svg").exists()
    assert ">M<" in _read(folder, "favicon.svg")  # أول حرف من mysite
    assert Path(folder, "sitemap.xml").exists()
    assert "index.html" in _read(folder, "sitemap.xml")
    assert Path(folder, "robots.txt").exists()
    assert "Sitemap: sitemap.xml" in _read(folder, "robots.txt")


def test_keywords_meta_only_when_given(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("plain")
    html_text = _read(folder, "index.html")
    assert 'name="keywords"' not in html_text
    # الوصف الافتراضي موجود برضه (متولد من العنوان) وبحد أقصى 160 حرف.
    assert _meta_content(html_text, "description") is not None


def test_description_truncated_to_160(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("long", description="x" * 200)
    assert len(_meta_content(_read(folder, "index.html"), "description")) == 160


def test_blog_template_seo_nav(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("myblog", template="blog")
    html_text = _read(folder, "index.html")
    assert "myblog" in html_text and "Hello" in html_text
    assert "<nav" in html_text and "<footer>" in html_text
    assert "أحدث المقالات" in html_text
    assert _meta_content(html_text, "description") is not None
    assert '<meta property="og:type" content="website">' in html_text
    assert Path(folder, "favicon.svg").exists()


def test_landing_template_seo_nav(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("mypage", template="landing")
    html_text = _read(folder, "index.html")
    assert "mypage" in html_text and "Hello" in html_text
    assert "<nav" in html_text and "<footer>" in html_text
    assert "ليه" in html_text
    assert Path(folder, "favicon.svg").exists()


def test_invalid_template_falls_back_to_basic(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("weird", template="no-such-template")
    html_text = _read(folder, "index.html")
    assert "weird" in html_text and "Hello" in html_text
    assert "عن الموقع" in html_text


def test_css_v2_responsive_and_green_button(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("styled")
    css = _read(folder, "style.css")
    assert "#22c55e" in css  # الزرار الأخضر زي ما هو
    assert "@media" in css and "max-width" in css
    assert "nav" in css
    assert "max-width: 860px" in css


# --- v2: مواقع الخدمات ---

def test_service_site_sitemap_robots_and_service_pages_seo_nav(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder, pages = create_service_site(
        "karma", title="شركة الكارما", services=["تركيب انترلوك", "صبغ فلل"],
        location="أبوظبي", description="مقاولات أبوظبي",
        keywords="انترلوك, صبغ فلل, أبوظبي", phone="01276906529")
    assert pages == ["index.html", "service-1.html", "service-2.html"]
    index = _read(folder, "index.html")
    assert "شركة الكارما" in index
    assert _meta_content(index, "description") == "مقاولات أبوظبي"
    assert _meta_content(index, "keywords") == "انترلوك, صبغ فلل, أبوظبي"
    assert '<meta property="og:title" content="شركة الكارما">' in index
    assert "<nav" in index and "service-1.html" in index and "service-2.html" in index
    assert "01276906529" in index  # التليفون في الفوتر
    # كل صفحة خدمة: SEO + nav + footer
    for fname, service in (("service-1.html", "تركيب انترلوك"),
                           ("service-2.html", "صبغ فلل")):
        page = _read(folder, fname)
        assert service in page
        assert "أبوظبي" in page
        assert _meta_content(page, "description") is not None
        assert '<meta property="og:type" content="website">' in page
        assert "<nav" in page and 'href="index.html"' in page
        assert "<footer>" in page and "شركة الكارما" in page
        assert '<link rel="icon" href="favicon.svg"' in page
    # sitemap + robots
    sitemap = _read(folder, "sitemap.xml")
    assert all(p in sitemap for p in pages)
    assert "Sitemap: sitemap.xml" in _read(folder, "robots.txt")
    assert Path(folder, "favicon.svg").exists()


def test_service_site_invalid_name(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    assert create_service_site("bad name!") == (None, [])


def test_service_site_overwrite_still_refuses_without_confirm(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder, _ = create_service_site("svc", title="T", services=["خدمة أ"])
    Path(folder, "index.html").write_text("MY EDITS — keep me", encoding="utf-8")
    folder2, pages2 = create_service_site("svc", title="T", services=["خدمة أ"])
    assert folder2 == folder and pages2 == []
    assert Path(folder, "index.html").read_text(encoding="utf-8") == "MY EDITS — keep me"
    folder3, pages3 = create_service_site(
        "svc", title="T", services=["خدمة أ"],
        confirm_func=lambda prompt="": "نعم")
    assert "MY EDITS" not in Path(folder3, "index.html").read_text(encoding="utf-8")
    assert pages3 == ["index.html", "service-1.html"]
