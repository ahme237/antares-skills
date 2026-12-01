# tests/test_dual_llm.py — اختبارات الموجّه الثنائي (Qwen + Kimi).
#
# بلا شبكة وبلا مفتاح حقيقي: كل الردود مزيفة بـ unittest.mock على
# urllib.request.urlopen. وبلا ملفات ريبو حقيقية: مفاتيح الاختبار بتتكتب
# في ملف .env مؤقت (JARVIS_KEYS_FILE) جوه tmp_path بس.
#
# ملحوظة: llm/client.py هنا نسخة حرفية من الريبو للاختبار المحلي بس
# (مش ملف جديد يترفع) — و llm/keys.py و kimi_client.py و router.py
# هم الملفات الجديدة اللي بيتختبروا.

import json
import os
import stat
import sys
import urllib.error
from pathlib import Path
from unittest import mock

import pytest

WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK))

import llm.client as qwen_mod
import llm.kimi_client as kimi_mod
from llm.client import LLMClient
from llm.kimi_client import KimiClient
from llm.router import DualLLMRouter
from llm.keys import add_key, delete_key, get_key, list_keys

CODE_BLOCKS = (
    "```python\ndef add(a, b):\n    return a + b\n```\n"
    "```python\ndef test_add():\n    assert add(1, 2) == 3\n```"
)


