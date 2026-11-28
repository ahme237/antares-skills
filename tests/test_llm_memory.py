# tests/test_llm_memory.py — الموديل اللغوي (Ollama) + الذاكرة الدائمة.
# كل مكالمات الشبكة وهمية (mock) — مفيش أي تنزيل حقيقي ولا اتصال بـ Ollama.
# بتشتغل بـ pytest: python -m pytest tests/ -q

import json
import os
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from llm.client import LLMClient  # noqa: E402
from memory import Memory  # noqa: E402

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------- أدوات وهمية ----------

class _FakeResponse:
    """رد HTTP وهمي: بيدعم with + status + read()."""

    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _fake_urlopen_ok(request, timeout=10):
    """Ollama شغال: /api/tags فيه الموديل، و/api/generate بيرد بإجابة."""
    url = request.full_url if hasattr(request, "full_url") else str(request)
    if url.endswith("/api/tags"):
        return _FakeResponse({"models": [{"name": "qwen2.5:3b"}]})
    if url.endswith("/api/generate"):
        return _FakeResponse({"response": "أهلًا يا أحمد، دي إجابة من الموديل."})
    return _FakeResponse({}, status=404)


def _fake_urlopen_down(request, timeout=10):
    """Ollama مش شغال: الاتصال بيرفض على طول."""
    raise urllib.error.URLError("Connection refused")


class FakeLLM:
    """موديل وهمي لجلسات jarvis.main — من غير أي شبكة."""

    def __init__(self, available=True):
        self.available = available

    def is_available(self):
        return self.available

    def status_text(self, lang="ar"):
        return "الموديل اللغوي شغال: fake-model" if self.available else "الموديل اللغوي مش شغال دلوقتي"

    def ask(self, prompt, lang="ar", timeout=120):
        return "إجابة وهمية من الموديل." if self.available else None

    def ask_code(self, description, lang="ar", timeout=120):
        if not self.available:
            return None
        return ("sqrt_fn",
                "def sqrt_fn(x):\n    return x ** 0.5\n",
                "def test_sqrt_fn():\n    assert sqrt_fn(16) == 4.0\n")


# ---------- عميل LLM ----------

def test_llm_is_available_when_ollama_responds(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen_ok)
    client = LLMClient()
    assert client.is_available() is True
    assert client.model_available() is True


def test_llm_is_not_available_when_ollama_down(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen_down)
    client = LLMClient()
    assert client.is_available() is False
    assert client.model_available() is False
    assert client.ask("أي سؤال") is None


def test_llm_ask_returns_response_text(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen_ok)
    client = LLMClient()
    assert "الموديل" in client.ask("ازيك؟")


def test_llm_ask_code_parses_blocks(monkeypatch):
    def _gen(request, timeout=120):
        return _FakeResponse({"response": (
            "```python\ndef add(a, b):\n    return a + b\n```\n"
            "```python\ndef test_add():\n    assert add(1, 2) == 3\n```")})
    monkeypatch.setattr("urllib.request.urlopen", _gen)
    name, code, test = LLMClient().ask_code("اجمع رقمين")
    assert name == "add"
    assert "def add" in code
    assert "def test_add" in test


def test_llm_ask_code_returns_none_without_code(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda req, timeout=120: _FakeResponse({"response": "مش عارف"}))
    assert LLMClient().ask_code("اعمل أي حاجة") is None


def test_llm_status_text_honest(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen_down)
    client = LLMClient()
    assert "مش شغال" in client.status_text("ar")
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen_ok)
    client2 = LLMClient()
    assert "شغال" in client2.status_text("ar")
    assert "qwen2.5:3b" in client2.status_text("ar")


def test_llm_model_from_env(monkeypatch):
    monkeypatch.setenv("JARVIS_LLM_MODEL", "llama3.2:3b")
    assert LLMClient().model == "llama3.2:3b"


# ---------- الذاكرة ----------

def test_memory_save_load_roundtrip(tmp_path):
    path = tmp_path / "memory.json"
    mem = Memory(str(path))
    ok, _ = mem.remember("بذاكر بايثون من قناة الزيرو", kind="project")
    assert ok is True
    mem2 = Memory(str(path))
    assert "بذاكر بايثون من قناة الزيرو" in mem2.recall()
    assert mem2.search("بايثون") == ["بذاكر بايثون من قناة الزيرو"]
    assert mem2.forget("بايثون") == 1
    assert mem2.recall() == []


