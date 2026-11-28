# voice/test_mic.py — فحص المايك والتسقيف على جهاز أحمد (ويندوز)
# التشغيل من مجلد المشروع:
#   python -m voice.test_mic
# الخطوات: 1) يعرض أجهزة المايك  2) 5 ثواني مستوى صوت حي
#          3) 20 ثانية رصد تسقيف مزدوج  4) جرّب تقول "يا جارفيس"
# لو مفيش مايك أو مكتبة ناقصة، بيطبع قايمة تحقق واضحة وبيخرج بكود 1 —
# من غير ما يوقّع البرنامج.

import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voice.wake import ClapDetector, ClapMicListener, is_voice_wake  # noqa: E402


def rms_level(samples):
    """مستوى الصوت (RMS) لمصفوفة عينات — 0.0 = سكوت تام."""
    if samples is None or len(samples) == 0:
        return 0.0
    return math.sqrt(sum(float(x) ** 2 for x in samples) / len(samples))


def level_bar(rms, width=40):
    """شريط نصي لمستوى الصوت: [####......] 0.42"""
    filled = max(0, min(width, int(rms * width * 2)))
    return "[" + "#" * filled + "." * (width - filled) + f"] {rms:.2f}"


def check_dependencies():
    """يرجّع (sr_ok, pyaudio_ok, رسايل)."""
    messages = []
    try:
        import speech_recognition  # noqa: F401
        sr_ok = True
    except ImportError:
        sr_ok = False
        messages.append("✗ SpeechRecognition مش مثبّتة — ثبّت: pip install SpeechRecognition")
    try:
        import pyaudio  # noqa: F401
        pa_ok = True
    except ImportError:
        pa_ok = False
        messages.append("✗ PyAudio مش مثبّتة — ثبّت: pip install PyAudio")
    return sr_ok, pa_ok, messages


def main():
    print("=== فحص مايك جارفيس ===")
    print("سماعة HP H100 لازم تكون متوصلّة USB ومتختارة مايك افتراضي في ويندوز.")
    sr_ok, pa_ok, messages = check_dependencies()
    for m in messages:
        print(m)
    if not sr_ok:
        print("مش هقدر أكمّل من غير SpeechRecognition. ثبّت المكتبات الأول:")
        print("  pip install -r requirements.txt")
        return 1

    import speech_recognition as sr
    print("\n--- أجهزة المايك المتاحة ---")
    try:
        names = sr.Microphone.list_microphone_names()
    except Exception as e:  # noqa: BLE001
        print(f"مش قادر أعرض الأجهزة: {e}")
        names = []
    if not names:
        print("مفيش أي مايك ظاهر! قايمة التحقق:")
        print("  1. السماعة متوصلّة USB؟ جرّب منفذ تاني.")
        print("  2. ويندوز: Settings > Privacy > Microphone — السماح للتطبيقات.")
        print("  3. ويندوز: Sound > Input — اختر HP H100 وجرب 'Test your microphone'.")
        return 1
    for i, name in enumerate(names):
        print(f"  [{i}] {name}")

    print("\n--- 1) مستوى الصوت الحي (5 ثواني) — اتكلم أو صفّق ---")
    listener = ClapMicListener()
    if not listener.available:
        print(listener.error or "المايك مش متاح.")
        print("قايمة التحقق: وصلة USB، إعدادات خصوصية المايك في ويندوز، PyAudio.")
        return 1
    detector = ClapDetector()
    heard_clap = False
    end = time.monotonic() + 5
    while time.monotonic() < end:
        try:
            data = listener._stream.read(listener.chunk, exception_on_overflow=False)
        except Exception as e:  # noqa: BLE001
            print(f"قراءة المايك فشلت: {e}")
            break
        import numpy as np
        samples = np.frombuffer(data, dtype=np.int16).astype(float) / 32768.0
        rms = rms_level(samples)
        print(f"\r{level_bar(rms)}", end="", flush=True)
        if detector.feed(samples):
            heard_clap = True
            print("  👏 تسقيفة مزدوجة!")
    print()
    print("التسقيف المزدوج اتسمع في اختبار المستوى!" if heard_clap
          else "مفيش تسقيفة مزدوجة في الـ 5 ثواني — جرّب تصفّق مرتين ورا بعض بسرعة.")

    print("\n--- 2) رصد التسقيف المزدوج (20 ثانية) — صفّق مرتين ---")
    detector.reset()
    end = time.monotonic() + 20
    claps = 0
    while time.monotonic() < end:
        if listener.poll():
            claps += 1
            print(f"👏 تسقيفة مزدوجة رقم {claps} — جارفيس كان هيصحى دلوقتي!")
        time.sleep(0.05)
    listener.close()
    print(f"النتيجة: {claps} تسقيفة مزدوجة في 20 ثانية.")
    if claps == 0:
        print("مفيش تسقيفة اتسمعت. جرّب تصفّق أعلى وأسرع (الفاصل بين التسقيفتين أقل من 0.6 ثانية).")

    print("\n--- 3) جرّب تقول 'يا جارفيس' ---")
    from voice.listen import SpeechRecognizer
    rec = SpeechRecognizer()
    try:
        heard = rec.listen_once(timeout=8, phrase_time_limit=5, lang="ar-EG")
    except RuntimeError as e:
        print(f"الاستماع فشل: {e}")
        return 1
    print(f"سمعت: {heard!r}")
    if heard and is_voice_wake(heard):
        print("✅ كلمة الصحيان اتفهمت — جارفيس هيصحى بالصوت.")
    elif heard:
        print("الكلام اتسمع بس مش كلمة صحيان — جرّب تقول 'يا جارفيس' أوضح.")
    else:
        print("مسمعتش حاجة — اتأكد إن المايك شغال (شوف شريط المستوى فوق).")

    print("\n=== الفحص خلص ===")
    print("لو كل حاجة تمام، شغّل جارفيس بالصوت:  python jarvis.py --voice")
    return 0


if __name__ == "__main__":
    sys.exit(main())