class FakeResponse:
    """رد HTTP مزيف: .status و .read() وسياق with — زي urlopen الحقيقي."""

    def __init__(self, status, payload):
        self.status = status
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def make_urlopen(ollama="ok", kimi="ok", kimi_content="إجابة كيمي",
                 ollama_content="إجابة كوين"):
    """مصنع urlopen مزيف. بيسجّل كل URL اتطلب في fake.calls، وكل Request
    في fake.requests (عشان نفحص الـ Authorization header)."""
    calls = []
    requests = []

    def _fake(request, timeout=None):
        url = getattr(request, "full_url", str(request))
        calls.append(url)
        requests.append(request)
        if "127.0.0.1:11434" in url:
            if ollama == "fail":
                raise urllib.error.URLError("ollama down")
            if url.endswith("/api/tags"):
                return FakeResponse(200, {"models": [{"name": "qwen2.5:3b"}]})
            return FakeResponse(200, {"response": ollama_content})
        if "api.moonshot.ai" in url:
            if kimi == "fail":
                raise urllib.error.URLError("moonshot down")
            if url.endswith("/models"):
                return FakeResponse(200, {"data": [{"id": "kimi-k2-0711"}]})
            return FakeResponse(
                200, {"choices": [{"message": {"content": kimi_content}}]})
        raise AssertionError(f"unexpected URL: {url}")

    _fake.calls = calls
    _fake.requests = requests
    return _fake


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """كل اختبار بيبدأ ببيئة نضيفة — مفيش مفتاح ولا إعدادات متسربة."""
    for var in ("JARVIS_KIMI_API_KEY", "JARVIS_KIMI_ENABLED",
                "JARVIS_LLM_ALLOW_REMOTE", "JARVIS_LLM_PROVIDER",
                "JARVIS_KIMI_MODEL", "JARVIS_KEYS_FILE",
                "JARVIS_LLM_URL", "JARVIS_LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    yield


@pytest.fixture(autouse=True)
def clean_scan(monkeypatch):
    """فحص الكود المولّد نضيف افتراضيًا في الاختبارات (الماسح الحقيقي
    coder/scan.py مش موجود في مجلد العمل). اختبار الرفض بيبدّله."""
    monkeypatch.setattr(qwen_mod, "_scan_generated_code", lambda code: None)
    monkeypatch.setattr(kimi_mod, "_scan_generated_code", lambda code: None)


def _kimi_env(monkeypatch, key="sk-test-1234567890abcdef"):
    """بيئة Kimi جاهزة: مفعّل + مفتاح + إذن بعيد."""
    monkeypatch.setenv("JARVIS_KIMI_ENABLED", "1")
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    monkeypatch.setenv("JARVIS_KIMI_API_KEY", key)


# ---------------- الموجّه: اختيار المزود ----------------

def test_router_general_prefers_qwen_even_when_kimi_enabled(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("سؤال عام", task="general")
    assert provider == "qwen"
    assert text == "إجابة كوين"
    assert not any("moonshot" in url for url in fake.calls)


def test_router_code_prefers_kimi_when_enabled(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("اكتب دالة", task="code")
    assert provider == "kimi"
    assert text == "إجابة كيمي"
    assert any("moonshot" in url for url in fake.calls)


def test_router_qwen_when_kimi_disabled(monkeypatch):
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    monkeypatch.setenv("JARVIS_KIMI_API_KEY", "sk-test-1234567890abcdef")
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("اكتب دالة", task="code")
    assert provider == "qwen"
    assert not any("moonshot" in url for url in fake.calls)


def test_router_qwen_when_no_key(monkeypatch):
    monkeypatch.setenv("JARVIS_KIMI_ENABLED", "1")
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("اكتب دالة", task="code")
    assert provider == "qwen"
    assert not any("moonshot" in url for url in fake.calls)


def test_router_falls_back_to_qwen_when_kimi_fails(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen(kimi="fail")
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("اكتب دالة", task="code")
    assert provider == "qwen"
    assert text == "إجابة كوين"


def test_router_returns_none_when_both_fail(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen(ollama="fail", kimi="fail")
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        assert DualLLMRouter().ask("سؤال", task="code") is None


def test_router_provider_qwen_forces_qwen_only(monkeypatch):
    _kimi_env(monkeypatch)
    monkeypatch.setenv("JARVIS_LLM_PROVIDER", "qwen")
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("اكتب دالة", task="code")
    assert provider == "qwen"
    assert not any("moonshot" in url for url in fake.calls)


def test_router_provider_kimi_tries_kimi_first(monkeypatch):
    _kimi_env(monkeypatch)
    monkeypatch.setenv("JARVIS_LLM_PROVIDER", "kimi")
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, text = DualLLMRouter().ask("سؤال عام", task="general")
    assert provider == "kimi"


def test_ask_text_returns_text_only(monkeypatch):
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        assert DualLLMRouter().ask_text("سؤال") == "إجابة كوين"


# ---------------- الموجّه: الكود والرفض ----------------

def test_router_ask_code_via_kimi_when_enabled(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen(kimi_content=CODE_BLOCKS)
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, result = DualLLMRouter().ask_code("اجمع رقمين")
    assert provider == "kimi"
    assert result[0] == "add"
    assert "return a + b" in result[1]


def test_router_ask_code_via_qwen_when_kimi_disabled(monkeypatch):
    fake = make_urlopen(ollama_content=CODE_BLOCKS)
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, result = DualLLMRouter().ask_code("اجمع رقمين")
    assert provider == "qwen"
    assert result[0] == "add"


def test_router_code_refusal_does_not_fall_back(monkeypatch):
    """رفض أمني مش فشل: Kimi رفض كود خطير — الموجّه مش بيجرّب Qwen
    عشان يجيب نفس الكود من طريق تاني."""
    _kimi_env(monkeypatch)
    monkeypatch.setattr(kimi_mod, "_scan_generated_code",
                        lambda code: "flagged: os.system (line 1)")
    fake = make_urlopen(kimi_content=CODE_BLOCKS)
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        provider, result = DualLLMRouter().ask_code("امسح ملفات")
    assert provider == "kimi"
    assert result[0] == "refused"
    assert not any("api/generate" in url for url in fake.calls)


# ---------------- KimiClient ----------------

def test_kimi_refuses_without_remote_allowed(monkeypatch):
    monkeypatch.setenv("JARVIS_KIMI_API_KEY", "sk-test-1234567890abcdef")
    with pytest.raises(ValueError):
        KimiClient()


def test_kimi_no_key_no_request(monkeypatch):
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    client = KimiClient()
    assert client.api_key is None
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        assert client.ask("سؤال") is None
        assert client.is_available() is False
    assert fake.calls == []


def test_kimi_ask_sends_bearer_and_returns_text(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        assert KimiClient().ask("سؤال") == "إجابة كيمي"
    auth = [r.get_header("Authorization") for r in fake.requests
            if "moonshot" in getattr(r, "full_url", "")]
    assert auth and auth[0] == "Bearer sk-test-1234567890abcdef"


def test_kimi_is_available_true_when_models_ok(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        assert KimiClient().is_available() is True
    assert any(url.endswith("/models") for url in fake.calls)


def test_kimi_key_from_dotenv_file_via_manager(monkeypatch, tmp_path):
    """المفتاح من ملف .env (مدير المفاتيح) بيوصل لـ KimiClient —
    من غير متغير بيئة."""
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    add_key("kimi", "sk-file-1234567890abcdef")
    assert KimiClient().api_key == "sk-file-1234567890abcdef"


# ---------------- الحالة ----------------

def test_status_text_mentions_both_providers(monkeypatch):
    _kimi_env(monkeypatch)
    fake = make_urlopen()
    with mock.patch("urllib.request.urlopen", side_effect=fake):
        text = DualLLMRouter().status_text("ar")
    assert "Qwen" in text
    assert "Kimi" in text


# ---------------- مدير المفاتيح: llm/keys.py ----------------

def test_keys_add_get_delete_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    assert get_key("kimi") is None
    assert add_key("kimi", "sk-test-1234567890abcdef") is True
    assert get_key("kimi") == "sk-test-1234567890abcdef"
    assert delete_key("kimi") is True
    assert get_key("kimi") is None
    assert delete_key("kimi") is False


def test_keys_get_returns_none_when_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    assert get_key("kimi") is None
    assert get_key("nope-provider") is None


def test_keys_list_never_returns_full_key(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    key = "sk-test-1234567890abcdef"
    add_key("kimi", key)
    listed = list_keys()
    assert len(listed) == 1
    assert listed[0]["provider"] == "kimi"
    assert listed[0]["masked"] == "sk-t...cdef"
    assert key not in json.dumps(listed)
    assert key not in str(listed)


def test_keys_env_takes_precedence_over_file(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    add_key("kimi", "sk-file-1111222233334444")
    monkeypatch.setenv("JARVIS_KIMI_API_KEY", "sk-env-9999888877776666")
    assert get_key("kimi") == "sk-env-9999888877776666"
    listed = list_keys()
    assert listed[0]["source"] == "env"


def test_keys_never_written_outside_dotenv(monkeypatch, tmp_path):
    """المفتاح بيتكتب في .env بس — مفيش memory.json ولا أي ملف تاني
    بيتعمل، والمفتاح الكامل مش موجود في أي ملف غير .env."""
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    key = "sk-test-1234567890abcdef"
    add_key("kimi", key)
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert [p.name for p in files] == [".env"]
    assert not (tmp_path / "memory.json").exists()
    assert key in (tmp_path / ".env").read_text(encoding="utf-8")


def test_keys_reject_bad_input(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    with pytest.raises(ValueError):
        add_key("kimi", "sk-bad\nkey")
    with pytest.raises(ValueError):
        add_key("kimi", "   ")
    with pytest.raises(ValueError):
        add_key("bad provider!", "sk-test-1234567890abcdef")
    assert get_key("bad provider!") is None


def test_keys_file_permissions_posix(monkeypatch, tmp_path):
    if os.name != "posix":
        pytest.skip("POSIX file permissions only")
    monkeypatch.setenv("JARVIS_KEYS_FILE", str(tmp_path / ".env"))
    add_key("kimi", "sk-test-1234567890abcdef")
    mode = stat.S_IMODE(os.stat(tmp_path / ".env").st_mode)
    assert mode == 0o600
