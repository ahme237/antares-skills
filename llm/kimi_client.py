# llm/kimi_client.py — عميل Kimi (Moonshot AI) بتاع جارفيس (مكتبة قياسية بس).
#
# بصراحة:
# - Kimi K2 موديل ضخم (حوالي تريليون بارامتر، 32 مليار شغالة في كل كلمة)
#   ومستحيل يشتغل أوفلاين على جهاز أحمد — ده عميل API أونلاين بس، بيتكلم
#   مع Moonshot عبر واجهة متوافقة مع OpenAI على https://api.moonshot.ai/v1.
#   من غير إنترنت، Kimi مش متاح أصلًا، وجارفيس بيكمّل بـ Qwen المحلي.
# - المفتاح بييجي من مدير المفاتيح llm/keys.py بس (متغير بيئة أولًا، بعدين
#   ملف .env المحلي) — عمره ما بيتقرأ من os.environ هنا مباشرة، وعمره ما
#   بيتكتب في الكود ولا بيتلوج ولا بيترفع. مفتاح مش موجود = كل الدوال
#   بترجّع None/False بهدوء، من غير ما تبعت أي طلب.
# - بوابة البُعد: Kimi سيرفر بعيد، يعني أسئلة أحمد بتطلع من الجهاز — عشان
#   كده العميل بيرفض يشتغل أصلًا إلا بـ JARVIS_LLM_ALLOW_REMOTE=1 الصريح،
#   زي ما llm/client.py بيعمل مع أي عنوان بعيد.
# - نصوص الأمان (SYSTEM_PROMPT_*) مش مكررة هنا — مستعارة من llm/client.py.
#   وفحص الكود المولّد هو نفسه بتاع Qwen (_scan_generated_code): أي كود
#   فيه os.system / eval / مسح ملفات بيرجع رفض بدل الكود.
# - الموديل الافتراضي "kimi-k2-0711" (من متغير JARVIS_KIMI_MODEL)، والـ API
#   مدفوع بالتوكن — راجع الأسعار وحدّد ميزانية في حساب Moonshot قبل الاستخدام.

import json
import os
import re
import time
import urllib.error
import urllib.request

try:
    from llm.client import (SYSTEM_PROMPT_AR, SYSTEM_PROMPT_EN,
                            SYSTEM_PROMPT_CODE, REFUSED_NAME, REFUSAL_AR,
                            REFUSAL_EN, _scan_generated_code)
except Exception:  # noqa: BLE001 - شغّل من جوه مجلد llm/ نفسه
    try:
        from client import (SYSTEM_PROMPT_AR, SYSTEM_PROMPT_EN,
                            SYSTEM_PROMPT_CODE, REFUSED_NAME, REFUSAL_AR,
                            REFUSAL_EN, _scan_generated_code)
    except Exception as exc:  # noqa: BLE001
        raise ImportError(
            "llm/kimi_client.py needs llm/client.py (system prompts + "
            "code scanner) — it is not a standalone client.") from exc

try:
    from llm.keys import get_key as _get_key
except Exception:  # noqa: BLE001 - شغّل من جوه مجلد llm/ نفسه
    try:
        from keys import get_key as _get_key
    except Exception as exc:  # noqa: BLE001
        raise ImportError(
            "llm/kimi_client.py needs llm/keys.py (API key manager).") from exc

DEFAULT_API_URL = "https://api.moonshot.ai/v1"
DEFAULT_MODEL = "kimi-k2-0711"

_AVAILABILITY_CACHE_S = 30


