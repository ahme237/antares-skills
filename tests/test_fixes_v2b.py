# tests/test_fixes_v2b.py — اختبارات إصلاحات REVIEW-v2 (الجولة B)
# V2-H2 (فلتر أسرار الذاكرة) + V2-M7 (تسميم إعادة التدريب) +
# V2-M5 (حقن CSV في سجل التعلم).
# بتشتغل بـ pytest:  python -m pytest tests/test_fixes_v2b.py -q
# قاعدة ذهبية (H5): النماذج والسجلات كلها في tmp_path — عمرها ما بتكتب
# في neural_net/model.npz الحقيقي ولا في logs/learning_log.csv الحقيقي.

import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
import memory as memory_mod  # noqa: E402
import neural_net.retrain as retrain_mod  # noqa: E402
from memory import Memory  # noqa: E402
from neural_net.retrain import (  # noqa: E402
    ALLOWED_INTENTS, _allowed_intents, _split_log_heldout, accuracy_on,
    load_log_examples, main as retrain_main)
from neural_net.train import load_examples, train_from_examples  # noqa: E402


def _mem(tmp_path):
    return Memory(str(tmp_path / "memory.json"))


# ---------- V2-H2: كل تجاوز مؤكد في المراجعة لازم يترفض ----------

# (نص، سبب الرفض) — الأشكال السبعة من REVIEW-v2 §V2-H2 + بادئات التوكنات.
REJECTED_SECRETS = [
    ("افتكر السر بتاعي هو hunter2", "السر العربية العارية"),
    ("افتكر الباس بتاعي هو hunter2", "الباس العاري"),
    ("افتكر my pass is hunter2", "pass الإنجليزية العارية"),
    ("افتكر كلمه السر بتاعتي هي qwerty", "كلمه السر بالهاء بدل التاء المربوطة"),
    ("افتكر رقمي السري هو 1234", "رقمي السري"),
    ("افتكر 9f86d081884c7d65", "توكن عالي الإنتروبيا بلا أي تسمية"),
    ("افتكر الكود بتاعي هو AB12CD34EF56", "قيمة بعد (هو) شكلها توكن"),
    ("افتكر سكريت كود sk-abcdefgh12345678", "بادئة sk-"),
    ("افتكر توكن ghp_abcdefghij1234567890", "بادئة ghp_"),
    ("افتكر توكن gho_abcdefghij1234567890", "بادئة gho_"),
    ("افتكر مفتاح AWS بتاعي AKIAIOSFODNN7EXAMPLE", "بادئة AKIA"),
    ("افتكر توكن xoxb-1234567890ab", "بادئة xox-"),
    ("افتكر credentials بتاعتي في الملف", "credentials"),
]


def test_h2_each_review_bypass_is_rejected(tmp_path):
    mem = _mem(tmp_path)
    for text, why in REJECTED_SECRETS:
        assert Memory.looks_secret(text) is True, f"not rejected ({why}): {text}"
        ok, _ = mem.remember(text)
        assert ok is False, f"secret was stored ({why}): {text}"
    assert mem.recall() == [], "no secret may reach memory.json"


def test_h2_split_across_two_messages_is_a_known_residual_risk(tmp_path):
    # قيد صادق موثّق في memory.py: تقسيم السر على رسالتين مش بيتكشف —
    # الأجزاء القصيرة لوحدها شكلها نص عادي، ورفض أي سلسلة قصيرة كان
    # هيمنع كلام عادي كتير. اللي مضمون: أي جزء لوحده شكله توكن بيترفض.
    assert Memory.looks_secret("افتكر أول جزء: AB12") is False
    assert Memory.looks_secret("افتكر تاني جزء: CD34") is False
    assert Memory.looks_secret("افتكر أول جزء: 9f86d081884c7d65") is True
    assert Memory.looks_secret("افتكر تاني جزء: ghp_abcdefghij1234567890") is True


