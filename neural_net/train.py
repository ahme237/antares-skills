# neural_net/train.py — تدريب مصنّف النوايا من data/intents.csv
# التشغيل من مجلد jarvis-v1:
#   python -m neural_net.train
# أو: python neural_net/train.py
# الناتج: neural_net/model.npz + تقرير دقة على أمثلة التدريب نفسها.
# ملحوظة صادقة: الدقة هنا على أمثلة التدريب — مش دليل إنه هيفهم أي كلام جديد.

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_net.model import MLP, build_vocab, predict_intent, save_model, text_to_vector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def load_examples(data_path=None):
    """يقرأ أمثلة (text, intent) من ملف CSV."""
    path = data_path or os.path.join(HERE, "data", "intents.csv")
    texts, intents = [], []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("text") and row.get("intent"):
                texts.append(row["text"].strip())
                intents.append(row["intent"].strip())
    return texts, intents


def train_from_examples(texts, intents, epochs=300, lr=0.1, out=None):
    """يدرّب MLP من قوائم نصوص ونوايا، ويحفظ النموذج. يرجّع (دقة التدريب، عدد الأمثلة)."""
    import numpy as np
    vocab = build_vocab(texts)
    unique_intents = sorted(set(intents))
    index = {name: i for i, name in enumerate(unique_intents)}
    X = np.stack([text_to_vector(t, vocab) for t in texts])
    y = np.array([index[i] for i in intents])
    model = MLP(len(vocab), 16, len(unique_intents))
    model.train(X, y, epochs=epochs, lr=lr)
    save_model(model, vocab, unique_intents, out or os.path.join(HERE, "model.npz"))
    preds, _ = model.predict(X)
    acc = float((preds == y).mean())
    return acc, len(texts)


def main():
    texts, intents = load_examples()
    acc, n = train_from_examples(texts, intents)
    print(f"درّبت النموذج على {n} مثال.")
    print(f"دقة التدريب (على نفس الأمثلة): {acc:.0%}")
    print("اتحفظ في neural_net/model.npz — جرّب: python -m neural_net.train وبعدين اسأل جارفيس حاجة مش مكتوبة حرفيًا.")
    # أمثلة سريعة للتحقق
    for q in ("افتح يوتيوب", "الساعة كام", "open chrome"):
        intent, conf = predict_intent(q)
        print(f"  '{q}' -> {intent} ({conf:.0%})")


if __name__ == "__main__":
    main()
