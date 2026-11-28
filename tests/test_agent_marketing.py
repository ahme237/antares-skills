# tests/test_agent_marketing.py — مخ الوكلاء المبني من الصفر + وكيل التسويق
# القوي + المنافسين + الميزانية + القرار الذاتي.
# كل اختبار بيأكد سلوك حقيقي، مش مجرد "الكود موجود".
# بتشتغل بـ pytest: python -m pytest tests/ -q

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from agent.planner import format_plan, plan_task  # noqa: E402
from agent.router import decide, route  # noqa: E402
from agent.team import review_result, run_team  # noqa: E402
from marketing.budget import competition_score, plan_budget  # noqa: E402
from marketing.campaign import format_campaign, plan_campaign  # noqa: E402
from marketing.competitors import analyze_competitor  # noqa: E402
from marketing.copy import format_ad, generate_ad  # noqa: E402
from marketing.email import format_email, marketing_email  # noqa: E402
from marketing.seo import format_seo, seo_keywords  # noqa: E402
from marketing.social import format_post, social_post  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run_session(inputs, monkeypatch, tmp_path):
    """جلسة جارفيس كاملة بإدخالات مكتوبة — السجل بيروح لملف مؤقت."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "log.csv"))
    monkeypatch.setattr(jarvis, "_LLM", None)
    monkeypatch.delenv("JARVIS_LLM_ENABLED", raising=False)
    it = iter(inputs)
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        jarvis.main(input_func=lambda prompt="": next(it))
    return buf.getvalue()


# ---------- المخطط (planner) ----------

def test_planner_marketing_task_has_steps_and_marketer():
    plan = plan_task("اعمل حملة تسويقية لمطعم")
    assert plan["type"] == "marketing"
    assert len(plan["steps"]) >= 3
    assert "marketer" in plan["agents"]
    assert "researcher" in plan["agents"]
    assert "reviewer" in plan["agents"]
    text = format_plan(plan)
    assert "مطعم" in text
    assert "نفّذ الخطة" in text


def test_planner_code_task_has_coder():
    plan = plan_task("اكتب دالة تجمع الأرقام الزوجية")
    assert plan["type"] == "code"
    assert "coder" in plan["agents"]
    assert len(plan["steps"]) >= 3


def test_planner_unknown_task_falls_back_to_general():
    plan = plan_task("اعمل حاجة حلوة")
    assert plan["type"] == "general"
    assert len(plan["steps"]) >= 3
    assert "reviewer" in plan["agents"]


# ---------- الفريق (team) ----------

def test_team_runs_marketing_plan_end_to_end():
    plan = plan_task("اعمل حملة تسويقية لمطعم")
    result = run_team(plan)
    assert "مطعم" in result["result"]
    agents = [e["agent"] for e in result["log"]]
    assert "marketer" in agents
    assert "reviewer" in agents
    assert result["reviewed"] is True


def test_reviewer_rejects_empty_and_forbidden():
    ok, issues = review_result("", "اعمل حملة لمطعم")
    assert ok is False
    ok, issues = review_result("حملة لمطعم بخصم كبير", "اعمل حملة لمطعم")
    assert ok is True
    ok, issues = review_result("شغّل os.system('rm')", "اعمل حملة لمطعم")
    assert ok is False


# ---------- التسويق ----------

def test_campaign_plan_has_audience_channels_budget():
    plan = plan_campaign("مطعم")
    assert plan["product"] == "مطعم"
    assert plan["audience"]
    assert len(plan["channels"]) >= 2
    total = sum(e["percent"] for e in plan["budget_split"])
    assert total == 100
    assert "مطعم" in format_campaign(plan)
    assert len(plan["timeline"]) == 4


def test_campaign_with_budget_splits_amounts():
    plan = plan_campaign("مطعم", budget=1000)
    assert sum(e["amount"] for e in plan["budget_split"]) == 1000


def test_ad_copy_all_styles_mention_product():
    for style in ("friendly", "urgent", "luxury", "discount"):
        ad = generate_ad("مطعم", style)
        assert len(ad["headlines"]) == 5
        assert all("مطعم" in h for h in ad["headlines"])
        assert "مطعم" in ad["description"]
        assert ad["cta"]
        assert "مطعم" in format_ad(ad)


def test_social_posts_per_platform():
    for platform in ("facebook", "instagram", "tiktok", "whatsapp"):
        post = social_post("مطعم", platform)
        assert "مطعم" in post["text"]
        assert post["platform"] == platform
        assert "مطعم" in format_post(post)
    assert len(social_post("مطعم", "whatsapp")["hashtags"]) == 0
    assert len(social_post("مطعم", "instagram")["hashtags"]) >= 3


def test_seo_keywords_title_meta():
    result = seo_keywords("مطعم")
    assert len(result["keywords"]) >= 10
    assert "مطعم" in result["keywords"][0]
    assert "مطعم" in result["title"]
    assert "مطعم" in result["meta"]
    assert "مطعم" in format_seo(result)


def test_marketing_email_subjects_and_body():
    email = marketing_email("مطعم")
    assert len(email["subjects"]) == 3
    assert all("مطعم" in s for s in email["subjects"])
    assert "مطعم" in email["body"]
    assert "مطعم" in format_email(email)


# ---------- المنافسين + الميزانية ----------

def test_competitor_analysis_extracts_keywords_and_gaps():
    text = "خصم 30% على كل المحلات وتوصيل مجاني داخل أبوظبي — أكبر مول أونلاين في الإمارات"
    analysis = analyze_competitor(text, "مول منافس")
    assert "خصم" in analysis["keywords"]
    assert "مول" in analysis["keywords"]
    assert "أبوظبي" in analysis["keywords"]
    assert any("خصم" in o for o in analysis["offers"])
    assert any("توصيل مجاني" in o for o in analysis["offers"])
    # مفيش ضمان مذكور في النص — لازم يطلع كفجوة.
    assert any("ضمان" in g for g in analysis["gaps"])


def test_budget_planner_starts_low():
    plan = plan_budget("مطعم")
    assert plan["starting_budget"] <= 500
    assert plan["starting_budget"] == 500


def test_budget_reinvests_100_percent_of_profit():
    plan = plan_budget("موقع مول", keywords=["مول أبوظبي", "عروض مولات"],
                       monthly_profit=1000, reinvest_pct=100,
                       target_budget=5000)
    assert plan["months"][0]["budget"] == 1500  # 500 + 1000
    assert plan["reached_target"] is True
    assert len(plan["months"]) == 5  # 1500، 2500، 3500، 4500، 5500


def test_competition_score_long_tail_is_lower():
    assert competition_score("مطعم") == 9
    assert competition_score("مول أبوظبي") == 5
    assert competition_score("عروض مولات أبوظبي 2026") == 3


# ---------- الموجّه + صانع القرار ----------

def test_router_picks_marketer_for_marketing():
    result = route("اعمل حملة تسويقية لمطعم")
    assert result["agent"] == "marketer"


def test_router_picks_coder_for_code():
    result = route("اشرح الكود في demo/sample.py")
    assert result["agent"] == "coder"


def test_router_unknown_is_honest():
    result = route("xyzqqq wwwqq")
    assert result["agent"] == "unknown"
    assert "مش عارف" in result["reason"]


def test_decider_asks_budget_question_when_missing():
    # تغيّر السلوك في FIXES-v3: الميزانية بقت افتراض معلن
    # ("زي المنافسين أو أقل منهم") مش سؤال بيوقّف الشغل.
    # الجمهور لسه بيتسأل عنه لما مفيش مكان مذكور في المهمة.
    decision = decide("اعمل حملة تسويقية كاملة لمطعم")
    assert decision["mode"] == "team"
    assert not any("الميزانية" in q for _key, q in decision["questions"])
    assert any("الميزانية" in a for _key, a in decision["inferred"])
    assert any("الجمهور" in q for _key, q in decision["questions"])


def test_decider_team_vs_single_agent():
    team = decide("اعمل حملة تسويقية كاملة لمطعم")
    assert team["mode"] == "team"
    single = decide("اكتب إعلان لمطعم")
    assert single["mode"] == "single"
    assert single["agent"] == "marketer"


def test_decider_quick_question():
    decision = decide("الساعة كام")
    assert decision["mode"] == "quick"
    assert decision["questions"] == []


# ---------- المعرفة التسويقية ----------

def test_marketing_knowledge_has_20_pairs():
    pairs = jarvis.load_marketing_knowledge()
    assert len(pairs) == 20, f"expected 20 marketing Q&As, got {len(pairs)}"
    assert any("4Ps" in q for q, _ in pairs)
    assert any("AIDA" in q for q, _ in pairs)


def test_marketing_question_answered_from_knowledge():
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 86
    answer = jarvis.find_answer(pairs, "ما هي عناصر المزيج التسويقي 4Ps؟")
    assert answer is not None
    assert "المنتج" in answer


# ---------- جلسات جارفيس ----------

def test_jarvis_plan_and_execute_marketing(capsys, monkeypatch, tmp_path):
    out = _run_session(["جارفيس", "خطط لـ حملة تسويقية لمطعم",
                        "نفّذ الخطة", "اخرج"], monkeypatch, tmp_path)
    assert "خطة" in out
    assert "مطعم" in out
    assert "marketer" in out
    assert "reviewer" in out


def test_jarvis_decide_yourself_asks_and_collects_answers(monkeypatch, tmp_path):
    out = _run_session(["جارفيس", "قرر بنفسك لـ حملة تسويقية لمطعم",
                        "1000 جنيه", "شباب", "مبيعات", "شهر", "اخرج"],
                       monkeypatch, tmp_path)
    assert "قراري" in out
    assert "الميزانية" in out
    assert "كملت كل المعلومات" in out


def test_jarvis_competition_plan_cycle(monkeypatch, tmp_path):
    out = _run_session(["جارفيس", "خطط منافسة لـ موقع مول في أبوظبي",
                        "اخرج"], monkeypatch, tmp_path)
    assert "أبوظبي" in out
    assert "500" in out
    assert "إعادة الاستثمار" in out


def test_jarvis_marketing_commands(monkeypatch, tmp_path):
    out = _run_session(["جارفيس", "اكتب إعلان لـ مطعم",
                        "بوست فيسبوك عن مطعم",
                        "كلمات SEO لـ مطعم",
                        "ايميل تسويقي لـ مطعم", "اخرج"],
                       monkeypatch, tmp_path)
    assert "مطعم" in out
    assert "إعلان" in out
    assert "SEO" in out
    assert "إيميل" in out


def test_jarvis_works_with_llm_disabled(monkeypatch, tmp_path):
    out = _run_session(["جارفيس", "حالة الموديل",
                        "إيه هي الشبكة العصبية؟", "اخرج"],
                       monkeypatch, tmp_path)
    assert "مطفي افتراضيًا" in out
    assert "مش عارف الإجابة" in out
    assert "مخ جارفيس هو نظام الوكلاء" in out