def test_h2_ordinary_arabic_still_passes(tmp_path):
    mem = _mem(tmp_path)
    ok, _ = mem.remember("افتكر إني بحب البرمجة")
    assert ok is True, "ordinary sentence must not be rejected"
    ok, _ = mem.remember("افتكر إني بذاكر بايثون من قناة الزيرو")
    assert ok is True
    # إيجابيات كاذبة لازم تتمنع: كلمة إنجليزية طويلة بلا أرقام،
    # وتاريخ بعد ":"، و"سريع"/"السرية" (مش "سري"/"السر").
    for text in ("افتكر كلمة internationalization معناها التدويل",
                 "افتكر تاريخ الامتحان: 2026-12-15",
                 "افتكر إني سريع في الكتابة",
                 "افتكر السرية مهمة في الشغل"):
        assert Memory.looks_secret(text) is False, f"false positive: {text}"


def test_h2_plaintext_warning_is_documented():
    # V2-L10: memory.json نص صريح بلا تشفير — لازم يتقال صراحة في الكود
    # (رأس الملف تعليقات، فالفحص على نص المصدر مش __doc__).
    source = open(memory_mod.__file__, encoding="utf-8").read()
    assert "PLAINTEXT" in source
    assert "بلا أي تشفير" in source


# ---------- V2-M7: قايمة نوايا صلبة + تحقق محتجز ----------

EXPECTED_INTENTS = {
    "answer_question", "change_settings", "delete_file", "install_program",
    "list_sites", "new_site", "open_blog", "open_chrome", "open_google",
    "open_youtube", "screenshot", "tell_date", "tell_time", "volume_up",
}


def test_m7_allowed_intents_are_hardcoded_not_csv_derived():
    assert set(ALLOWED_INTENTS) == EXPECTED_INTENTS
    assert set(_allowed_intents()) == EXPECTED_INTENTS
    for bad in ("command", "unknown", "fake_intent_xyz", "new_intent_from_csv"):
        assert bad not in _allowed_intents()


def test_m7_log_with_novel_intent_name_is_rejected(tmp_path):
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        w.writerow(["2026-11-28T08:00:00", "افتح يوتيوب", "unknown", "no", "brand_new_intent"])
        w.writerow(["2026-11-28T08:01:00", "الساعة كام", "tell_time", "yes", ""])
    texts, intents = load_log_examples(str(log))
    assert texts == ["الساعة كام"] and intents == ["tell_time"]


def test_m7_heldout_split_is_disjoint_and_deterministic():
    texts = [f"نص {i}" for i in range(10)]
    intents = ["tell_time"] * 10
    tr_t, tr_i, h_t, h_i = _split_log_heldout(texts, intents)
    assert h_t and len(tr_t) + len(h_t) == 10
    assert not set(h_t) & set(tr_t), "held-out must not leak into training"
    again = _split_log_heldout(texts, intents)
    assert (tr_t, h_t) == (again[0], again[2]), "split must be reproducible"
    # مثال واحد لوحده مبيتحجزش (لو اتحجز مش هيدخل التدريب أصلًا).
    assert _split_log_heldout(["x"], ["tell_time"])[2] == []


def _write_log(tmp_path, rows):
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        for i, (t, ii) in enumerate(rows):
            w.writerow([f"2026-11-28T08:{i:02d}:00", t, ii, "yes", ""])
    return str(log)


# صياغات شرعية قريبة من الأمثلة الأصلية (مش حرفية) — النموذج القديم
# بيفهمها صح، ومش موجودة حرفيًا في intents.csv.
LEGIT_LOG_ROWS = [
    ("الساعة كام دلوقتي", "tell_time"),
    ("شغل يوتيوب بسرعة", "open_youtube"),
    ("افتح يوتيوب دلوقتي", "open_youtube"),
    ("افتح جوجل بسرعة", "open_google"),
    ("خد سكرين شوت دلوقتي", "screenshot"),
    ("الساعة كام يا جارفيس", "tell_time"),
    ("شغل كروم بسرعة", "open_chrome"),
    ("افتح موقع جوجل", "open_google"),
]


