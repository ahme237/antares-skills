# voice/listen.py — تحويل الكلام لنص (STT) لجارفيس
# الترتيب: أوفلاين أولًا (Vosk — لو الموديل متنزّل)، وبعدين أونلاين
# (Google عبر SpeechRecognition — مجاني، بس محتاج نت).
# لو مفيش أي باك-إند، الدوال بترجّع رسالة واضحة بدل ما توقّع البرنامج.
#
# موديلات Vosk الصغيرة (كل واحد ~40–45MB — أقل من 100MB، بس متنزّلتش
# لوحدها هنا عمدًا؛ أحمد بينزّلها بنفسه مرة واحدة على جهازه):
#   عربي:     vosk-model-small-ar-0.22.zip     -> voice/models/vosk-ar/
#   إنجليزي:  vosk-model-small-en-us-0.15.zip -> voice/models/vosk-en/
#   من: https://alphacephei.com/vosk/models
# التفاصيل في voice/models/README.md.

import os
import wave

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "voice", "models")

VOSK_MODELS = {
    "ar": ("vosk-model-small-ar-0.22", "~45 MB",
           "https://alphacephei.com/vosk/models/vosk-model-small-ar-0.22.zip",
           "vosk-ar"),
    "en": ("vosk-model-small-en-us-0.15", "~40 MB",
           "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
           "vosk-en"),
}

NO_STT_MESSAGE = (
    "مفيش محرك تعرّف صوتي مثبّت. ثبّت: pip install SpeechRecognition PyAudio "
    "(أونلاين، محتاج نت) — أو للاوفلاين: pip install vosk + نزّل موديل "
    "من voice/models/README.md."
)


def _load_sr():
    """يرجّع موديول speech_recognition أو None لو مش مثبّت."""
    try:
        import speech_recognition as sr
        return sr
    except ImportError:
        return None


def _vosk_model_path(lang):
    """مسار موديل Vosk للغة — أو None لو مش متنزّل."""
    key = "ar" if (lang or "").startswith("ar") else "en"
    folder = VOSK_MODELS[key][3]
    path = os.path.join(MODEL_DIR, folder)
    return path if os.path.isdir(path) else None


def available_backends():
    """الباك-إندات الجاهزة دلوقتي: ['vosk'] و/أو ['google'] أو []."""
    backends = []
    try:
        import vosk  # noqa: F401
        if _vosk_model_path("ar") or _vosk_model_path("en"):
            backends.append("vosk")
    except ImportError:
        pass
    if _load_sr() is not None:
        backends.append("google")
    return backends


class SpeechRecognizer:
    """غلاف STT: transcribe_file لملف wav، وlisten_once للمايك الحي.

    recognizer/source ممكن يتحقنوا في الاختبار (fake) — من غير مايك
    حقيقي ومن غير ما نستورد speech_recognition أصلًا.
    """

    def transcribe_file(self, path, lang="ar-EG", recognizer=None):
        """يحوّل ملف wav لنص. يرجّع (نص أو None، الباك-إند، رسالة خطأ أو None)."""
        if not os.path.isfile(path):
            return None, None, f"ملف الصوت مش موجود: {path}"
        # 1) أوفلاين: Vosk لو الموديل متنزّل والملف wav أحادي 16k.
        vosk_text, vosk_err = self._transcribe_vosk(path, lang)
        if vosk_text:
            return vosk_text, "vosk", None
        # 2) أونلاين: Google عبر SpeechRecognition.
        sr = _load_sr()
        if sr is None:
            return None, None, (vosk_err or NO_STT_MESSAGE)
        rec = recognizer
        try:
            if rec is None:
                rec = sr.Recognizer()
            with sr.AudioFile(path) as source:
                audio = rec.record(source)
            text = rec.recognize_google(audio, language=lang)
            return (text or None), "google", None
        except Exception as e:  # noqa: BLE001 - أي فشل = None + رسالة
            err = str(e)
            if "UnknownValueError" in type(e).__name__ or "Unknown" in err:
                return None, "google", "مفهمتش الكلام — جرّب تاني بصوت أوضح."
            return None, "google", f"تعرّف الصوت فشل: {err or type(e).__name__}"

    def _transcribe_vosk(self, path, lang):
        """محاولة Vosk الأوفلاين. ترجّع (نص أو None، رسالة خطأ أو None)."""
        model_path = _vosk_model_path(lang)
        if not model_path:
            return None, None
        try:
            import json as _json
            from vosk import KaldiRecognizer, Model
            with wave.open(path, "rb") as wf:
                if wf.getnchannels() != 1 or wf.getframerate() != 16000:
                    # Vosk محتاج wav أحادي 16k — غير كده نسيبها لـ Google.
                    return None, None
                model = Model(model_path)
                rec = KaldiRecognizer(model, 16000)
                text_parts = []
                while True:
                    data = wf.readframes(4000)
                    if not data:
                        break
                    if rec.AcceptWaveform(data):
                        text_parts.append(_json.loads(rec.Result()).get("text", ""))
                text_parts.append(_json.loads(rec.FinalResult()).get("text", ""))
            text = " ".join(p for p in text_parts if p).strip()
            return (text or None), None
        except Exception as e:  # noqa: BLE001 - فشل Vosk = نجرّب Google
            return None, f"Vosk فشل ({e})، هجرّب Google."

    def listen_once(self, timeout=5, phrase_time_limit=15, lang="ar-EG",
                    recognizer=None, source=None):
        """يسمع جملة واحدة من المايك ويرجّع نصها، أو None لو سكوت/مش مفهوم.

        لو مفيش مايك أو مفيش PyAudio، بيرمي RuntimeError برسالة واضحة
        (مش بيوقّع البرنامج بصمت). recognizer/source للحقن في الاختبار.
        """
        sr = None
        rec = recognizer
        if rec is None:
            sr = _load_sr()
            if sr is None:
                raise RuntimeError(NO_STT_MESSAGE)
            rec = sr.Recognizer()
        try:
            if source is None:
                try:
                    mic = sr.Microphone()
                except Exception as e:  # noqa: BLE001
                    raise RuntimeError(
                        f"الميكروفون مش متوصل أو PyAudio مش مثبّتة: {e}. "
                        "اتأكد إن سماعة HP متوصلّة USB وإن ويندوز سامح للمايك، "
                        "وثبّت: pip install PyAudio") from e
                with mic as src:
                    try:
                        rec.adjust_for_ambient_noise(src, duration=0.5)
                    except Exception:  # noqa: BLE001 - الضبط مش أساسي
                        pass
                    audio = rec.listen(src, timeout=timeout,
                                       phrase_time_limit=phrase_time_limit)
            else:
                audio = rec.listen(source, timeout=timeout,
                                   phrase_time_limit=phrase_time_limit)
            return rec.recognize_google(audio, language=lang) or None
        except RuntimeError:
            raise
        except Exception:  # noqa: BLE001 - سكوت أو كلام مش مفهوم = None
            return None


def transcribe_file(path, lang="ar-EG"):
    """دالة مريحة: حوّل ملف wav لنص."""
    return SpeechRecognizer().transcribe_file(path, lang)
