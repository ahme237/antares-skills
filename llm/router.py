# llm/router.py — موجّه النموذجين بتاع جارفيس (Qwen محلي + Kimi أونلاين).
#
# الحقيقة اللي لازم تتقال لأحمد صراحة: "النظام" بيشتغل أونلاين وأوفلاين،
# بس Kimi K2 نفسه مستحيل يشتغل أوفلاين على جهازه (تريليون بارامتر) —
# الأوفلاين = Qwen المحلي عبر Ollama بس، والأونلاين بيضيف Kimi عبر API،
# ولو Kimi وقع أو مفيش إنترنت، جارفيس بيرجع لـ Qwen تلقائيًا، ولو الاتنين
# وقعوا بيرجع للمعرفة المحفوظة (بيرجّع None — عمره ما بيفبرك إجابة).
#
# قاعدة التوجيه (موثقة هنا وفي README):
# - JARVIS_LLM_PROVIDER=qwen  -> Qwen بس، Kimi عمره ما بيتجرّب (وضع الأوفلاين النقي).
# - JARVIS_LLM_PROVIDER=kimi  -> Kimi أولًا، و Qwen بديل لو Kimi فشل.
# - JARVIS_LLM_PROVIDER=auto (الافتراضي) -> مهمة code/reasoning و Kimi جاهز
#   يبقى Kimi أولًا ثم Qwen؛ أي مهمة تانية (general/simple) أو Kimi مش جاهز
#   يبقى Qwen أولًا ثم Kimi. ولو الاتنين رجّعوا None، النتيجة None.
# - "Kimi جاهز" يعني التلاتة معًا: JARVIS_KIMI_ENABLED=1 + المفتاح موجود
#   (من llm/keys.py) + JARVIS_LLM_ALLOW_REMOTE=1. أي واحدة ناقصة = Kimi
#   مش بيتجرّب أصلًا — fail closed.
# - رفض أمني مش فشل: لو مزود رفض توليد كود خطير (name == "refused")،
#   الموجّه بيرجّع الرفض فورًا ومش بيجرّب المزود التاني عشان يجيب الكود.
#
# قيمة الرجوع: ask() بترجّع (provider, text) أو None — provider هي
# "qwen" أو "kimi" عشان اللي بينادي يعرف مين اللي جاوب. و ask_text() غلاف
# بيرجّع النص بس (توافق مع LLMClient.ask). و ask_code() بترجّع
# (provider, (name, code, test)) أو (provider, refused-tuple) أو None.
#
# ملحوظة: الربط في jarvis.py (استخدام الموجّه بدل LLMClient مباشرة، وأمر
# "حالة الموديل" اللي يوري المزودين) خطوة تانية لسه متعملتش — الموجّه هنا
# مكتبة جاهزة ومختبرة بس، مش شغال في جارفيس لحد ما يتربط.

import os

try:
    from llm.client import LLMClient
except Exception:  # noqa: BLE001 - شغّل من جوه مجلد llm/ نفسه
    from client import LLMClient

try:
    from llm.kimi_client import KimiClient
except Exception:  # noqa: BLE001 - شغّل من جوه مجلد llm/ نفسه
    from kimi_client import KimiClient

try:
    from llm.client import REFUSED_NAME
except Exception:  # noqa: BLE001
    REFUSED_NAME = "refused"

_CODE_TASKS = ("code", "reasoning")


