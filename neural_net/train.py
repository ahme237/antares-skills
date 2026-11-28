# neural_net/train.py — تدريب مصنّف النوايا من data/intents.csv
# التشغيل من مجلد jarvis-v1:
#   python -m neural_net.train
# أو: python neural_net/train.py
# الناتج: neural_net/model.npz + تقرير دقة تدريب ودقة اختبار (train/test split).
# ملحوظة صادقة: دقة التدريب لوحدها كانت حفظ مش تعميم (95% قبل التقسيم) —
# دقة الاختبار على أمثلة مشافهاش التدريب هي المقياس الحقيقي.

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_net.model import MLP, build_vocab, predict_intent, save_model, text_to_vector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def load_examples(data_path=None):
    """يقرأ أمثلة (text, intent) من ملف CSV.
    وبيضيف كمان أمثلة أسئلة الأمن السيبراني من data/cyber_intents.csv
    وأمثلة دروس وضع المحاضر من data/lecturer_intents.csv
    (كلها نية answer_question — عشان أسئلة الأمن تروح للمعرفة مش للأوامر)."""
    path = data_path or os.path.join(HERE, "data", "intents.csv")
    texts, intents = [], []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("text") and row.get("intent"):
                texts.append(row["text"].strip())
                intents.append(row["intent"].strip())
    if data_path is None:
        for extra in ("cyber_intents.csv", "lecturer_intents.csv"):
            extra_path = os.path.join(HERE, "data", extra)
            if os.path.exists(extra_path):
                with open(extra_path, encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f):
                        if row.get("text") and row.get("intent"):
                            texts.append(row["text"].strip())
                            intents.append(row["intent"].strip())
    return texts, intents


def split_examples(texts, intents, test_frac=0.2, seed=42):
    """يقسّم الأمثلة train/test — مثال واحد على الأقل من كل intent في الاختبار
    (لو الـ intent فيه مثالين أو أكتر)، عشان دقة الاختبار تبقى تعميم مش حفظ.
    يرجّع ((train_texts, train_intents), (test_texts, test_intents))."""
    import random
    rng = random.Random(seed)
    by_intent = {}
    for t, i in zip(texts, intents):
        by_intent.setdefault(i, []).append((t, i))
    train, test = [], []
    for intent, items in sorted(by_intent.items()):
        items = items[:]
        rng.shuffle(items)
        if len(items) >= 2:
            n_test = max(1, round(len(items) * test_frac))
            n_test = min(n_test, len(items) - 1)
        else:
            n_test = 0
        test.extend(items[:n_test])
        train.extend(items[n_test:])
    rng.shuffle(train)
    rng.shuffle(test)
    return (train, test)


def _fit(texts, intents, vocab, unique_intents, epochs=300, lr=0.1):
    """يدرّب MLP على الأمثلة دي ويرجّع (model, X, y)."""
    import numpy as np
    index = {name: i for i, name in enumerate(unique_intents)}
    X = np.stack([text_to_vector(t, vocab) for t in texts])
    y = np.array([index[i] for i in intents])
    model = MLP(len(vocab), 16, len(unique_intents))
    model.train(X, y, epochs=epochs, lr=lr)
    return model, X, y


def train_from_examples(texts, intents, epochs=500, lr=0.2, out=None):
    """يدرّب MLP من قوائم نصوص ونوايا، ويحفظ النموذج.
    بيقيس دقة التدريب ودقة الاختبار (على أمثلة مشافهاش التدريب) الأول،
    وبعدين بيدرّب النموذج المحفوظ على كل الأمثلة.
    يرجّع (دقة التدريب، دقة الاختبار، عدد الأمثلة)."""
    import numpy as np
    vocab = build_vocab(texts)
    unique_intents = sorted(set(intents))
    (train_pairs, test_pairs) = split_examples(texts, intents)
    train_texts = [t for t, _ in train_pairs]
    train_intents = [i for _, i in train_pairs]
    test_texts = [t for t, _ in test_pairs]
    test_intents = [i for _, i in test_pairs]
    split_model, X_train, y_train = _fit(train_texts, train_intents, vocab, unique_intents, epochs, lr)
    preds, _ = split_model.predict(X_train)
    train_acc = float((preds == y_train).mean())
    if test_texts:
        X_test = np.stack([text_to_vector(t, vocab) for t in test_texts])
        y_test = np.array([unique_intents.index(i) for i in test_intents])
        test_preds, _ = split_model.predict(X_test)
        test_acc = float((test_preds == y_test).mean())
    else:
        test_acc = float("nan")
    # النموذج المحفوظ بيتدرّب على كل الأمثلة (بعد قياس التعميم).
    model, _, _ = _fit(texts, intents, vocab, unique_intents, epochs, lr)
    save_model(model, vocab, unique_intents, out or os.path.join(HERE, "model.npz"))
    return train_acc, test_acc, len(texts)


def main():
    texts, intents = load_examples()
    train_acc, test_acc, n = train_from_examples(texts, intents)
    print(f"درّبت النموذج على {n} مثال.")
    print(f"دقة التدريب (على أمثلة التدريب): {train_acc:.0%}")
    print(f"دقة الاختبار (على أمثلة مشافهاش التدريب): {test_acc:.0%}")
    print("الفرق بينهم هو التعميم الحقيقي — دقة التدريب لوحدها كانت حفظ (95% قبل التقسيم).")
    print("اتحفظ في neural_net/model.npz — جرّب: python -m neural_net.train وبعدين اسأل جارفيس حاجة مش مكتوبة حرفيًا.")
    # أمثلة سريعة للتحقق
    for q in ("افتح يوتيوب", "الساعة كام", "open chrome"):
        intent, conf = predict_intent(q)
        print(f"  '{q}' -> {intent} ({conf:.0%})")


if __name__ == "__main__":
    main()