def test_m7_legit_retrain_still_accepted(tmp_path):
    # سجل شرعي: النموذج الجديد لازم يتقبل ويتحفظ.
    base_texts, base_intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(base_texts, base_intents, out=str(out))
    log = _write_log(tmp_path, LEGIT_LOG_ROWS)
    acc, n = retrain_main(log_path=log, out=str(out))
    assert os.path.exists(str(out))
    assert acc >= 0.8 and n >= 50


def test_m7_heldout_gate_refuses_poisoned_model(tmp_path, capsys, monkeypatch):
    # تسميم يستهدف أمثلة السجل المحتجزة بس: النموذج الجديد بيفضل
    # ممتاز على الأمثلة الأصلية (100%) لكنه بيقع على المحتجزة (0%) —
    # البوابة القديمة (الأصلية بس) كانت هتقبله؛ البوابة الجديدة لازم ترفضه.
    base_texts, base_intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(base_texts, base_intents, out=str(out))
    old_w1 = np.load(str(out))["W1"].copy()
    log = _write_log(tmp_path, LEGIT_LOG_ROWS)
    lt, li = load_log_examples(log)
    _, _, held_t, held_i = _split_log_heldout(lt, li)
    assert held_t, "this test needs held-out log examples"
    assert accuracy_on(str(out), held_t, held_i) == 1.0, \
        "old model must get the held-out examples right for the gate to bite"

    real_train = train_from_examples

    def poisoned_train(t_, i_, out=None, **kw):
        # علّم النموذج الجديد إن نصوص المحتجزة معناها نية غلط (5 نسخ).
        extra_t, extra_i = [], []
        for ht, hi in zip(held_t, held_i):
            wrong = "tell_time" if hi == "screenshot" else "screenshot"
            extra_t += [ht] * 5
            extra_i += [wrong] * 5
        return real_train(list(t_) + extra_t, list(i_) + extra_i, out=out, **kw)

    monkeypatch.setattr(retrain_mod, "train_from_examples", poisoned_train)
    acc, _ = retrain_main(log_path=log, out=str(out))
    printed = capsys.readouterr().out
    assert "أمثلة السجل المحتجزة" in printed
    assert "تسميم محتمل" in printed
    assert acc == 1.0, "refusal must return the old model's accuracy"
    assert np.array_equal(old_w1, np.load(str(out))["W1"]), \
        "poisoned model must not overwrite the good one"


# ---------- V2-M5: تعقيم حقن CSV ----------

def test_m5_log_event_prefixes_formula_fields(tmp_path, monkeypatch):
    log = tmp_path / "logs" / "learning_log.csv"
    monkeypatch.setattr(jarvis, "LOG_PATH", str(log))
    jarvis.log_event("=cmd|' /C calc'!A0", "unknown", False)
    jarvis.log_event("+2+2", "unknown", False)
    jarvis.log_event("-2+2", "unknown", False)
    jarvis.log_event("@SUM(A1:A5)", "unknown", False)
    jarvis.log_event("|calc", "unknown", False)
    jarvis.log_event("%0a=cmd", "unknown", False)
    jarvis.log_event("  =cmd", "unknown", False)   # مسافات بادئة
    jarvis.log_event("\t@cmd", "unknown", False)   # تبويب بادئ
    jarvis.log_event("افتح يوتيوب", "open_youtube", True)  # نص عادي بلا تعديل
    jarvis.log_event("نص عادي", "=bad_intent", True)  # خانة النية كمان بتتعقم
    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    assert len(rows) == 10
    for row in rows[:8]:
        assert row["text"].startswith("'"), f"formula not neutralised: {row['text']!r}"
        assert row["text"][1:].lstrip(" \t").startswith(("=", "+", "-", "@", "|", "%"))
    assert rows[8]["text"] == "افتح يوتيوب", "ordinary text must stay untouched"
    assert rows[8]["intent"] == "open_youtube"
    assert rows[9]["intent"] == "'=bad_intent"
