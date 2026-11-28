# voice/speak.py — تحويل النص لصوت (TTS) لجارفيس
# المحرك: pyttsx3 أوفلاين (SAPI5 على ويندوز — من غير نت).
# لو pyttsx3 مش مثبّت أو فشل يشتغل (زي لينكس من غير espeak)،
# الـ Speaker بيقع على وضع الطباعة: بيطبع النص ويرجّع False —
# من غير ما يوقّع البرنامج أبدًا.
#
# بصراحة عن الأصوات على ويندوز:
# - إنجليزي: فيه صوت رجالي جاهز (Microsoft David) — بنختاره.
# - عربي: صوت ويندوز الجاهز الوحيد هو Microsoft Hoda (صوت ست) — مفيش
#   صوت عربي رجالي مدمج في ويندوز. الصوت الرجالي التالت اللي أحمد
#   بيحبه في Muse مش متاح أوفلاين؛ لو عايزه بالظبط، دي خطوة تانية
#   بخدمة TTS أونلاين. الـ Speaker بيختار Hoda للعربي وبيقولها صراحة.

import sys

DEFAULT_RATE = 175  # كلمة/دقيقة — متوسطة، زي المذيع


class _Voice:
    """صوت وهمي بسيط للاختبار — نفس واجهة صوت pyttsx3 (id/name)."""

    def __init__(self, voice_id, name):
        self.id = voice_id
        self.name = name


class Speaker:
    """غلاف TTS. engine ممكن يتحقن في الاختبار (fake)."""

    def __init__(self, engine=None, rate=DEFAULT_RATE, volume=1.0):
        self.rate = rate
        self.volume = volume
        self._engine = engine
        self._init_error = None
        if self._engine is None:
            self._engine = self._init_engine()
        self._voices = self._load_voices()

    def _init_engine(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", self.rate)
            engine.setProperty("volume", self.volume)
            return engine
        except Exception as e:  # noqa: BLE001 - فشل TTS مش قاتل
            self._init_error = str(e)
            return None

    @property
    def backend(self):
        """'pyttsx3' لو المحرك شغال، و'print' لو وقعنا على الطباعة."""
        return "pyttsx3" if self._engine is not None else "print"

    def _load_voices(self):
        if self._engine is None:
            return []
        try:
            return list(self._engine.getProperty("voices") or [])
        except Exception:  # noqa: BLE001
            return []

    def list_voices(self):
        """قايمة (id, name) للأصوات المتاحة — أو [] في وضع الطباعة."""
        return [(getattr(v, "id", ""), getattr(v, "name", "")) for v in self._voices]

    def pick_voice(self, lang="ar"):
        """يختار صوت للغة: إنجليزي -> David/Mark (رجالي)، عربي -> Hoda.
        يرجّع الصوت أو None لو مفيش أصوات."""
        if not self._voices:
            return None
        lang = (lang or "ar").lower()

        def _matches(voice, *needles):
            hay = f"{getattr(voice, 'id', '')} {getattr(voice, 'name', '')}".lower()
            return any(n in hay for n in needles)

        if lang.startswith("ar"):
            for v in self._voices:
                if _matches(v, "hoda", "arabic", "ar-sa", "ar-eg"):
                    return v
        else:
            for v in self._voices:
                if _matches(v, "david", "mark"):
                    return v
            for v in self._voices:
                if _matches(v, "english", "en-us", "en-gb"):
                    return v
        return self._voices[0]

    def speak(self, text, lang="ar"):
        """ينطق النص. يرجّع True لو اتنطق فعلًا، وFalse لو اتطبع بس."""
        if not text or not str(text).strip():
            return False
        text = str(text).strip()
        if self._engine is None:
            print(f"[صوت غير متاح — طباعة] {text}", file=sys.stderr)
            return False
        try:
            voice = self.pick_voice(lang)
            if voice is not None:
                self._engine.setProperty("voice", voice.id)
            self._engine.say(text)
            self._engine.runAndWait()
            return True
        except Exception:  # noqa: BLE001 - فشل النطق = نطبع ونكمل
            print(f"[فشل النطق — طباعة] {text}", file=sys.stderr)
            return False


def speak(text, lang="ar"):
    """دالة مريحة: انطق نص واحد (بتبني Speaker جديد كل مرة)."""
    return Speaker().speak(text, lang)
