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
import datetime
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_net.model import predict_intent  # noqa: E402
from neural_net.train import load_examples, train_from_examples  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG_PATH = os.path.join(ROOT, "logs", "learning_log.csv")
MODEL_PATH = os.path.join(HERE, "model.npz")

# نوايا مرفوضة من السجل: "unknown" مش نية، و"command" فئة وهمية
# كانت بتتولد من تسجيل jarvis.py الغلط — مش نية حقيقية أبدًا.
BLOCKED_LOG_INTENTS = {"unknown", "command"}

# (V2-M7) قائمة النوايا المسموحة مكتوبة صلبًا في الكود — مش مشتقة من
# ملفات CSV. دي النوايا الـ 14 الحقيقية في neural_net/data/*.csv
# (67 مثالًا أساسيًا + 20 سيبراني + 15 محاضر، وكلها answer_question
# في الملفين الإضافيين):
#   answer_question, change_settings, delete_file, install_program,
#   list_sites, new_site, open_blog, open_chrome, open_google,
#   open_youtube, screenshot, tell_date, tell_time, volume_up
# لو اتضافت نية جديدة حقيقية للـ CSVs، لازم تتضاف هنا يدويًا بقرار
# بشري — إضافة اسم للـ CSV لوحده مش لازم تفتح باب التدريب أبدًا.
ALLOWED_INTENTS = frozenset({
    "answer_question", "change_settings", "delete_file", "install_program",
    "list_sites", "new_site", "open_blog", "open_chrome", "open_google",
    "open_youtube", "screenshot", "tell_date", "tell_time", "volume_up",
})

# حدود موازنة السجل (F-NEW-4): سجل منحاز/مكرر كان بيجرّ إعادة التدريب
# لتحت وبيخلّي الحارس يرفضها فتتعطل حلقة التعلم. كل نية ليها 10 أمثلة
# كحد أقصى من السجل، والإجمالي 50 — والباقي بيتجاهل (الأمثلة الأصلية هي الأساس).
_PER_INTENT_CAP = 10
_TOTAL_LOG_CAP = 50


def _allowed_intents():
    """النوايا المسموح بيها في التدريب: قايمة صلبة في الكود (ALLOWED_INTENTS)
    — مش مشتقة من data/intents.csv. (V2-M7: الاشتقاق من الـ CSV كان معناه
    إن أي اسم نية جديد يتضاف للـ CSV يصبح "مسموحًا" تلقائيًا.)
    أي اسم تاني (command / unknown / اسم وهمي) مرفوض — حتى لو جه في خانة
    التصحيح (F-NEW-2: التصحيح كان بيتجاوز كل الفلاتر)."""
    return set(ALLOWED_INTENTS)


def _split_log_heldout(texts, intents, frac=0.2, seed=42):
    """يقسّم أمثلة السجل لجزء تدريب وجزء تحقق محتجز (held-out) — بذرة
    ثابتة عشان التقسيم يتكرر. بيرجّع
    (train_texts, train_intents, heldout_texts, heldout_intents).
    لو أمثلة السجل أقل من 2، مفيش محتجز (مثال واحد لوحده لو اتحجز
    مش هيدخل التدريب أصلًا، والبوابة هتبقى بلا معنى)."""
    import random
    pairs = list(zip(texts, intents))
    if len(pairs) < 2:
        return texts, intents, [], []
    rng = random.Random(seed)
    rng.shuffle(pairs)
    n_held = max(1, round(len(pairs) * frac))
    n_held = min(n_held, len(pairs) - 1)
    held = pairs[:n_held]
    train = pairs[n_held:]
    return ([t for t, _ in train], [i for _, i in train],
            [t for t, _ in held], [i for _, i in held])


def _dedup_balance(texts, intents, per_intent_cap=_PER_INTENT_CAP,
                   total_cap=_TOTAL_LOG_CAP):
    """يشيل التكرار (نفس النص + نفس النية) ويوازن النوايا: كل نية 10 كحد
    أقصى، والإجمالي 50. بيرجّع (texts, intents) نضاف ومتوازنين."""
    seen = set()
    counts = {}
    out_texts, out_intents = [], []
    for text, intent in zip(texts, intents):
        key = (text.strip().lower(), intent)
        if key in seen:
            continue
        if counts.get(intent, 0) >= per_intent_cap:
            continue
        if len(out_texts) >= total_cap:
            break
        seen.add(key)
        counts[intent] = counts.get(intent, 0) + 1
        out_texts.append(text)
        out_intents.append(intent)
    return out_texts, out_intents


