# neural_net/model.py — شبكة عصبية صغيرة (MLP) لتصنيف نية الأمر
# بصراحة: دي شبكة حقيقية بس صغيرة جدًا — طبقة مخفية واحدة،
# بتتعلم من أمثلة في data/intents.csv: الكلام ده قصده أنهو أمر؟
# دي مش LLM، ومش بتفهم المعنى زي Muse، ومش بتكتب كود ولا بتفكر.
# هي مصنّف نوايا (intent classifier) — وده أساس التطوير التدريجي:
# كل ما أحمد يستخدم جارفيس ويصحح له، السجل بيكبر والنموذج بيتحسّن.
# مكتبة NumPy بس — مفيش PyTorch ولا TensorFlow.

import os
import re

try:
    import numpy as np
except ImportError:  # noqa: BLE001
    np = None

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "model.npz")


def tokenize(text):
    """يقسّم الكلام لكلمات صغيرة، عربي أو إنجليزي."""
    text = text.lower()
    text = re.sub(r"[^\w\u0600-\u06ff]+", " ", text)
    return [w for w in text.split() if w]


def build_vocab(texts):
    """يبني قاموس الكلمات من كل الأمثلة."""
    vocab = sorted({w for t in texts for w in tokenize(t)})
    return vocab


def text_to_vector(text, vocab):
    """يحوّل جملة لمتجه 0/1: 1 لو الكلمة موجودة في الجملة."""
    if np is None:
        raise ImportError("NumPy is required: pip install numpy")
    vec = np.zeros(len(vocab), dtype=np.float64)
    index = {w: i for i, w in enumerate(vocab)}
    for w in tokenize(text):
        if w in index:
            vec[index[w]] = 1.0
    return vec


def _relu(x):
    return np.maximum(0, x)


def _softmax(x):
    x = x - np.max(x, axis=1, keepdims=True)
    e = np.exp(x)
    return e / np.sum(e, axis=1, keepdims=True)


class MLP:
    """شبكة: دخل (كلمات) -> طبقة مخفية 16 خلية (ReLU) -> خرج (النوايا)."""

    def __init__(self, input_dim, hidden_dim=16, output_dim=1, seed=42):
        rng = np.random.default_rng(seed)
        self.W1 = rng.normal(0, 0.5, (input_dim, hidden_dim))
        self.b1 = np.zeros(hidden_dim)
        self.W2 = rng.normal(0, 0.5, (hidden_dim, output_dim))
        self.b2 = np.zeros(output_dim)

    def forward(self, X):
        h = _relu(X @ self.W1 + self.b1)
        return _softmax(h @ self.W2 + self.b2), h

    def train(self, X, y, epochs=300, lr=0.1):
        """تدريب بسيط: gradient descent على cross-entropy."""
        n = len(X)
        for _ in range(epochs):
            probs, h = self.forward(X)
            # one-hot
            Y = np.zeros_like(probs)
            Y[np.arange(n), y] = 1.0
            # backprop
            dZ = (probs - Y) / n
            dW2 = h.T @ dZ
            db2 = dZ.sum(axis=0)
            dh = dZ @ self.W2.T
            dh[h <= 0] = 0
            dW1 = X.T @ dh
            db1 = dh.sum(axis=0)
            self.W1 -= lr * dW1
            self.b1 -= lr * db1
            self.W2 -= lr * dW2
            self.b2 -= lr * db2
        return self

    def predict(self, X):
        probs, _ = self.forward(X)
        return probs.argmax(axis=1), probs.max(axis=1)


def save_model(model, vocab, intents, path=MODEL_PATH):
    if np is None:
        raise ImportError("NumPy is required: pip install numpy")
    np.savez(path, W1=model.W1, b1=model.b1, W2=model.W2, b2=model.b2,
             vocab=np.array(vocab), intents=np.array(intents))


def load_model(path=MODEL_PATH):
    """يرجّع (model, vocab, intents) أو None لو مفيش نموذج مدرّب لسه."""
    if np is None or not os.path.exists(path):
        return None
    data = np.load(path, allow_pickle=False)
    vocab = list(data["vocab"])
    intents = list(data["intents"])
    model = MLP(len(vocab), model_W2_shape := data["W2"].shape[0], len(intents))
    model.W1, model.b1, model.W2, model.b2 = data["W1"], data["b1"], data["W2"], data["b2"]
    return model, vocab, intents


def predict_intent(text, path=MODEL_PATH):
    """يرجّع (intent, confidence) أو (None, 0.0) لو مفيش نموذج أو الكلام غريب."""
    loaded = load_model(path)
    if loaded is None:
        return None, 0.0
    model, vocab, intents = loaded
    vec = text_to_vector(text, vocab)
    if vec.sum() == 0:
        return None, 0.0  # مفيش ولا كلمة معروفة — مش هنخمن
    idx, conf = model.predict(vec.reshape(1, -1))
    return intents[int(idx[0])], float(conf[0])
