# tests/test_fixes_v3.py — إصلاحات جولة v3 (تجربة حية 28 نوفمبر 2026):
# 1) تحليل المنافس كان بيوقّع جارفيس (TypeError في format_analysis).
# 2) صانع القرار كان بيسأل أسئلة يقدر يستنتجها (ميزانية/جمهور/هدف).
# 3) العملة: مهمة إماراتية كانت بتطلع بالجنيه.
# 4) كلمات SEO للخدمات كانت بتضيف "في مصر" و"شراء أونلاين".
# 5) الفريق كان بيكرر سطر الفشل نفسه 4 مرات في جلسة واحدة.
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
from agent.router import decide, inferred_assumptions  # noqa: E402
from agent.team import run_team  # noqa: E402
from marketing.budget import detect_currency, format_budget, plan_budget  # noqa: E402
from marketing.competitors import format_analysis  # noqa: E402
from marketing.seo import is_service_topic, seo_keywords  # noqa: E402


def _run_session(inputs, monkeypatch, tmp_path):
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "log.csv"))
    monkeypatch.setattr(jarvis, "_LLM", None)
    monkeypatch.delenv("JARVIS_LLM_ENABLED", raising=False)
    # v4: جلسة أبوظبي بقت بتبني مسودة موقع حقيقية — لازم تتبنى في
    # ملفات مؤقتة، مش في مجلد المشروع الحقيقي.
    monkeypatch.setattr(team_mod, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    it = iter(inputs)
    buf = io.StringIO()
    with redirect_stdout(buf):
        jarvis.main(input_func=lambda prompt="": next(it))
    return buf.getvalue()


# ---------- 1) تحليل المنافس مش بيوقّع جارفيس ----------

def test_format_analysis_accepts_lang_argument():
    result = format_analysis({"competitors": [{"name": "منافس",
                                               "positioning": "تموضع بالسعر",
                                               "offers": ["خصم بالنسبة المئوية"],
                                               "keywords": ["انترلوك"],
                                               "gaps": ["مفيش ضمان مذكور"]}],
                              "shared_keywords": [], "shared_gaps": []}, "ar")
    assert "تموضع بالسعر" in result


def test_competitor_command_end_to_end_no_crash(monkeypatch, tmp_path):
    out = _run_session(["جارفيس",
                        "حلّل منافس: شركة فرسان الإبداع أفضل شركة صيانة عامة "
                        "بأبوظبي تركيب انترلوك ودهانات وترميم فلل خصم 40%",
                        "اخرج"], monkeypatch, tmp_path)
    assert "تحليل المنافس" in out
    assert "Traceback" not in out
    assert "TypeError" not in out


# ---------- 2) صانع القرار بيستنتج بدل ما يسأل ----------

def test_decider_abu_dhabi_infers_audience_goal_budget():
    decision = decide("قرر بنفسك لـ موقع مقاولات في أبوظبي "
                      "خدمات انترلوك ونجارة وحدادة ودهانات فلل")
    keys = [k for k, _q in decision["questions"]]
    assert "budget" not in keys
    assert "audience" not in keys
    assert "goal" not in keys
    inferred = dict(decision["inferred"])
    assert "budget" in inferred and "المنافسين" in inferred["budget"]
    assert "audience" in inferred and "الإمارات" in inferred["audience"]
    assert "goal" in inferred and "مبيعات" in inferred["goal"]


def test_decider_no_location_still_asks_audience():
    decision = decide("اعمل حملة تسويقية كاملة لمطعم")
    assert any(k == "audience" for k, _q in decision["questions"])
    assert not any(k == "budget" for k, _q in decision["questions"])


def test_decider_session_abu_dhabi_shows_assumptions(monkeypatch, tmp_path):
    out = _run_session(["جارفيس",
                        "قرر بنفسك لـ موقع مقاولات في أبوظبي خدمات انترلوك ودهانات فلل",
                        "نفّذ الخطة", "اخرج"], monkeypatch, tmp_path)
    assert "افتراضات" in out
    assert "الإمارات" in out
    assert "المنافسين" in out
    # مفيش أسئلة ميزانية/جمهور/هدف في الرد.
    assert "الميزانية قد إيه؟" not in out
    assert "الجمهور المستهدف مين؟" not in out
    assert "الهدف من المهمة دي إيه؟" not in out


# ---------- 3) العملة: الإمارات = درهم ----------

def test_detect_currency_uae_is_aed():
    assert detect_currency("موقع مقاولات في أبوظبي") == ("AED", "درهم")
    assert detect_currency("شركة في دبي") == ("AED", "درهم")
    assert detect_currency("مطعم في مصر") == ("EGP", "جنيه")


def test_budget_plan_abu_dhabi_in_aed():
    plan = plan_budget("موقع مقاولات أبوظبي انترلوك ودهانات فلل",
                       keywords=["تركيب انترلوك أبوظبي"])
    assert plan["currency"] == "AED"
    assert plan["currency_label"] == "درهم"
    text = format_budget(plan)
    assert "درهم" in text
    assert "جنيه" not in text


def test_budget_plan_egypt_stays_egp():
    plan = plan_budget("مطعم")
    assert plan["currency"] == "EGP"
    assert "جنيه" in format_budget(plan)


def test_competition_plan_session_in_aed(monkeypatch, tmp_path):
    out = _run_session(["جارفيس",
                        "خطط منافسة لـ موقع مقاولات أبوظبي انترلوك ودهانات فلل",
                        "اخرج"], monkeypatch, tmp_path)
    assert "درهم" in out
    assert "جنيه" not in out


# ---------- 4) كلمات SEO للخدمات ----------

def test_seo_service_keywords_have_no_egypt_or_buy_online():
    assert is_service_topic("تركيب انترلوك أبوظبي")
    result = seo_keywords("تركيب انترلوك أبوظبي")
    assert len(result["keywords"]) >= 6
    for kw in result["keywords"]:
        low = kw.lower()
        assert "مصر" not in low, kw
        assert "egypt" not in low, kw
        assert "شراء" not in low, kw
        assert "أونلاين" not in low and "اونلاين" not in low, kw
        assert "buy" not in low, kw
    assert "أفضل تركيب انترلوك أبوظبي" in result["keywords"]


def test_seo_product_keywords_unchanged():
    result = seo_keywords("مطعم")
    assert len(result["keywords"]) >= 10
    assert "مطعم" in result["keywords"][0]


# ---------- 5-ب) قرار معلّق من جلسة قديمة مبيبلعش الجلسة الجديدة ----------
# اكتشفه تشغيل الاختبارات الكامل: "قرر بنفسك" بيسيب سؤال موعد نهائي
# معلّق، والجلسة اللي بعدها أول إدخال فيها ("ما اسمك؟") كان بيتبلع
# كإجابة على السؤال القديم.

def test_stale_pending_decision_does_not_swallow_next_session(monkeypatch, tmp_path):
    _run_session(["جارفيس",
                  "قرر بنفسك لـ موقع مقاولات في أبوظبي خدمات انترلوك ودهانات فلل",
                  "نفّذ الخطة", "اخرج"], monkeypatch, tmp_path)
    out = _run_session(["جارفيس", "ما اسمك؟", "اخرج"], monkeypatch, tmp_path)
    assert "أنا جارفيس" in out


# ---------- 5) الفريق: الفشل بيتقال مرة واحدة بس ----------

def test_team_failure_said_once_not_repeated():
    # v4: مهمة الموقع بقت بتنجح وبتبني موقع حقيقي (شوف test_fixes_v4) —
    # فالفشل اللي بيتقال مرة واحدة بقى بيتختبر بمهمة شرح مفيش ليها
    # إجابة في المعرفة (خطوة باحث واحدة، فالسطر بيظهر مرة واحدة بس).
    plan = plan_task("اشرح نظرية الزمكان الكمومي المقلوب")
    result = run_team(plan)
    assert "النمط مش معروف" not in result["result"]
    assert "هيكل فاضي" not in result["result"]
    # سطر الفشل الواضح يظهر مرة واحدة بالظبط في سجل الفريق.
    assert sum(1 for e in result["log"]
               if "مفيش إجابة جاهزة" in e["result"]) == 1
    # ولا سطر مكرر بالظبط في النتيجة.
    lines = [ln for ln in result["result"].split("\n") if ln.strip()]
    assert len(lines) == len(set(lines))
