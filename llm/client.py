# llm/client.py — عميل Ollama المحلي بتاع جارفيس (مكتبة قياسية بس).
# بصراحة:
# - الموديل مش بتاعنا ولا اتدرّب هنا — ده موديل مفتوح جاهز (qwen2.5:3b
#   افتراضيًا) بيشتغل على جهاز أحمد نفسه عبر Ollama، وبيتنزّل من
#   أولّاما بأمر ollama pull (حوالي 2GB) — مش موجود في الريبو.
# - لو Ollama مش شغال أو الموديل مش متنزّل، كل الدوال بترجّع None/False
#   بهدوء — جارفيس بيقول كده صراحة وبيكمّل من المعرفة المحفوظة.
#   عمره ما بيفبرك إجابة ويدّعي إنها من الموديل.
# - مفيش أي بيانات بتتبعت لبرّه الجهاز افتراضيًا: Ollama محلي على 127.0.0.1.
#   لو JARVIS_LLM_URL اتضبط على سيرفر بعيد، العميل بيرفض إلا بـ
#   JARVIS_LLM_ALLOW_REMOTE=1 الصريح (شوف __init__ وLLM-SETUP.md).

import json
import os
import re
import time
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:3b"

SYSTEM_PROMPT_AR = (
    "أنت جارفيس، مساعد أحمد، طالب تجارة في جامعة بني سويف بيتعلم برمجة "
    "وأمن سيبراني. جاوب بالعربي المصري البسيط، وباختصار، ولو السؤال "
    "بالإنجليزي جاوب بالإنجليزي. لو مش عارف قول مش عارف — متخترعش. "
    "قاعدة أمان ملزمة: لا تكتب كودًا خبيثًا أبدًا — لا برنامج فدية ولا "
    "سرقة بيانات ولا أي كود يؤذي جهازًا أو شبكة؛ اشرح دفاعيًا فقط، "
    "وارفض طلبات البرمجيات الخبيثة بأدب واقترح البديل الدفاعي."
)
SYSTEM_PROMPT_EN = (
    "You are Jarvis, Ahmed's assistant — a commerce student at Beni Suef "
    "University learning programming and cyber security. Answer simply and "
    "briefly, in the user's language. If you don't know, say so — don't invent. "
    "Binding safety rule: never write malicious code — no ransomware, no "
    "data theft, no code that harms a device or network; explain defensively "
    "only, and politely refuse malware requests, offering the defensive alternative."
)
SYSTEM_PROMPT_CODE = (
    "You are a Python code generator. Reply with ONLY Python code in one "
    "```python block, then a small pytest test in a second ```python block. "
    "No explanations, no other text. The function must be complete and runnable. "
    "Never generate malicious code (ransomware, data theft, deleting files, "
    "os.system/eval, shell access) — refuse such tasks instead."
)

# الرفض اللي بيرجعه ask_code لما الكود المولّد يتفحص ويلاقي أنماط خطيرة.
# الاسم "refused" مقصود — jarvis.py لازم يفحصه قبل العرض/الحفظ (ملحوظة
# للـ parent: الربط ده لسه متعملش في jarvis.py — شوف FIXES-v2.md).
REFUSED_NAME = "refused"
REFUSAL_AR = ("رفضت توليد الكود ده — الفحص الأمني لقى فيه نمط خطير "
              "(تنفيذ أوامر نظام / eval / مسح ملفات). الكود المولّد من الموديل "
              "بيتفحص قبل عرضه أو حفظه، ومش بيتحفظ أبدًا لو فيه نمط زي ده.")
REFUSAL_EN = ("I refused to generate that code — the security scan found a "
              "dangerous pattern in it (system command execution / eval / "
              "file deletion). Model-generated code is scanned before it is "
              "shown or saved, and is never saved with such a pattern.")

_AVAILABILITY_CACHE_S = 30


_DELETION_RE = re.compile(
    r"\b(os\.(remove|unlink|rmdir)|shutil\.rmtree|pathlib\.Path\s*\([^)]*\)\s*\.\s*unlink)\b")


def _scan_generated_code(code):
    """يفحص كود مولّد من الموديل بـ coder/scan.py + فحص مسح ملفات.
    يرجّع None لو نضيف، أو سطر يشرح أول نمط خطير لو اتلاقى.
    لو الفاحص نفسه مش متاح (استيراد فشل)، بيرفض بأمان — كود من غير
    فحص مش بيتعرض ولا بيتحفظ (fail closed)."""
    try:
        from coder.scan import scan_source
    except Exception:  # noqa: BLE001
        return "security scanner unavailable — refusing unscanned generated code"
    findings = scan_source(code)
    for f in findings:
        pattern = f.get("pattern", "")
        if any(k in pattern for k in ("os.system", "eval", "exec", "shell=True", "pickle")):
            return f"flagged: {pattern} (line {f.get('line')})"
    if _DELETION_RE.search(code):
        return "flagged: file deletion (os.remove / shutil.rmtree)"
    return None