def test_memory_never_stores_secrets(tmp_path):
    mem = Memory(str(tmp_path / "memory.json"))
    for secret in ("الباسورد بتاعي هو 12345", "my password is hunter2",
                   "API key: abc123", "التوكن بتاعي xyz", "كلمة السر qwerty",
                   "ghp_abcdefghij1234567890"):
        ok, msg = mem.remember(secret)
        assert ok is False, f"secret was stored: {secret}"
        assert "سر" in msg
    assert mem.recall() == []
    # الملف نفسه (لو اتكتب) مفيهوش أي سرّ
    path = tmp_path / "memory.json"
    if path.exists():
        assert "12345" not in path.read_text(encoding="utf-8")


def test_memory_empty_and_corrupt_file(tmp_path):
    mem = Memory(str(tmp_path / "memory.json"))
    assert mem.recall() == []
    assert "مش فاكر" in mem.summary_text("ar")
    bad = tmp_path / "bad.json"
    bad.write_text("{مش json مكسور", encoding="utf-8")
    mem2 = Memory(str(bad))
    assert mem2.recall() == []  # ملف مكسور = ذاكرة فاضية، من غير استثناء
    ok, _ = mem2.remember("حاجة عادية")
    assert ok is True


def test_memory_dedupes_and_caps(tmp_path):
    mem = Memory(str(tmp_path / "memory.json"))
    mem.remember("نفس الحاجة")
    ok, msg = mem.remember("نفس الحاجة")
    assert ok is True and "أصلًا" in msg
    assert len(mem.recall()) == 1


# ---------- التوصيل في jarvis.main ----------

def test_model_status_command_reports_fake_llm(capsys, monkeypatch):
    monkeypatch.setattr(jarvis, "_LLM", FakeLLM(available=True))
    inputs = iter(["جارفيس", "حالة الموديل", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "شغال" in out


def test_unknown_question_answered_by_llm(capsys, monkeypatch):
    monkeypatch.setattr(jarvis, "_LLM", FakeLLM(available=True))
    inputs = iter(["جارفيس", "إيه هي الشبكة العصبية؟", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "إجابة وهمية من الموديل" in out
    assert "من الموديل اللغوي" in out


def test_unknown_question_falls_back_honestly_when_llm_down(capsys, monkeypatch):
    monkeypatch.setattr(jarvis, "_LLM", FakeLLM(available=False))
    inputs = iter(["جارفيس", "إيه هي الشبكة العصبية؟", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "مش عارف الإجابة" in out
    assert "الموديل اللغوي مش شغال" in out


def test_memory_commands_in_main_loop(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(jarvis, "MEMORY_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setattr(jarvis, "_MEMORY", None)
    inputs = iter(["جارفيس",
                   "افتكر إني بذاكر بايثون من قناة الزيرو",
                   "إيه اللي فاكره عني؟",
                   "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "فاكر" in out
    assert "بايثون" in out
    assert (tmp_path / "memory.json").exists()
    assert "بايثون" in (tmp_path / "memory.json").read_text(encoding="utf-8")


def test_memory_command_refuses_password_in_main_loop(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(jarvis, "MEMORY_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setattr(jarvis, "_MEMORY", None)
    inputs = iter(["جارفيس", "افتكر الباسورد بتاعي هو 12345", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "مقدرش أفتكر" in out
    path = tmp_path / "memory.json"
    if path.exists():
        assert "12345" not in path.read_text(encoding="utf-8")


def test_coder_generate_unknown_pattern_uses_llm(monkeypatch):
    monkeypatch.setattr(jarvis, "_LLM", FakeLLM(available=True))
    lines = []
    ok = jarvis.handle_coder(
        "اكتب دالة تحسب الجذر التربيعي", "ar",
        input_func=lambda prompt="": "لا",
        print_func=lambda *a: lines.append(" ".join(str(x) for x in a)))
    assert ok is True
    text = "\n".join(lines)
    assert "sqrt_fn" in text
    assert "من الموديل اللغوي" in text


def test_coder_generate_unknown_pattern_without_llm_stays_skeleton(monkeypatch):
    monkeypatch.setattr(jarvis, "_LLM", FakeLLM(available=False))
    lines = []
    ok = jarvis.handle_coder(
        "اكتب دالة تحسب الجذر التربيعي", "ar",
        input_func=lambda prompt="": "لا",
        print_func=lambda *a: lines.append(" ".join(str(x) for x in a)))
    assert ok is True
    text = "\n".join(lines)
    assert "مش معروف" in text
    assert "sqrt_fn" not in text
