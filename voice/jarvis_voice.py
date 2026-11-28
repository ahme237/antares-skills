# voice/jarvis_voice.py — حلقة الصوت بتاعة جارفيس v2
# التدفق: صحيان (تسقيفة مزدوجة أو "يا جارفيس") -> "نعم يا أحمد؟"
# -> استماع -> تنفيذ عبر jarvis.main نفسه -> رد صوتي
# -> 5 ثواني سكوت بيرجعوه نايم تاني -> صحيان من جديد.
# "قف" (صوت أو كتابة) بتوقف كل حاجة — حتى الصوت.
#
# نقطة أمان أساسية: الحلقة دي مش بتنفذ أي أمر بنفسها. هي بس بتترجم
# الصوت لنص وبتديه لـ jarvis.main، فكل بوابات الأمان زي ما هي:
# الأوامر الخطيرة لسه لازم موافقة منطوقة صراحة، والصوت مش بيعدّي
# فلتر الباك-إند ولا بوابة الموافقة أبدًا.
#
# تحذير باقي (V2-H1): مفيش تمييز للمتكلم — جارفيس مبيقدرش يعرف إن اللي
# بيتكلم هو أحمد ولا التلفزيون ولا شخص تاني قرب المايك. عشان كده الأوامر
# الخطيرة في وضع الصوت لازم عبارة تأكيد أطول ("نعم، متأكد" مش "نعم" بس)،
# ونافذة البقاء صاحي بعد الرد 5 ثواني بس. ومع كده صوت من التلفزيون لسه
# ممكن يعدّي — للأوامر الخطيرة استخدم الوضع النصي، ووطّي/اكتم التلفزيون
# وأنت بتستخدم وضع الصوت.

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import commands  # noqa: E402 - عشان ANNOUNCE (رسايل الأوامر بتتقال بصوت)
import jarvis  # noqa: E402
from voice.listen import SpeechRecognizer  # noqa: E402
from voice.speak import Speaker  # noqa: E402
from voice.wake import ClapMicListener, is_voice_wake  # noqa: E402

FOLLOW_UP_TIMEOUT = 10  # ثواني سكوت بعد الرد — وبعدها جارفيس ينام تاني
# V2-H1: في وضع الصوت النافذة أقصر — 5 ثواني بس، عشان صوت غريب
# (تلفزيون/حد تاني) ميلحقش يدي أوامر بعد ما أحمد يسكت.
VOICE_FOLLOW_UP_TIMEOUT = 5
WAKE_LISTEN_CHUNK = 4   # ثواني استماع لكل محاولة صحيان بكلمة

WAKE_GREETING_AR = "نعم يا أحمد؟ أنا صاحي. اديني مهمة."
WAKE_GREETING_EN = "Yes Ahmed? I am awake. Give me a task."
GOODBYE_AR = "مع السلامة! ذاكر إنجليزي ساعتين النهاردة"