class DualLLMRouter:
    """يوجّه الأسئلة بين Qwen المحلي و Kimi الأونلاين."""

    def __init__(self, qwen_client=None, kimi_client=None):
        provider = (os.environ.get("JARVIS_LLM_PROVIDER") or "auto").strip().lower()
        self.provider_pref = provider if provider in ("qwen", "kimi", "auto") else "auto"
        self.kimi_enabled = os.environ.get("JARVIS_KIMI_ENABLED") == "1"
        try:
            self.qwen = qwen_client if qwen_client is not None else LLMClient()
        except Exception:  # noqa: BLE001 - Qwen مش متاح = None، مش crash
            self.qwen = None
        self.kimi = None
        if self.kimi_enabled:
            try:
                self.kimi = kimi_client if kimi_client is not None else KimiClient()
            except Exception:  # noqa: BLE001 - مفتاح ناقص/إذن بعيد ناقص = Kimi مش جاهز
                self.kimi = None

    # ---------- الجاهزية ----------

    def _kimi_ready(self):
        """True لو Kimi ينفع يتجرّب: مفعّل + العميل اتبنى + المفتاح موجود."""
        return bool(self.kimi_enabled and self.kimi is not None
                    and getattr(self.kimi, "api_key", None))

    def _order(self, task):
        """ترتيب المحاولة: قايمة [(provider, client)] حسب المهمة والإعدادات."""
        kimi_ready = self._kimi_ready()
        if self.provider_pref == "qwen":
            return [("qwen", self.qwen)]
        if self.provider_pref == "kimi":
            order = [("kimi", self.kimi)] if kimi_ready else []
            order.append(("qwen", self.qwen))
            return order
        # auto
        if task in _CODE_TASKS and kimi_ready:
            return [("kimi", self.kimi), ("qwen", self.qwen)]
        order = [("qwen", self.qwen)]
        if kimi_ready:
            order.append(("kimi", self.kimi))
        return order

    # ---------- السؤال ----------

    def ask(self, prompt, lang="ar", task="general", timeout=120):
        """يرجّع (provider, text) أو None لو الاتنين فشلوا.
        provider هي "qwen" أو "kimi" — عشان اللي بينادي يعرف مين جاوب."""
        if not prompt or not str(prompt).strip():
            return None
        for name, client in self._order(task):
            if client is None:
                continue
            try:
                text = client.ask(prompt, lang=lang, timeout=timeout)
            except Exception:  # noqa: BLE001 - مزود وقع = جرّب اللي بعده
                text = None
            if text:
                return (name, text)
        return None

    def ask_text(self, prompt, lang="ar", task="general", timeout=120):
        """غلاف بيرجّع النص بس (توافق مع LLMClient.ask) أو None."""
        result = self.ask(prompt, lang=lang, task=task, timeout=timeout)
        return result[1] if result else None

    def ask_code(self, description, lang="ar", timeout=120):
        """يرجّع (provider, (name, code, test)) أو None.
        الرفض الأمني (name == "refused") بيرجع فورًا من غير ما يجرّب
        المزود التاني — الرفض مش فشل، والمزود التاني مش هيتجرّب عشان
        يجيب الكود الخطير من طريق تاني."""
        for name, client in self._order("code"):
            if client is None:
                continue
            try:
                result = client.ask_code(description, lang=lang, timeout=timeout)
            except Exception:  # noqa: BLE001 - مزود وقع = جرّب اللي بعده
                result = None
            if result is None:
                continue
            if result[0] == REFUSED_NAME:
                return (name, result)
            return (name, result)
        return None

    # ---------- الحالة ----------

    def status_text(self, lang="ar"):
        """سطر حالة صادق عن المزودين الاتنين — بيقول الحقيقة مش تخمين."""
        if self.qwen is None:
            qwen_line = ("Qwen: مش متاح — عميل Ollama مش قادر يتبنى."
                         if lang == "ar" else
                         "Qwen: unavailable — Ollama client could not start.")
        else:
            qwen_line = "Qwen: " + self.qwen.status_text(lang)
        if not self.kimi_enabled:
            kimi_line = ("Kimi: مطفي — فعّله بـ JARVIS_KIMI_ENABLED=1 بعد ما تضيف مفتاحك."
                         if lang == "ar" else
                         "Kimi: off — enable with JARVIS_KIMI_ENABLED=1 after adding your key.")
        elif self.kimi is None:
            kimi_line = ("Kimi: مش جاهز — المفتاح ناقص أو الإذن البعيد "
                         "(JARVIS_LLM_ALLOW_REMOTE=1) ناقص."
                         if lang == "ar" else
                         "Kimi: not ready — key missing or remote permission "
                         "(JARVIS_LLM_ALLOW_REMOTE=1) missing.")
        else:
            kimi_line = "Kimi: " + self.kimi.status_text(lang)
        sep = "\n" if lang == "ar" else "\n"
        return qwen_line + sep + kimi_line
