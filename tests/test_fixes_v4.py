# tests/test_fixes_v4.py — جولة إصلاح v4: سد الفجوة بعد اختبار أحمد الحي.
# أحمد قال "لسا بعيد اوي" — والمحتوى كان قوالب عامة مش شغل حقيقي.
# 1) معرفة المنافسين الحقيقيين في أبوظبي (فرسان/النجم/الهدى/ستارز).
# 2) كلمات SEO بتتفكك لخدمات (انترلوك/دهانات/نجارة/حدادة) مش تكرار الجملة.
# 3) جمهور الحملة من المهمة (أصحاب الفلل) مش "جمهور عام".
# 4) الفريق بيبني مسودة موقع حقيقية: صفحة لكل خدمة، والمراجع بيتأكد من الملفات.
# بتشتغل بـ pytest: python -m pytest tests/ -q

import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
import webdev  # noqa: E402
from agent import team as team_mod  # noqa: E402
from agent.planner import plan_task  # noqa: E402
from agent.team import run_team  # noqa: E402
from marketing.campaign import plan_campaign  # noqa: E402
from marketing.known_competitors import (  # noqa: E402
    find_known_competitor, known_competitors, known_competitors_summary)
from marketing.seo import extract_services, seo_keywords  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASK = "موقع مقاولات في أبوظبي خدمات انترلوك ونجارة وحدادة ودهانات فلل"


# ---------- 1) معرفة المنافسين الحقيقيين ----------

def test_known_competitors_real_facts():
    comps = {c["name"]: c for c in known_competitors()}
    forsan = comps["فرسان الإبداع"]
    assert forsan["site"] == "forsan-uae.com"
    assert forsan["phone"] == "0502603206"
    assert "تركيب انترلوك" in forsan["services"]
    assert "خصم 40%" in " ".join(forsan["offers"])
    assert "مدينة خليفة" in forsan["areas"]
    najm = comps["النجم الأول"]
    assert najm["phone"] == "0565405680"
    assert "تركيب انترلوك" not in " ".join(najm["services"])
    assert "حدادة" not in " ".join(najm["services"])
    huda = comps["رمز الهدى"]
    assert huda["site"] == ""
    assert huda["phone"] == "+971503319037"
    stars = comps["ستارز"]
    assert "1992" in stars["positioning"]
    assert "انترلوك" not in " ".join(stars["services"])


def test_find_known_competitor_by_name():
    assert find_known_competitor("شركة فرسان الإبداع")["name"] == "فرسان الإبداع"
    assert find_known_competitor("النجم الأول للمقاولات")["name"] == "النجم الأول"
    assert find_known_competitor("الهدى للمقاولات")["name"] == "رمز الهدى"
    assert find_known_competitor("شركة مش موجودة") is None


def test_jarvis_answers_competitor_questions_from_knowledge():
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 86
    answer = jarvis.find_answer(pairs, "مين أقوى منافس لمقاولات الفلل في أبوظبي؟")
    assert answer is not None and "فرسان" in answer
    answer = jarvis.find_answer(pairs, "إيه الثغرة عند النجم الأول في أبوظبي؟")
    assert answer is not None and "أبوظبي" in answer
    answer = jarvis.find_answer(pairs, "الهدى للمقاولات في أبوظبي عندها موقع؟")
    assert answer is not None and ("لا" in answer or "ملوش" in answer)


def test_known_competitors_summary_names_all_four():
    summary = known_competitors_summary()
    for name in ("فرسان الإبداع", "النجم الأول", "رمز الهدى", "ستارز"):
        assert name in summary


# ---------- 2) كلمات SEO للخدمات ----------

def test_extract_services_splits_task():
    services = extract_services(TASK)
    assert "تركيب انترلوك" in services
    assert "صبغ فلل" in services
    assert "نجارة" in services
    assert "حداد" in services