def load_log_examples(log_path=None):
    """يقرأ السجل ويرجّع أمثلة (text, intent):
    لو فيه تصحيح (corrected_intent) بناخده — بس لو كان نية مسموحة،
    غير كده الصف كله بيتجاهل (التصحيح المسموم مش بيدخل التدريب).
    غير كده بناخد النية الأصلية بس لو النجاح كان yes وكانت نية مسموحة.
    الصفوف الفاشلة من غير تصحيح بنتجاهلها. وفي الآخر: إزالة تكرار وموازنة."""
    path = log_path or LOG_PATH
    texts, intents = [], []
    if not os.path.exists(path):
        return texts, intents
    allowed = _allowed_intents()
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            text = (row.get("text") or "").strip()
            corrected = (row.get("corrected_intent") or "").strip()
            intent = (row.get("intent") or "").strip()
            success = (row.get("success") or "").strip().lower()
            if not text:
                continue
            if corrected:
                # F-NEW-2: التصحيح لازم يكون نية مسموحة — مش أي اسم.
                if corrected in allowed and corrected not in BLOCKED_LOG_INTENTS:
                    texts.append(text)
                    intents.append(corrected)
                continue
            if success in ("yes", "نعم") and intent in allowed \
                    and intent not in BLOCKED_LOG_INTENTS:
                texts.append(text)
                intents.append(intent)
    return _dedup_balance(texts, intents)


def accuracy_on(model_path, texts, intents):
    """دقة نموذج محفوظ على أمثلة (text, intent) — من غير إعادة تدريب."""
    if not texts or not os.path.exists(model_path):
        return None
    ok = 0
    for text, intent in zip(texts, intents):
        pred, _ = predict_intent(text, path=model_path)
        if pred == intent:
            ok += 1
    return ok / len(texts)


def main(log_path=None, out=None):
    """يعيد التدريب من الأمثلة الأصلية + السجل النضيف، ويحفظ النموذج الجديد
    بس لو دقته على الأمثلة الأصلية مش أقل من القديم — غير كده بيرجّع القديم.
    (V2-M7) بوابة تانية: جزء من أمثلة السجل بيتحجز برّه التدريب، والنموذج
    الجديد لازم دقته عليه مش أقل من القديم — تسميم يغيّر تصنيف صياغات
    جديدة من غير ما يمس الدقة الأصلية بقى يتكشف هنا. البوابة بتتطبق بس
    لو فيه نموذج قديم وفيه أمثلة سجل محتجزة (سجل فاضي أو نموذج مش
    موجود = مفيش حاجة تتقارن).
    قبل أي كتابة فوق model.npz بيعمل نسخة احتياطية بطابع زمني.
    يرجّع (دقة النموذج المحفوظ، عدد الأمثلة)."""
    out = out or MODEL_PATH
    base_texts, base_intents = load_examples()
    log_texts, log_intents = load_log_examples(log_path)
    print(f"أمثلة أصلية: {len(base_texts)} — أمثلة من السجل: {len(log_texts)}")
    if not log_texts:
        print("السجل لسه فاضي أو مفيهوش أمثلة صالحة — هدرّب من الأمثلة الأصلية بس.")
    train_log_texts, train_log_intents, held_texts, held_intents = \
        _split_log_heldout(log_texts, log_intents)
    if held_texts:
        print(f"أمثلة سجل محتجزة للتحقق: {len(held_texts)} "
              f"(من أصل {len(log_texts)} — مش داخلة في التدريب)")
    old_acc = accuracy_on(out, base_texts, base_intents)
    if old_acc is not None:
        print(f"دقة النموذج القديم على الأمثلة الأصلية: {old_acc:.0%}")
    old_held_acc = (accuracy_on(out, held_texts, held_intents)
                    if held_texts else None)
    if old_held_acc is not None:
        print(f"دقة النموذج القديم على أمثلة السجل المحتجزة: {old_held_acc:.0%}")
    tmp_path = out + ".tmp.npz"
    train_acc, test_acc, n = train_from_examples(
        base_texts + train_log_texts, base_intents + train_log_intents, out=tmp_path)
    new_acc = accuracy_on(tmp_path, base_texts, base_intents)
    print(f"أعدت التدريب على {n} مثال. دقة التدريب: {train_acc:.0%} — دقة الاختبار: {test_acc:.0%}")
    if new_acc is not None:
        print(f"دقة النموذج الجديد على الأمثلة الأصلية: {new_acc:.0%}")
    new_held_acc = (accuracy_on(tmp_path, held_texts, held_intents)
                    if held_texts else None)
    if new_held_acc is not None:
        print(f"دقة النموذج الجديد على أمثلة السجل المحتجزة: {new_held_acc:.0%}")
    if old_acc is not None and new_acc is not None and new_acc < old_acc:
        os.remove(tmp_path)
        print(f"النموذج الجديد أسوأ من القديم ({new_acc:.0%} < {old_acc:.0%}) — احتفظت بالقديم.")
        return old_acc, n
    if (old_held_acc is not None and new_held_acc is not None
            and new_held_acc < old_held_acc):
        os.remove(tmp_path)
        print(f"النموذج الجديد أسوأ من القديم على أمثلة السجل المحتجزة "
              f"({new_held_acc:.0%} < {old_held_acc:.0%}) — تسميم محتمل، احتفظت بالقديم.")
        return old_acc, n
    if os.path.exists(out):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = f"{out}.bak.{stamp}"
        shutil.copy2(out, backup)
        print(f"نسخة احتياطية من النموذج القديم: {backup}")
    shutil.move(tmp_path, out)
    print(f"حفظت النموذج الجديد في {out}")
    return (new_acc if new_acc is not None else train_acc), n


if __name__ == "__main__":
    main()
