# tests/test_neural_net.py — اختبارات الشبكة العصبية (مصنّف النوايا)
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# الشبكة هنا MLP صغيرة بـ NumPy — مش LLM، والاختبارات بتأكد السلوك ده بس.
# قاعدة ذهبية (H5): النماذج والسجلات كلها في tmp_path — عمرها ما بتكتب
# في neural_net/model.npz الحقيقي ولا في logs/learning_log.csv الحقيقي،
# وLOG_PATH بيرجع لوضعه بعد كل اختبار (monkeypatch).

import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
import neural_net.retrain as retrain_mod  # noqa: E402
from neural_net.model import (build_vocab, load_model, predict_intent,  # noqa: E402
                              text_to_vector)
from neural_net.train import load_examples, train_from_examples  # noqa: E402
from neural_net.retrain import load_log_examples, main as retrain_main  # noqa: E402
from skills import learn_skill  # noqa: E402


def test_training_runs_and_saves_model(tmp_path):
    texts, intents = load_examples()
    assert len(texts) >= 50, f"expected 50+ examples, got {len(texts)}"
    # H7: كل intent لازم يكون عنده 3 أمثلة على الأقل.
    from collections import Counter
    counts = Counter(intents)
    assert min(counts.values()) >= 3, f"thin intents: {counts}"
    out = tmp_path / "model.npz"
    train_acc, test_acc, n = train_from_examples(texts, intents, out=str(out))
    assert out.exists()
    assert train_acc >= 0.9, f"training accuracy too low: {train_acc}"
    assert 0.0 <= test_acc <= 1.0, f"test accuracy out of range: {test_acc}"
    assert n == len(texts)


def test_prediction_works_on_paraphrases(tmp_path):
    texts, intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(texts, intents, out=str(out))
    # صياغات شبه التدريب بس مش حرفية — لازم تتفهم
    intent, conf = predict_intent("شغل يوتيوب", path=str(out))
    assert intent == "open_youtube" and conf >= 0.5
    intent, conf = predict_intent("الساعة كام", path=str(out))
    assert intent == "tell_time" and conf >= 0.5
    # كلام غريب تمامًا — لازم ميتخمنش
    intent, conf = predict_intent("كلام غريب تماما ززز", path=str(out))
    assert intent is None and conf == 0.0


def test_prediction_without_model_returns_none(tmp_path):
    intent, conf = predict_intent("افتح يوتيوب", path=str(tmp_path / "no-model.npz"))
    assert intent is None and conf == 0.0


def test_load_model_without_pickle():
    # H3: النموذج الحالي لازم يتحمّل بـ allow_pickle=False،
    # والكود مش لازم يحتوي allow_pickle=True أبدًا.
    import neural_net.model as model_mod
    source = open(model_mod.__file__, encoding="utf-8").read()
    assert "allow_pickle=True" not in source
    assert "allow_pickle=False" in source
    loaded = load_model()
    assert loaded is not None, "real model.npz must still load with allow_pickle=False"
    model, vocab, intents = loaded
    assert len(vocab) >= 69 and len(intents) == 14


def test_vocab_and_vector():
    vocab = build_vocab(["افتح يوتيوب", "open youtube"])
    assert "يوتيوب" in vocab and "youtube" in vocab
    vec = text_to_vector("افتح يوتيوب", vocab)
    assert vec.sum() == 2


def test_retrain_from_log_works(tmp_path):
    # سجل فيه تصحيح: أحمد صحح إن "شغل التلفزيون" قصده يوتيوب (مثال للاختبار)
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        w.writerow(["2026-11-28T07:00:00", "شغل يوتيوب بسرعة", "unknown", "no", "open_youtube"])
        w.writerow(["2026-11-28T07:01:00", "الساعة كام دلوقتي", "tell_time", "yes", ""])
    texts, intents = load_log_examples(str(log))
    assert len(texts) == 2
    assert intents[0] == "open_youtube"  # التصحيح بيتاخد
    # إعادة التدريب في tmp بس — مش على model.npz الحقيقي.
    out = tmp_path / "retrained.npz"
    acc, n = retrain_main(log_path=str(log), out=str(out))
    assert out.exists()
    assert n >= 50 and acc >= 0.8


def test_retrain_filters_command_and_rejected_rows(tmp_path):
    # H4: فئة "command" الوهمية والأوامر المرفوضة ميدخلوش التدريب أبدًا.
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        w.writerow(["2026-11-28T07:00:00", "الساعة كام", "command", "yes", ""])
        w.writerow(["2026-11-28T07:01:00", "امسح ملف x.txt", "delete_file", "no", ""])
        w.writerow(["2026-11-28T07:02:00", "شغل يوتيوب", "unknown", "yes", ""])
        w.writerow(["2026-11-28T07:03:00", "الساعة كام دلوقتي", "tell_time", "yes", ""])
    texts, intents = load_log_examples(str(log))
    assert texts == ["الساعة كام دلوقتي"]
    assert intents == ["tell_time"]
    out = tmp_path / "retrained.npz"
    acc, n = retrain_main(log_path=str(log), out=str(out))
    _, _, saved_intents = load_model(str(out))
    assert "command" not in saved_intents, "poisoned 'command' class leaked into the model!"