def test_seo_keywords_per_service_not_repeated_phrase():
    result = seo_keywords(TASK)
    kws = result["keywords"]
    # كل خدمة ليها كلماتها — مش تكرار الجملة كلها 6 مرات.
    assert "تركيب انترلوك في أبوظبي" in kws
    assert any("صبغ فلل" in k for k in kws)
    assert any("نجارة" in k for k in kws)
    assert any("حداد" in k for k in kws)
    assert any("مدينة خليفة" in k for k in kws)
    assert TASK not in kws
    assert not any(k.startswith("موقع مقاولات أبوظبي انترلوك") for k in kws)
    assert not any("في مصر" in k or "شراء" in k or "أونلاين" in k for k in kws)
    assert result["services"] == extract_services(TASK)
    assert result["location"] == "أبوظبي"


def test_seo_keywords_single_service():
    result = seo_keywords("تركيب انترلوك أبوظبي")
    assert "تركيب انترلوك في أبوظبي" in result["keywords"]
    assert not any("في مصر" in k for k in result["keywords"])


def test_seo_product_unchanged():
    result = seo_keywords("مطعم")
    assert "شراء مطعم" in result["keywords"]


# ---------- 3) جمهور الحملة الحقيقي ----------

def test_campaign_audience_is_villa_owners_not_general():
    plan = plan_campaign("شركة مقاولات أبوظبي انترلوك ودهانات فلل")
    assert "أصحاب الفلل" in plan["audience"]
    assert "جمهور عام" not in plan["audience"]
    assert "أبوظبي" in plan["audience"]


def test_campaign_audience_dubai_location():
    plan = plan_campaign("شركة مقاولات دبي ترميم فلل")
    assert "دبي" in plan["audience"]
    assert "جمهور عام" not in plan["audience"]


# ---------- 4) الفريق بيبني موقع حقيقي ----------

def test_team_builds_real_service_site(monkeypatch, tmp_path):
    monkeypatch.setattr(team_mod, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    plan = plan_task("اعمل " + TASK)
    assert plan["type"] == "site"
    result = run_team(plan)
    site_dir = tmp_path / "sites" / "contracting-abu-dhabi"
    assert site_dir.is_dir()
    index = (site_dir / "index.html").read_text(encoding="utf-8")
    assert "تركيب انترلوك" in index
    pages = sorted(p.name for p in site_dir.glob("*.html"))
    assert len(pages) >= 4  # index + صفحة لكل خدمة على الأقل
    all_text = "".join(p.read_text(encoding="utf-8") for p in site_dir.glob("*.html"))
    for service in ("تركيب انترلوك", "صبغ فلل", "نجارة", "حداد"):
        assert service in all_text
    assert "مفيش تفاصيل جاهزة" not in result["result"]
    assert "فيه مشكلة" not in result["result"]
    assert result["reviewed"] is True
    agents = [e["agent"] for e in result["log"]]
    assert "coder" in agents and "writer" in agents and "reviewer" in agents


def _run_session(inputs, monkeypatch, tmp_path):
    """جلسة جارفيس كاملة — السجل والموقع بيروحوا لملفات مؤقتة."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "log.csv"))
    monkeypatch.setattr(jarvis, "_LLM", None)
    monkeypatch.delenv("JARVIS_LLM_ENABLED", raising=False)
    monkeypatch.setattr(team_mod, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    it = iter(inputs)
    buf = io.StringIO()
    with redirect_stdout(buf):
        jarvis.main(input_func=lambda prompt="": next(it))
    return buf.getvalue()


def test_live_session_abu_dhabi_task_end_to_end(monkeypatch, tmp_path):
    out = _run_session(
        ["جارفيس",
         "خطط لـ " + TASK,
         "نفّذ الخطة",
         "منافسين أبوظبي",
         "كلمات SEO لـ تركيب انترلوك أبوظبي",
         "حلّل منافس",
         "اخرج"],
        monkeypatch, tmp_path)
    assert "Traceback" not in out
    assert "فرسان" in out
    assert "تركيب انترلوك في أبوظبي" in out
    assert "جمهور عام" not in out
    assert "في مصر" not in out
    assert "جنيه" not in out
    site_dir = tmp_path / "sites" / "contracting-abu-dhabi"
    assert (site_dir / "index.html").is_file()
    assert len(list(site_dir.glob("service-*.html"))) >= 3