class VoiceSession:
    """جلسة صوتية واحدة. كل حاجة قابلة للحقن (listen/speak/wake)
    عشان الاختبار من غير مايك ولا سماعات."""

    def __init__(self, listen_fn=None, speak_fn=None, wake_fn=None,
                 speaker=None, recognizer=None, print_func=print,
                 sleep_fn=time.sleep):
        self.print_func = print_func
        self._sleep_fn = sleep_fn
        self._recognizer = recognizer or SpeechRecognizer()
        self._speaker = speaker or Speaker()
        self._listen_fn = listen_fn or self._default_listen
        self._speak_fn = speak_fn or self._default_speak
        self._wake_fn = wake_fn or self._default_wake
        # رسايل commands.py (فتحت يوتيوب / سؤال الموافقة / ألغيت...)
        # بتتطبع بـ print() مباشرة، فمن غير السطر ده المستخدم مش هيسمعها.
        # بنوصّلها للصوت هنا، وبنرجّعها في close().
        self._prev_announce = commands.ANNOUNCE
        commands.ANNOUNCE = lambda text: self._speak_fn(text, jarvis.detect_lang(text))
        # V2-H1: وضع الصوت بيشغّل الموافقة المشددة في commands.py
        # ("نعم، متأكد" بدل "نعم") — وبنرجّع الوضع اللي كان في close().
        self._prev_voice_mode = commands.VOICE_MODE
        commands.set_voice_mode(True)
        self._first_input = True   # أول إدخال لـ jarvis.main = "جارفيس" (صحيان خلص)
        self._sleeping = False     # جارفيس نايم جوّه jarvis.main؟ (بعد "قف"/سكوت)
        self._clap_listener = None

    # ---------- البناء الافتراضي (مايك حقيقي) ----------

    def _default_listen(self, timeout):
        """استمع جملة واحدة. None = سكوت أو كلام مش مفهوم."""
        try:
            return self._recognizer.listen_once(timeout=timeout)
        except RuntimeError as e:
            self.print_func(f"جارفيس: مشكلة في الاستماع: {e}")
            return None

    def _default_speak(self, text, lang="ar"):
        self._speaker.speak(text, lang=lang)

    def _default_wake(self):
        """صحيان حقيقي: تسقيفة مزدوجة أولًا، وبعدين كلمة صحيان بالصوت."""
        if self._clap_listener is None:
            self._clap_listener = ClapMicListener()
            if not self._clap_listener.available:
                self.print_func("جارفيس: " + (self._clap_listener.error or ""))
                self.print_func("جارفيس: الصحيان بالتسقيف مش متاح — هصحى بكلمة (يا جارفيس) بس.")
        if self._clap_listener is not None and self._clap_listener.available:
            if self._clap_listener.poll():
                self.print_func("جارفيس: 👏 سمعت تسقيفتين — صحيت!")
                return True
        try:
            heard = self._recognizer.listen_once(
                timeout=WAKE_LISTEN_CHUNK, phrase_time_limit=WAKE_LISTEN_CHUNK)
        except RuntimeError:
            return False
        return bool(heard) and is_voice_wake(heard)

    def close(self):
        commands.ANNOUNCE = self._prev_announce
        commands.set_voice_mode(self._prev_voice_mode)
        if self._clap_listener is not None:
            self._clap_listener.close()
            self._clap_listener = None

    # ---------- الجسر بين الصوت وjarvis.main النصي ----------

    def _voice_input(self, prompt=""):
        """دالة الإدخال اللي jarvis.main بيناديها.
        أول مرة: "جارفيس" (الصحيان حصل برّه أصلًا).
        بعدها: نص منطوق؛ سكوت 5 ثواني -> "قف" (ينام)؛
        ولو نايم أصلًا وسكت تاني -> "" (جارفيس بيتجاهل الفاضي).
        نتائج STT الفاضية بتتخطى بحلقة (مش استدعاء متكرر — V2-L11)."""
        if self._first_input:
            self._first_input = False
            return "جارفيس"
        while True:
            heard = self._listen_fn(VOICE_FOLLOW_UP_TIMEOUT)
            if heard is None:
                if not self._sleeping:
                    self._sleeping = True
                    return "قف"
                return ""
            text = str(heard).strip()
            if not text:
                continue
            low = text.lower()
            if low in ("قف", "stop"):
                self._sleeping = True
            else:
                self._sleeping = False
            return text

    def _voice_print(self, *args):
        """دالة الطباعة اللي jarvis.main بيناديها.
        بتطبع على الكونسول دايمًا، وبتنطق بس سطور "جارفيس: ..."
        (سطور التشغيل بتتطبع بس — مش بتتقال بصوت)."""
        text = " ".join(str(a) for a in args)
        self.print_func(text)
        if args and str(args[0]).strip() == "جارفيس:" and len(args) > 1:
            reply = " ".join(str(a) for a in args[1:]).strip()
            if reply:
                self._speak_fn(reply, jarvis.detect_lang(reply))

    # ---------- التشغيل ----------

    def wait_for_wake(self, timeout=None):
        """استنى الصحيان (تسقيف/كلمة). يرجّع True أول ما يصحى،
        وFalse لو عدّى الـ timeout (أو None = استنى على طول)."""
        started = time.monotonic()
        while True:
            if self._wake_fn():
                return True
            if timeout is not None and time.monotonic() - started >= timeout:
                return False
            self._sleep_fn(0.2)

    def run(self, show_hud=False):
        """جلسة صوتية كاملة: صحيان -> جارفيس نصي بصوت -> خروج بـ 'اخرج'."""
        self.print_func("جارفيس نايم بالصوت... صفّق مرتين أو قول (يا جارفيس) عشان تصحّيه.")
        self.print_func("Jarvis is sleeping (voice mode)... double-clap or say (ya Jarvis) to wake him.")
        try:
            self.wait_for_wake()
            self._speak_fn(WAKE_GREETING_AR, "ar")
            self._first_input = True
            self._sleeping = False
            # التحية اتقالت خلاص هنا — فبنقول لـ jarvis.main ميقولهاش تاني
            # لما أول إدخال ("جارفيس") يصحّيه (voice_greeting_done=True).
            jarvis.main(input_func=self._voice_input,
                        print_func=self._voice_print,
                        show_hud=show_hud, voice_greeting_done=True)
        except KeyboardInterrupt:
            self.print_func("\nجارفيس: " + GOODBYE_AR)
        finally:
            self.close()


def run_voice(show_hud=False, **session_kwargs):
    """دالة مريحة: شغّل جلسة صوتية (الافتراضي: مايك حقيقي)."""
    session = VoiceSession(**session_kwargs)
    session.run(show_hud=show_hud)


if __name__ == "__main__":
    run_voice(show_hud="--hud" in sys.argv)
