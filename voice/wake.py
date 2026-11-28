# voice/wake.py — الصحيان بالتسقيف المزدوج أو بكلمة "يا جارفيس"
# فكرة الكشف: التسقيفة طفرة طاقة قصيرة وحادة. تسقيفتين ورا بعض بفاصل
# 0.15–0.6 ثانية = صحيان. أي حاجة تانية (تسقيفة واحدة، خبطة باب،
# تلفزيون شغال، ضوضاء مستمرة، سكوت) = مش صحيان.
# الكاشف شغال على إطارات RMS مع خلفية متكيفة (وسيط آخر 1.5 ثانية)،
# فالصوت المستمر العالي بيرفع الخلفية وبيبطل يتعدّ طفرة.
# من غير أي اعتماديات غير NumPy — وبيتختبر على صوت اصطناعي.

from collections import deque
from statistics import median

import numpy as np

# كلمة الصحيان: عربي أو إنجليزي.
WAKE_WORDS_AR = ("جارفيس", "يا جارفيس")
WAKE_WORDS_EN = ("jarvis",)


def is_voice_wake(text):
    """True لو النص فيه كلمة الصحيان (جارفيس / jarvis) — بأي صياغة."""
    if not text:
        return False
    if "جارفيس" in text:
        return True
    return "jarvis" in text.strip().lower()


class ClapDetector:
    """كاشف تسقيف مزدوج على تدفق صوتي (streaming).

    feed(samples) بيرجّع True مرة واحدة لحظة ما يكتشف التسقيفة التانية.
    samples: مصفوفة NumPy (float في [-1, 1] أو int16) — أي طول.
    """

    def __init__(self, sample_rate=16000, frame_ms=20, threshold=0.30,
                 background_factor=3.0, min_gap_s=0.15, max_gap_s=0.6,
                 refractory_s=1.0, background_window_s=1.5):
        self.sample_rate = int(sample_rate)
        self.frame_len = max(1, int(self.sample_rate * frame_ms / 1000))
        self.threshold = float(threshold)
        self.background_factor = float(background_factor)
        self.min_gap_s = float(min_gap_s)
        self.max_gap_s = float(max_gap_s)
        self.refractory_s = float(refractory_s)
        self.background_window_s = float(background_window_s)
        self._t = 0.0
        self._window = deque()  # (وقت الإطار، RMS) — لحساب الخلفية المتكيفة
        self._in_event = False
        self._event_start = 0.0
        self._last_event_end = None
        self._refractory_until = 0.0

    def reset(self):
        """ينسى أي تسقيفة سابقة — للاختبار أو بعد صحيان."""
        self._t = 0.0
        self._window.clear()
        self._in_event = False
        self._last_event_end = None
        self._refractory_until = 0.0

    def feed(self, samples):
        """يطعّم عينات صوتية جديدة. يرجّع True لو اكتشف تسقيفة مزدوجة."""
        arr = np.asarray(samples)
        if arr.size == 0:
            return False
        if np.issubdtype(arr.dtype, np.integer):
            arr = arr.astype(np.float64) / 32768.0
        else:
            arr = arr.astype(np.float64)
        woke = False
        for i in range(0, len(arr), self.frame_len):
            frame = arr[i:i + self.frame_len]
            if len(frame) == 0:
                continue
            rms = float(np.sqrt(np.mean(frame ** 2)))
            t = self._t
            self._t += len(frame) / self.sample_rate
            bg = max(median([r for _, r in self._window]) if self._window else 0.0, 0.02)
            spike = rms >= self.threshold and rms >= self.background_factor * bg
            if t < self._refractory_until:
                spike = False
            if spike and not self._in_event:
                self._in_event = True
                self._event_start = t
                if self._last_event_end is not None:
                    gap = self._event_start - self._last_event_end
                    if self.min_gap_s <= gap <= self.max_gap_s:
                        woke = True
                        self._refractory_until = t + self.refractory_s
                        self._last_event_end = None
                        self._in_event = False
            elif not spike and self._in_event:
                self._in_event = False
                self._last_event_end = t
            self._window.append((t, rms))
            while self._window and self._window[0][0] < t - self.background_window_s:
                self._window.popleft()
        return woke


def detect_double_clap(samples, sample_rate=16000, **kwargs):
    """دالة مريحة: هل المصفوفة الصوتية كلها فيها تسقيفة مزدوجة؟"""
    detector = ClapDetector(sample_rate=sample_rate, **kwargs)
    chunk = int(sample_rate * 0.5)  # نطعّمها نص ثانية بنص ثانية (زي الستريم)
    for i in range(0, len(samples), chunk):
        if detector.feed(samples[i:i + chunk]):
            return True
    return False


class ClapMicListener:
    """يستمع للمايك الحي عبر PyAudio ويطعّم ClapDetector.

    متاح بس لو PyAudio مثبّتة والجهاز فيه مايك. لو مش متاح،
    available=False وpoll() بيرجّع False من غير ما يوقّع حاجة —
    وده اللي بيحصل على جهاز من غير مايك (زي الـ VM هنا).
    """

    def __init__(self, sample_rate=16000, chunk=1024, device_index=None,
                 detector=None):
        self.sample_rate = sample_rate
        self.chunk = chunk
        self.detector = detector or ClapDetector(sample_rate=sample_rate)
        self.available = False
        self.error = None
        self._stream = None
        self._pyaudio = None
        try:
            import pyaudio
            pa = pyaudio.PyAudio()
            self._stream = pa.open(
                format=pyaudio.paInt16, channels=1, rate=sample_rate,
                input=True, input_device_index=device_index,
                frames_per_buffer=chunk)
            self._pyaudio = pa
            self.available = True
        except Exception as e:  # noqa: BLE001 - غياب المايك مش خطأ قاتل
            self.error = (f"الميكروفون مش متاح للتسقيف الحي: {e}. "
                          "اتأكد إن سماعة HP متوصلّة USB وإن PyAudio مثبّتة "
                          "(pip install PyAudio) وإن ويندوز سامح للمايك.")

    def poll(self):
        """يقرأ قطعة صوت واحدة ويرجّع True لو اكتشف تسقيفة مزدوجة."""
        if not self.available or self._stream is None:
            return False
        try:
            data = self._stream.read(self.chunk, exception_on_overflow=False)
        except Exception:  # noqa: BLE001 - قراءة فاشلة = مفيش تسقيف
            return False
        samples = np.frombuffer(data, dtype=np.int16)
        return self.detector.feed(samples)

    def close(self):
        try:
            if self._stream is not None:
                self._stream.stop_stream()
                self._stream.close()
            if self._pyaudio is not None:
                self._pyaudio.terminate()
        except Exception:  # noqa: BLE001 - القفل مش لازم يوقّع البرنامج
            pass
        self.available = False
