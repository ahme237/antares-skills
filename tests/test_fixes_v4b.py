# tests/test_fixes_v4b.py — جولة إصلاح v4b: المسار الحي لسه بيفشل
# على صياغة أحمد الحرفية.
# اختبار v4 كان بيستخدم TASK مختصرة ("موقع مقاولات في أبوظبي خدمات
# انترلوك ونجارة...")، فعدّى — لكن جلسة حية بجملة أحمد الكاملة
# ("انا شغال في المقاولات في أبوظبي: تركيب انترلوك ونجارة وحدادة
# وبناء وصبغ فلل، عايز موقع إلكتروني والمنافسين وتكلفة إعلاناتهم
# والكلمات اللي بينافسوا عليها") كشفت 3 عيوب:
# 1) الباحث بيقول "فيه مشكلة" — ملخص المنافسين كان مربوط بنوع
#    خطة "site" بس، والمهمة دي نوعها marketing ("إعلاناتهم").
# 2) الحملة بتستخدم الجملة كلها كاسم منتج — العناوين بتكرر
#    الجملة حرفيًا 5 مرات.
# 3) الجلسة الحية مكانتش بتبني أي موقع — خطة التسويق مفيهاش
#    خطوة مبرمج أصلًا.
# الاختبار ده بيستخدم جملة أحمد حرفيًا — أي اختصار ليها يبقى غش.
# بتشتغل بـ pytest: python -m pytest tests/ -q

import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
import webdev  # noqa: E402
from agent import team as team_mod  # noqa: E402
from agent.planner import format_plan, plan_summary, plan_task  # noqa: E402
from agent.team import extract_product_name, run_team  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# جملة أحمد حرفيًا من الجلسة الحية — 28 نوفمبر 2026.
EXACT_TASK = ("انا شغال في المقاولات في أبوظبي: تركيب انترلوك ونجارة "
              "وحدادة وبناء وصبغ فلل، عايز موقع إلكتروني والمنافسين "
              "وتكلفة إعلاناتهم والكلمات اللي بينافسوا عليها")


# ---------- 1) اسم المنتج القصير ----------

def test_extract_product_name_ahmeds_exact_sentence():
    assert extract_product_name(EXACT_TASK) == "شركة مقاولات في أبوظبي"


def test_extract_product_name_short_tasks_unchanged():
    assert extract_product_name("اعمل حملة تسويقية لمطعم") == "مطعم"
    assert extract_product_name("اكتب إعلان لـ مطعم") == "مطعم"
    assert extract_product_name("مطعم") == "مطعم"
    # منتج اسمه بيبدأ بـ "ل" أصلًا ميتقصّش.
    assert extract_product_name("لبن") == "لبن"


def test_extract_product_name_single_service_with_location():
    assert extract_product_name("تركيب تكييف في دبي") == "تركيب تكييف في دبي"


# ---------- 2) الخطة المركّبة: تسويق + موقع ----------

def test_plan_for_exact_task_is_marketing_but_needs_site():
    plan = plan_task(EXACT_TASK)
    assert plan["type"] == "marketing"
    assert plan["needs_site"] is True
    assert plan["subject"] == "شركة مقاولات في أبوظبي"
    agents = plan["agents"]
    assert "researcher" in agents and "marketer" in agents
    assert "coder" in agents and "writer" in agents
    assert "reviewer" in agents
    # خطوة البناء قبل المراجع.
    coder_i = next(i for i, s in enumerate(plan["steps"])
                   if s["agent"] == "coder")
    reviewer_i = next(i for i, s in enumerate(plan["steps"])
                      if s["agent"] == "reviewer")
    assert coder_i < reviewer_i


def test_plan_display_uses_short_subject_not_full_sentence():
    plan = plan_task(EXACT_TASK)
    assert EXACT_TASK not in plan_summary(plan)
    assert EXACT_TASK not in format_plan(plan)
    assert "شركة مقاولات في أبوظبي" in plan_summary(plan)
    assert "شركة مقاولات في أبوظبي" in format_plan(plan)


def test_plan_without_website_request_has_no_site_steps():
    plan = plan_task("اعمل حملة تسويقية لمطعم")
    assert plan["needs_site"] is False
    assert "coder" not in plan["agents"]


# ---------- 3) الفريق على الجملة الحرفية ----------

def test_team_on_exact_task_no_failures_and_builds_site(monkeypatch, tmp_path):
    monkeypatch.setattr(team_mod, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    plan = plan_task(EXACT_TASK)
    result = run_team(plan)
    # ولا خطوة فاشلة — الباحث خصوصًا لازم يجيب المنافسين.
    assert all(e["ok"] for e in result["log"]), result["log"]
    assert "فيه مشكلة" not in result["result"]
    assert "مفيش إجابة جاهزة" not in result["result"]
    assert "مفيش تفاصيل جاهزة" not in result["result"]
    # المنافسون الحقيقيون في النتيجة نفسها.
    assert "فرسان" in result["result"]
    assert "النجم الأول" in result["result"]
    # الجملة الكاملة مش مستخدمة كاسم منتج في أي نتيجة.
    assert EXACT_TASK not in result["result"]
    assert "شركة مقاولات في أبوظبي" in result["result"]
    # الموقع اتبنى فعلًا بصفحة لكل خدمة.
    site_dir = tmp_path / "sites" / "contracting-abu-dhabi"
    assert (site_dir / "index.html").is_file()
    pages = sorted(p.name for p in site_dir.glob("service-*.html"))
    assert len(pages) >= 3
    all_text = "".join(p.read_text(encoding="utf-8")
                       for p in site_dir.glob("*.html"))
    for service in ("تركيب انترلوك", "صبغ فلل", "نجارة", "حداد"):
        assert service in all_text
    assert result["reviewed"] is True


# ---------- 4) الجلسة الحية الكاملة بالجملة الحرفية ----------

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


def test_live_session_ahmeds_exact_sentence_end_to_end(monkeypatch, tmp_path):
    out = _run_session(
        ["جارفيس",
         "خطط لـ " + EXACT_TASK,
         "نفّذ الخطة",
         "منافسين أبوظبي",
         "كلمات SEO لـ تركيب انترلوك وصبغ فلل ونجارة وحدادة في أبوظبي",
         "اخرج"],
        monkeypatch, tmp_path)
    assert "Traceback" not in out
    # ولا خطوة فاشلة في التنفيذ.
    assert "فيه مشكلة" not in out
    assert "مفيش إجابة جاهزة" not in out
    assert "مفيش تفاصيل جاهزة" not in out
    # الجملة الكاملة مبتتكررش كاسم منتج في أي سطر.
    assert EXACT_TASK not in out
    assert "جرّب انا شغال" not in out
    # الاسم القصير هو اللي ظاهر في الخطة والحملة.
    assert "شركة مقاولات في أبوظبي" in out
    # المنافسون الحقيقيون والكلمات الحقيقية.
    assert "فرسان" in out
    assert "تركيب انترلوك في أبوظبي" in out
    assert "صبغ فلل في أبوظبي" in out
    # الجمهور الحقيقي، ومن غير أخطاء v3.
    assert "أصحاب الفلل" in out
    assert "جمهور عام" not in out
    assert "في مصر" not in out
    assert "جنيه" not in out
    # الموقع اتبنى في الجلسة الحية نفسها.
    site_dir = tmp_path / "sites" / "contracting-abu-dhabi"
    assert (site_dir / "index.html").is_file()
    assert len(list(site_dir.glob("service-*.html"))) >= 3
