# tests/test_voice.py — اختبارات الصوت والتسقيف (جارفيس v2)
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# كل الاختبارات من غير مايك حقيقي ومن غير سماعات: صوت اصطناعي + fakes.
# قاعدة ذهبية (H5): الكتابة في tmp_path بس — عمرها ما بتكتب في ملفات المشروع.
# ملحوظة: الاختبار الحي بالمايك مش هنا — ده على جهاز أحمد (voice/test_mic.py).

import os
import sys
import wave

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import commands  # noqa: E402
import jarvis  # noqa: E402
from voice.jarvis_voice import VoiceSession  # noqa: E402
from voice.listen import SpeechRecognizer, available_backends  # noqa: E402
from voice.speak import Speaker  # noqa: E402
from voice.test_mic import level_bar, rms_level  # noqa: E402
from voice.wake import ClapDetector, ClapMicListener, detect_double_clap, is_voice_wake  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000


# ---------- صوت اصطناعي ----------

def make_audio(duration=2.0, bursts=(), noise_amp=0.0, seed=7):
    """مصفوفة صوت: سكوت + طفرات (تسقيفات) + ضوضاء مستمرة اختيارية.
    bursts: قايمة (وقت البداية بالثانية، السعة). كل طفرة 30ms ضوضاء."""
    rng = np.random.default_rng(seed)
    data = np.zeros(int(SR * duration))
    if noise_amp:
        data += rng.standard_normal(len(data)) * noise_amp
    for start, amp in bursts:
        i0 = int(start * SR)
        i1 = min(len(data), i0 + int(0.03 * SR))
        data[i0:i1] += rng.standard_normal(i1 - i0) * amp
    return data


