# tests/test_neural_net.py — اختبارات الشبكة العصبية (مصنّف النوايا)
# بتشتغل بـ pytest:  python -m pytest tests/ -v
# الشبكة هنا MLP صغيرة بـ NumPy — مش LLM، والاختبارات بتأكد السلوك ده بس.

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from neural_net.model import build_vocab, predict_intent, text_to_vector  # noqa: E402
from neural_net.train import load_examples, train_from_examples  # noqa: E402
from neural_net.retrain import load_log_examples, main as retrain_main  # noqa: E402


def test_training_runs_and_saves_model(tmp_path):
    texts, intents = load_examples()
    assert len(texts) >= 40, f"expected 40+ examples, got {len(texts)}"
    out = tmp_path / "model.npz"
    acc, n = train_from_examples(texts, intents, out=str(out))
    assert out.exists()
    assert acc >= 0.8, f"training accuracy too low: {acc}"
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
    # إعادة التدريب من السجل لازم تشتغل وتطلع دقة
    acc, n = retrain_main(log_path=str(log))
    assert n >= 40 and acc >= 0.8


def test_retrain_with_empty_log_still_trains(tmp_path):
    log = tmp_path / "empty.csv"
    log.write_text("timestamp,text,intent,success,corrected_intent\n", encoding="utf-8")
    acc, n = retrain_main(log_path=str(log))
    assert n >= 40 and acc >= 0.8


def test_jarvis_logs_every_command(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "logs" / "learning_log.csv"
    jarvis.LOG_PATH = str(log)
    jarvis.log_event("افتح يوتيوب", "open_youtube", True)
    jarvis.log_event("سؤال غريب", "unknown", False)
    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    assert len(rows) == 2
    assert rows[0]["intent"] == "open_youtube" and rows[0]["success"] == "yes"
    assert rows[1]["success"] == "no"


def test_jarvis_uses_neural_net_for_paraphrase(capsys, tmp_path, monkeypatch):
    # درّب النموذج الأول، وبعدين جارفيس لازم يفهم "شغل يوتيوب"
    # (مش مكتوبة حرفيًا في أوامر commands.py) عن طريق الشبكة.
    texts, intents = load_examples()
    train_from_examples(texts, intents)  # بيحفظ في neural_net/model.npz
    monkeypatch.chdir(tmp_path)
    inputs = iter(["جارفيس", "شغل يوتيوب", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "الشبكة فهمت قصدك" in out
    assert "open_youtube" in out