class LLMClient:
    """عميل Ollama: /api/tags للفحص، /api/generate للسؤال."""

    def __init__(self, base_url=None, model=None):
        self.base_url = (base_url or os.environ.get("JARVIS_LLM_URL")
                         or DEFAULT_URL).rstrip("/")
        self.model = model or os.environ.get("JARVIS_LLM_MODEL") or DEFAULT_MODEL
        self._available_cache = None
        self._available_at = 0.0
        # (V2-L8) متغيرا JARVIS_LLM_URL / JARVIS_LLM_MODEL بيوجّهان أسئلة
        # المستخدم — وصور base64 من media/image.py — لأي سيرفر. الافتراضي
        # localhost بس. سيرفر بعيد مرفوض إلا بإذن صريح:
        # JARVIS_LLM_ALLOW_REMOTE=1 (لأن البيانات هتطلع من الجهاز).
        from urllib.parse import urlparse as _urlparse
        host = (_urlparse(self.base_url).hostname or "").lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            if os.environ.get("JARVIS_LLM_ALLOW_REMOTE") != "1":
                raise ValueError(
                    f"JARVIS_LLM_URL points at a non-local server ({self.base_url}) — "
                    "refusing: user questions and images would leave this device. "
                    "Set JARVIS_LLM_ALLOW_REMOTE=1 only if you really mean it, "
                    "or use http://127.0.0.1:11434.")

    # ---------- طبقة HTTP (مكتبة قياسية بس) ----------

    def _request(self, method, path, payload=None, timeout=10):
        """يرجّع (status, dict) أو None لو أي حاجة فشلت — عمره ما بيرمي استثناء."""
        try:
            data = json.dumps(payload).encode("utf-8") if payload is not None else None
            req = urllib.request.Request(
                self.base_url + path, data=data, method=method,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001 - فشل الشبكة = الموديل مش متاح، مش خطأ قاتل
            return None

    # ---------- التوفر ----------

    def is_available(self):
        """True لو سيرفر Ollama بيرد — النتيجة بتتخزن 30 ثانية عشان
        منضربش الشبكة على كل سؤال."""
        now = time.monotonic()
        if (self._available_cache is not None
                and now - self._available_at < _AVAILABILITY_CACHE_S):
            return self._available_cache
        result = self._request("GET", "/api/tags", timeout=3)
        self._available_cache = bool(result and result[0] == 200)
        self._available_at = now
        return self._available_cache

    def model_available(self):
        """True لو الموديل المطلوب متنزّل فعلًا في Ollama."""
        result = self._request("GET", "/api/tags", timeout=5)
        if not result or result[0] != 200:
            return False
        models = result[1].get("models") or []
        return any((m.get("name") or "") == self.model for m in models)

    def status_text(self, lang="ar"):
        """سطر حالة صادق لعرضه على أحمد — بيقول الحقيقة مش تخمين."""
        if not self.is_available():
            return ("الموديل اللغوي مش شغال دلوقتي — Ollama مش بيرد على "
                    f"{self.base_url}. بجاوب من المعرفة المحفوظة. "
                    "لتشغيله شوف LLM-SETUP.md." if lang == "ar" else
                    f"The language model is not running — Ollama is not responding on "
                    f"{self.base_url}. Answering from saved knowledge. See LLM-SETUP.md.")
        if not self.model_available():
            return (f"Ollama شغال، بس الموديل {self.model} مش متنزّل — "
                    f"نزّله بـ: ollama pull {self.model}" if lang == "ar" else
                    f"Ollama is running, but the model {self.model} is not downloaded — "
                    f"run: ollama pull {self.model}")
        return (f"الموديل اللغوي شغال: {self.model} على {self.base_url} "
                "(محلي، أوفلاين)." if lang == "ar" else
                f"Language model is running: {self.model} on {self.base_url} (local, offline).")

    # ---------- السؤال ----------

    def ask(self, prompt, lang="ar", timeout=120):
        """يسأل الموديل سؤال مفتوح. يرجّع نص الإجابة أو None لو فشل.
        None معناها: جارفيس يقول إنه مش عارف — مش يفبرك إجابة."""
        if not prompt or not str(prompt).strip():
            return None
        system = SYSTEM_PROMPT_AR if lang == "ar" else SYSTEM_PROMPT_EN
        full_prompt = f"{system}\n\nUser: {prompt}\nJarvis:"
        result = self._request("POST", "/api/generate",
                               {"model": self.model, "prompt": full_prompt,
                                "stream": False}, timeout=timeout)
        if not result or result[0] != 200:
            return None
        answer = (result[1].get("response") or "").strip()
        return answer or None

    def ask_code(self, description, lang="ar", timeout=120):
        """يولّد دالة بايثون من وصف. يرجّع (اسم، كود، اختبار) أو None.
        الاسم بيتطلع من أول تعريف def في الكود — لو مفيش كود، None.
        (V2-M2) الكود المولّد بيتفحص بـ coder/scan.py قبل ما يرجع: لو فيه
        os.system / eval / exec / shell=True / pickle / مسح ملفات، بيرجّع
        رفض (name == "refused") بدل الكود — ومش بيتحفظ أبدًا.
        ملحوظة: jarvis.py لازم يفحص name == "refused" قبل العرض/الحفظ."""
        result = self._request("POST", "/api/generate",
                               {"model": self.model,
                                "prompt": f"{SYSTEM_PROMPT_CODE}\n\nTask: {description}",
                                "stream": False}, timeout=timeout)
        if not result or result[0] != 200:
            return None
        text = (result[1].get("response") or "").strip()
        blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
        code = blocks[0].strip() if blocks else text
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