def write_wav(path, samples, sample_rate=SR):
    """يكتب مصفوفة float في [-1, 1] كملف wav أحادي 16-bit."""
    import numpy as _np
    pcm = (_np.clip(samples, -1, 1) * 32767).astype(_np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


# ---------- كلمة الصحيان ----------

def test_is_voice_wake_arabic_and_english():
    assert is_voice_wake("يا جارفيس")
    assert is_voice_wake("جارفيس")
    assert is_voice_wake("jarvis")
    assert is_voice_wake("Hey Jarvis, open youtube")
    assert is_voice_wake("قول يا جارفيس افتح يوتيوب")
    assert not is_voice_wake("")
    assert not is_voice_wake("افتح يوتيوب")
    assert not is_voice_wake("hello")
    assert not is_voice_wake(None)


# ---------- كاشف التسقيف المزدوج ----------

def test_double_clap_detected():
    assert detect_double_clap(make_audio(bursts=[(0.3, 0.9), (0.7, 0.9)]))


def test_single_clap_ignored():
    assert not detect_double_clap(make_audio(bursts=[(0.3, 0.9)]))


def test_silence_ignored():
    assert not detect_double_clap(make_audio())


def test_steady_noise_ignored():
    # ضوضاء مستمرة (تلفزيون/مروحة) — الخلفية المتكيفة بتبطلها طفرة.
    assert not detect_double_clap(make_audio(noise_amp=0.1))
    assert not detect_double_clap(make_audio(noise_amp=0.1, bursts=[(0.3, 0.9)]))


def test_claps_too_far_apart_ignored():
    assert not detect_double_clap(make_audio(bursts=[(0.3, 0.9), (1.5, 0.9)]))


def test_claps_too_close_ignored():
    # 0.05 ثانية بين الطفرتين — دي خبطة واحدة مش تسقيفتين.
    assert not detect_double_clap(make_audio(bursts=[(0.3, 0.9), (0.35, 0.9)]))


def test_clap_detector_streaming_chunks():
    detector = ClapDetector(sample_rate=SR)
    audio = make_audio(bursts=[(0.3, 0.9), (0.7, 0.9)])
    woke = False
    for i in range(0, len(audio), int(SR * 0.25)):
        if detector.feed(audio[i:i + int(SR * 0.25)]):
            woke = True
    assert woke


def test_clap_detector_int16_samples():
    audio = (make_audio(bursts=[(0.3, 0.9), (0.7, 0.9)]) * 32767).astype(np.int16)
    assert detect_double_clap(audio)


def test_clap_detector_refractory_ignores_third_burst():
    # تسقيفتين يصحّوه مرة واحدة بس؛ التالتة جوّه فترة التهدئة مش بتصحّي تاني.
    detector = ClapDetector(sample_rate=SR)
    audio = make_audio(duration=3.0, bursts=[(0.3, 0.9), (0.7, 0.9), (1.0, 0.9)])
    wakes = 0
    for i in range(0, len(audio), int(SR * 0.25)):
        if detector.feed(audio[i:i + int(SR * 0.25)]):
            wakes += 1
    assert wakes == 1


def test_clap_mic_listener_unavailable_without_mic():
    listener = ClapMicListener()
    try:
        if not listener.available:
            assert listener.error, "unavailable listener must explain why"
            assert listener.poll() is False
        else:
            # جهاز فيه مايك وPyAudio — الـ poll بس لازم يرجّع bool من غير ما يوقّع.
            assert isinstance(listener.poll(), bool)
    finally:
        listener.close()


# ---------- النطق (TTS) ----------

class FakeVoice:
    def __init__(self, voice_id, name):
        self.id = voice_id
        self.name = name


class FakeEngine:
    def __init__(self, voices):
        self.voices = voices
        self.said = []
        self.props = {}

    def getProperty(self, name):
        return self.voices if name == "voices" else self.props.get(name)

    def setProperty(self, name, value):
        self.props[name] = value

    def say(self, text):
        self.said.append(text)

    def runAndWait(self):
        pass


def test_speaker_with_fake_engine_speaks():
    engine = FakeEngine([
        FakeVoice("hoda-id", "Microsoft Hoda - Arabic (Saudi Arabia)"),
        FakeVoice("david-id", "Microsoft David - English (United States)"),
    ])
    speaker = Speaker(engine=engine)
    assert speaker.backend == "pyttsx3"
    assert speaker.speak("صباح الخير يا أحمد", lang="ar") is True
    assert speaker.speak("Good morning Ahmed", lang="en") is True
    assert engine.said == ["صباح الخير يا أحمد", "Good morning Ahmed"]
    # العربي -> Hoda، والإنجليزي -> David (رجالي).
    assert speaker.pick_voice("ar").id == "hoda-id"
    assert speaker.pick_voice("en").id == "david-id"


def test_speaker_falls_back_to_print_when_engine_fails(monkeypatch):
    import types
    fake_pyttsx3 = types.ModuleType("pyttsx3")

    def _boom():
        raise RuntimeError("no eSpeak")

    fake_pyttsx3.init = _boom
    monkeypatch.setitem(sys.modules, "pyttsx3", fake_pyttsx3)
    speaker = Speaker()
    assert speaker.backend == "print"
    assert speaker.speak("أي نص", lang="ar") is False  # اتطبع، مش اتنطق
    assert speaker.list_voices() == []


def test_speaker_empty_text_does_nothing():
    speaker = Speaker(engine=FakeEngine([]))
    assert speaker.speak("", lang="ar") is False
    assert speaker.speak("   ", lang="ar") is False


# ---------- الاستماع (STT) ----------

def test_available_backends_is_safe_subset():
    backends = available_backends()
    assert isinstance(backends, list)
    assert set(backends) <= {"vosk", "google"}


def test_transcribe_missing_file_returns_error():
    text, backend, err = SpeechRecognizer().transcribe_file("/no/such/file.wav")
    assert text is None and backend is None and err


def test_transcribe_file_with_fake_sr(monkeypatch, tmp_path):
    """حقن fake لـ speech_recognition في sys.modules — بيثبت السلك من غير نت."""
    import types

    class FakeAudio:
        pass

    class FakeSource:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class FakeRecognizer:
        def record(self, source):
            return FakeAudio()

        def recognize_google(self, audio, language=None):
            assert language == "ar-EG"
            return "الساعة كام"

    fake_sr = types.ModuleType("speech_recognition")
    fake_sr.AudioFile = lambda path: FakeSource()
    fake_sr.Recognizer = FakeRecognizer
    fake_sr.UnknownValueError = type("UnknownValueError", (Exception,), {})
    fake_sr.RequestError = type("RequestError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "speech_recognition", fake_sr)

    wav = tmp_path / "hello.wav"
    write_wav(wav, make_audio(duration=0.5))
    text, backend, err = SpeechRecognizer().transcribe_file(str(wav), lang="ar-EG")
    assert text == "الساعة كام" and backend == "google" and err is None


def test_listen_once_with_fake_recognizer_and_source():
    class FakeRecognizer:
        def listen(self, source, timeout=None, phrase_time_limit=None):
            return "FAKE-AUDIO"

        def recognize_google(self, audio, language=None):
            return "افتح يوتيوب"

    rec = SpeechRecognizer()
    heard = rec.listen_once(recognizer=FakeRecognizer(), source=object())
    assert heard == "افتح يوتيوب"


def test_listen_once_unintelligible_returns_none():
    class DeafRecognizer:
        def listen(self, source, timeout=None, phrase_time_limit=None):
            return "FAKE-AUDIO"

        def recognize_google(self, audio, language=None):
            raise Exception("could not understand")

    rec = SpeechRecognizer()
    assert rec.listen_once(recognizer=DeafRecognizer(), source=object()) is None


def test_listen_once_without_backend_raises_friendly_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "speech_recognition", None)
    # _load_sr بيرجّع None لو الاستيراد فشل — listen_once لازم يرمي RuntimeError واضح.
    import voice.listen as listen_mod
    monkeypatch.setattr(listen_mod, "_load_sr", lambda: None)
    with pytest.raises(RuntimeError, match="SpeechRecognition"):
        SpeechRecognizer().listen_once()


# ---------- فحص المايك (helpers) ----------

def test_rms_level_and_bar():
    assert rms_level([0.0, 0.0, 0.0]) == 0.0
    assert rms_level([1.0, -1.0, 1.0, -1.0]) == pytest.approx(1.0)
    assert rms_level([]) == 0.0
    quiet = level_bar(0.0)
    loud = level_bar(0.5)
    assert quiet.startswith("[") and "0.00" in quiet
    assert loud.count("#") > quiet.count("#")


# ---------- حلقة الصوت ----------

def _make_session(heard, spoken, monkeypatch, tmp_path, wake=True):
    """جلسة صوتية بـ listen/speak/wake وهمية. heard: قايمة نصوص أو None (سكوت)."""
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "learning_log.csv"))
    commands.LAST_OUTCOME.update({"intent": None, "success": False})
    it = iter(heard)
    printed = []
    session = VoiceSession(
        listen_fn=lambda timeout: next(it, None),
        speak_fn=lambda text, lang="ar": spoken.append((text, lang)),
        wake_fn=lambda: wake,
        print_func=lambda *a: printed.append(" ".join(str(x) for x in a)),
        sleep_fn=lambda s: None,
    )
    return session, printed


