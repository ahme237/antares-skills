# neural_net/retrain.py — إعادة التدريب من سجل الاستخدام
# الفكرة (حلقة التعلّم — learning loop):
#   1. جارفيس بيسجّل كل أمر في logs/learning_log.csv:
#      الوقت، نص الأمر، النية اللي فهمها، نجح ولا لأ، والتصحيح لو أحمد صحّحه.
#   2. retrain.py بيقرأ السجل + الأمثلة الأصلية في data/intents.csv،
#      وبيدرّب النموذج من جديد على الاتنين مع بعض.
#   3. النموذج الجديد بيحل محل القديم في neural_net/model.npz.
# بصراحة: ده بيحسّن مصنّف النوايا بس — مش بيعيد كتابة نفسه،
# ومش بيبقى LLM، ومش بيتعلم من غير أمثلة وتصحيح من أحمد.
#
# التشغيل من مجلد jarvis-v1:
#   python -m neural_net.retrain

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_net.train import load_examples, train_from_examples  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG_PATH = os.path.join(ROOT, "logs", "learning_log.csv")


def load_log_examples(log_path=None):
    """يقرأ السجل ويرجّع أمثلة (text, intent):
    لو فيه تصحيح (corrected_intent) بناخده، غير كده بناخد النية الأصلية
    بس لو النجاح كان yes. الصفوف الفاشلة من غير تصحيح بنتجاهلها."""
    path = log_path or LOG_PATH
    texts, intents = [], []
    if not os.path.exists(path):
        return texts, intents
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            text = (row.get("text") or "").strip()
            corrected = (row.get("corrected_intent") or "").strip()
            intent = (row.get("intent") or "").strip()
            success = (row.get("success") or "").strip().lower()
            if not text:
                continue
            if corrected:
                texts.append(text)
                intents.append(corrected)
            elif success in ("yes", "نعم") and intent and intent != "unknown":
                texts.append(text)
                intents.append(intent)
    return texts, intents


def main(log_path=None):
    base_texts, base_intents = load_examples()
    log_texts, log_intents = load_log_examples(log_path)
    print(f"أمثلة أصلية: {len(base_texts)} — أمثلة من السجل: {len(log_texts)}")
    if not log_texts:
        print("السجل لسه فاضي أو مفيهوش أمثلة صالحة — هدرّب من الأمثلة الأصلية بس.")
    acc, n = train_from_examples(base_texts + log_texts, base_intents + log_intents)
    print(f"أعدت التدريب على {n} مثال. دقة التدريب: {acc:.0%}")
    return acc, n


if __name__ == "__main__":
    main()