def test_retrain_backs_up_old_model(tmp_path):
    # H4: قبل الكتابة فوق النموذج لازم نسخة احتياطية بطابع زمني.
    texts, intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(texts, intents, out=str(out))
    log = tmp_path / "empty.csv"
    log.write_text("timestamp,text,intent,success,corrected_intent\n", encoding="utf-8")
    retrain_main(log_path=str(log), out=str(out))
    backups = [p for p in tmp_path.iterdir() if p.name.startswith("model.npz.bak.")]
    assert len(backups) == 1, f"expected one timestamped backup, got {backups}"
    assert load_model(str(backups[0])) is not None, "backup must be a loadable model"


def test_retrain_keeps_old_model_when_new_is_worse(tmp_path, monkeypatch):
    # H4: لو النموذج الجديد أسوأ من القديم على الأمثلة الأصلية، القديم يفضل.
    texts, intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(texts, intents, out=str(out))
    old_w1 = np.load(str(out))["W1"].copy()
    log = tmp_path / "empty.csv"
    log.write_text("timestamp,text,intent,success,corrected_intent\n", encoding="utf-8")

    def bad_train(texts_, intents_, out=None, **kw):
        # مدرب متعمد سيئ: نموذج عشوائي من غير تدريب.
        from neural_net.model import MLP, save_model
        vocab = build_vocab(texts_)
        uniq = sorted(set(intents_))
        save_model(MLP(len(vocab), 16, len(uniq)), vocab, uniq, out)
        return 0.0, 0.0, len(texts_)

    monkeypatch.setattr(retrain_mod, "train_from_examples", bad_train)
    acc, n = retrain_main(log_path=str(log), out=str(out))
    new_w1 = np.load(str(out))["W1"]
    assert np.array_equal(old_w1, new_w1), "worse model overwrote the good one!"
    assert acc >= 0.8, "returned accuracy should be the old model's"


def test_retrain_with_empty_log_still_trains(tmp_path):
    log = tmp_path / "empty.csv"
    log.write_text("timestamp,text,intent,success,corrected_intent\n", encoding="utf-8")
    out = tmp_path / "retrained.npz"
    acc, n = retrain_main(log_path=str(log), out=str(out))
    assert out.exists()
    assert n >= 50 and acc >= 0.8


def test_jarvis_logs_every_command(tmp_path, monkeypatch):
    # H5: LOG_PATH بيرجع لوضعه بعد الاختبار (monkeypatch) مش تعيين مباشر.
    log = tmp_path / "logs" / "learning_log.csv"
    monkeypatch.setattr(jarvis, "LOG_PATH", str(log))
    jarvis.log_event("افتح يوتيوب", "open_youtube", True)
    jarvis.log_event("سؤال غريب", "unknown", False)
    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    assert len(rows) == 2
    assert rows[0]["intent"] == "open_youtube" and rows[0]["success"] == "yes"
    assert rows[1]["success"] == "no"


def test_jarvis_uses_neural_net_for_paraphrase(capsys, tmp_path, monkeypatch):
    # درّب النموذج في tmp الأول، وبعدين جارفيس لازم يفهم "شغل يوتيوب"
    # (مش مكتوبة حرفيًا في أوامر commands.py) عن طريق الشبكة.
    texts, intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(texts, intents, out=str(out))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "logs" / "learning_log.csv"))
    monkeypatch.setattr(jarvis, "predict_intent",
                        lambda text: predict_intent(text, path=str(out)))
    inputs = iter(["جارفيس", "شغل يوتيوب", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out_text = capsys.readouterr().out
    assert "الشبكة فهمت قصدك" in out_text
    assert "open_youtube" in out_text


def test_learned_skill_is_registered_in_tools_json(tmp_path, monkeypatch):
    # H6: المهارة المتعلمة لازم تتسجل في tools.json، مش في ملف منفصل بس.
    monkeypatch.setattr(learn_skill, "HERE", str(tmp_path))
    registry = tmp_path / "tools.json"
    registry.write_text(json.dumps({"tools": []}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(learn_skill, "REGISTRY", str(registry))

    class _Result:
        returncode = 0

    monkeypatch.setattr(learn_skill.subprocess, "run", lambda *a, **k: _Result())
    ok = learn_skill.handle_learn_request("اتعلم مهارة صور", "ar", lambda prompt="": "نعم")
    assert ok is True
    assert (tmp_path / "pillow.json").exists(), "skill file was not saved"
    tools = json.loads(registry.read_text(encoding="utf-8"))["tools"]
    assert any(t.get("library") == "Pillow" for t in tools), "skill was not registered in tools.json"
    assert learn_skill.find_in_registry("اتعلم مهارة صور") is not None


def test_find_in_registry_searches_learned_skill_files(tmp_path, monkeypatch):
    # H6 (البديل): حتى لو tools.json متحدثش، البحث بيلاقي skills/*.json.
    monkeypatch.setattr(learn_skill, "HERE", str(tmp_path))
    registry = tmp_path / "tools.json"
    registry.write_text(json.dumps({"tools": []}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(learn_skill, "REGISTRY", str(registry))
    (tmp_path / "pillow.json").write_text(
        json.dumps({"name": "صور", "library": "Pillow"}, ensure_ascii=False), encoding="utf-8")
    found = learn_skill.find_in_registry("اتعلم مهارة صور")
    assert found is not None and found.get("library") == "Pillow"