class KimiClient:
    """عميل Moonshot API: GET /models للفحص، POST /chat/completions للسؤال."""

    def __init__(self, api_url=None, model=None, api_key=None):
        self.api_url = (api_url or os.environ.get("JARVIS_KIMI_API_URL")
                        or DEFAULT_API_URL).rstrip("/")
        self.model = model or os.environ.get("JARVIS_KIMI_MODEL") or DEFAULT_MODEL
        # المفتاح من مدير المفاتيح بس — env أولًا، بعدين .env المحلي.
        # api_key هنا برامتر اختياري للحقن في الاختبارات بس.
        self.api_key = api_key if api_key is not None else _get_key("kimi")
        self._available_cache = None
        self._available_at = 0.0
        # (أمان) Kimi بعيد — أسئلة أحمد هتطلع من الجهاز. مرفوض إلا بإذن صريح.
        if os.environ.get("JARVIS_LLM_ALLOW_REMOTE") != "1":
            raise ValueError(
                "Kimi is a remote API — prompts would leave this device. "
                "Set JARVIS_LLM_ALLOW_REMOTE=1 only if you really mean it, "
                "or use Qwen locally (offline).")

    # ---------- طبقة HTTP (مكتبة قياسية بس) ----------

    def _request(self, method, path, payload=None, timeout=10):
        """يرجّع (status, dict) أو None لو أي حاجة فشلت — عمره ما بيرمي
        استثناء، وعمره ما بيبعت طلب لو المفتاح مش موجود."""
        if not self.api_key:
            return None
        try:
            data = json.dumps(payload).encode("utf-8") if payload is not None else None
            req = urllib.request.Request(
                self.api_url + path, data=data, method=method,
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001 - فشل الشبكة = Kimi مش متاح، مش خطأ قاتل
            return None

    # ---------- التوفر ----------

    def is_available(self):
        """True لو المفتاح موجود وسيرفر Moonshot بيرد على /models.
        فحص رخيص (مفيهوش توليد إجابة) والنتيجة بتتخزن 30 ثانية.
        مفتاح مش موجود = False من غير أي طلب شبكة."""
        if not self.api_key:
            return False
        now = time.monotonic()
        if (self._available_cache is not None
                and now - self._available_at < _AVAILABILITY_CACHE_S):
            return self._available_cache
        result = self._request("GET", "/models", timeout=5)
        self._available_cache = bool(result and result[0] == 200)
        self._available_at = now
        return self._available_cache

    def status_text(self, lang="ar"):
        """سطر حالة صادق لعرضه على أحمد — بيقول الحقيقة مش تخمين."""
        if not self.api_key:
            return ("Kimi مش مفعّل — مفيش مفتاح API. ضيف مفتاحك من llm/keys.py "
                    "أو متغير JARVIS_KIMI_API_KEY، وشوف LLM-DUAL-SETUP.md."
                    if lang == "ar" else
                    "Kimi is not enabled — no API key. Add your key via "
                    "llm/keys.py or JARVIS_KIMI_API_KEY; see LLM-DUAL-SETUP.md.")
        if not self.is_available():
            return (f"Kimi مش بيرد دلوقتي — {self.model} على {self.api_url}. "
                    "بجاوب بـ Qwen المحلي لحد ما يرجع."
                    if lang == "ar" else
                    f"Kimi is not responding — {self.model} on {self.api_url}. "
                    "Answering with local Qwen until it is back.")
        return (f"Kimi شغال أونلاين: {self.model} على {self.api_url}."
                if lang == "ar" else
                f"Kimi is online: {self.model} on {self.api_url}.")

    # ---------- السؤال ----------

    def _chat(self, messages, timeout=120):
        """ينادي /chat/completions ويرجّع نص أول رد، أو None لو فشل."""
        result = self._request("POST", "/chat/completions",
                               {"model": self.model, "messages": messages,
                                "stream": False}, timeout=timeout)
        if not result or result[0] != 200:
            return None
        choices = result[1].get("choices") or []
        if not choices:
            return None
        content = ((choices[0].get("message") or {}).get("content") or "").strip()
        return content or None

    def ask(self, prompt, lang="ar", timeout=120):
        """يسأل Kimi سؤال مفتوح. يرجّع نص الإجابة أو None لو فشل.
        None معناها: جارفيس يقول إنه مش عارف — مش يفبرك إجابة."""
        if not prompt or not str(prompt).strip():
            return None
        system = SYSTEM_PROMPT_AR if lang == "ar" else SYSTEM_PROMPT_EN
        return self._chat([{"role": "system", "content": system},
                           {"role": "user", "content": str(prompt)}],
                          timeout=timeout)

    def ask_code(self, description, lang="ar", timeout=120):
        """يولّد دالة بايثون من وصف. يرجّع (اسم، كود، اختبار) أو None.
        نفس عقد LLMClient.ask_code بالظبط — والفحص الأمني نفسه: لو الكود
        فيه os.system / eval / exec / shell=True / pickle / مسح ملفات،
        بيرجّع رفض (name == "refused") بدل الكود — ومش بيتحفظ أبدًا."""
        text = self._chat([{"role": "system", "content": SYSTEM_PROMPT_CODE},
                           {"role": "user",
                            "content": f"Task: {description}"}],
                          timeout=timeout)
        if not text:
            return None
        blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
        code = blocks[0].strip() if blocks else text.strip()
        if "def " not in code:
            return None
        refusal = _scan_generated_code(code)
        if refusal is not None:
            msg = REFUSAL_AR if lang == "ar" else REFUSAL_EN
            return REFUSED_NAME, f"{msg}\n({refusal})", ""
        match = re.search(r"def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", code)
        name = match.group(1) if match else "generated_function"
        test_code = ""
        if len(blocks) > 1 and "def test" in blocks[1]:
            test_code = blocks[1].strip()
        else:
            test_code = (f"def test_{name}():\n"
                         f"    assert callable({name})\n")
        return name, code, test_code