def test_voice_session_wakes_and_answers_time(monkeypatch, tmp_path):
    spoken = []
    session, printed = _make_session(["الساعة كام", "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    texts = " | ".join(t for t, _ in spoken)
    assert "نعم يا أحمد" in texts, f"greeting must be spoken: {spoken}"
    assert "الساعة دلوقتي" in texts, f"time reply must be spoken: {spoken}"
    assert "مع السلامة" in texts
    assert commands.ANNOUNCE is None, "ANNOUNCE must be restored after the session"


def test_voice_session_stop_word_sleeps_then_wakes_again(monkeypatch, tmp_path):
    spoken = []
    session, _ = _make_session(["قف", "جارفيس", "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    texts = " | ".join(t for t, _ in spoken)
    assert "وقفت" in texts, f"stop must be spoken: {spoken}"
    assert "نعم يا أحمد" in texts  # صحي تاني بعد "جارفيس"


def test_voice_session_silence_sleeps_jarvis(monkeypatch, tmp_path):
    spoken = []
    session, _ = _make_session([None, "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    texts = " | ".join(t for t, _ in spoken)
    assert "وقفت" in texts, f"10s of silence must put Jarvis to sleep: {spoken}"


def test_voice_session_dangerous_command_needs_spoken_yes(monkeypatch, tmp_path):
    """أخطر اختبار في الملف: أمر مسح بالصوت + 'لا' = مفيش أي تنفيذ."""
    spoken = []
    session, _ = _make_session(
        ["امسح ملف no_such_file_xyz.txt", "لا", "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    texts = " | ".join(t for t, _ in spoken)
    assert "أمر خطير" in texts, f"approval question must be SPOKEN: {spoken}"
    assert "ألغيت" in texts, f"cancellation must be SPOKEN: {spoken}"
    assert commands.LAST_OUTCOME["intent"] == "delete_file"
    assert commands.LAST_OUTCOME["success"] is False


def test_voice_session_opens_youtube_and_says_so(monkeypatch, tmp_path):
    spoken = []
    session, _ = _make_session(["افتح يوتيوب", "اخرج"], spoken, monkeypatch, tmp_path)
    try:
        session.run()
    finally:
        session.close()
    texts = " | ".join(t for t, _ in spoken)
    assert "فتحت يوتيوب" in texts, f"command result must be SPOKEN: {spoken}"


def test_wait_for_wake_keeps_waiting_then_wakes(monkeypatch, tmp_path):
    spoken = []
    calls = {"n": 0}

    def flaky_wake():
        calls["n"] += 1
        return calls["n"] >= 3

    session = VoiceSession(
        listen_fn=lambda timeout: "اخرج",
        speak_fn=lambda text, lang="ar": spoken.append(text),
        wake_fn=flaky_wake,
        print_func=lambda *a: None,
        sleep_fn=lambda s: None,
    )
    try:
        assert session.wait_for_wake() is True
        assert calls["n"] == 3
    finally:
        session.close()


def test_wait_for_wake_timeout_returns_false(monkeypatch, tmp_path):
    session = VoiceSession(
        listen_fn=lambda timeout: None,
        speak_fn=lambda text, lang="ar": None,
        wake_fn=lambda: False,
        print_func=lambda *a: None,
        sleep_fn=lambda s: None,
    )
    try:
        assert session.wait_for_wake(timeout=0.5) is False
    finally:
        session.close()
