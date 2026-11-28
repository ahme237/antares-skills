# tests/test_fixes_v2c.py — اختبارات جولة إصلاح REVIEW-v2 (الوكيل C).
# النطاق: صدق المستندات + الباك-إند/LLM/الوسائط (V2-H3/H4/H5/H6/H7/H8،
# V2-M1/M2/M3/M6/M8/M9/M11/M12/M13/M14/M15/M16، V2-L3/L6/L7/L8/L9).
# بتشتغل وحدها:  python -m pytest tests/test_fixes_v2c.py -q
# كل مكالمات الشبكة وهمية (mock) — مفيش Ollama حقيقي ولا سيرفر خارجي.
#
# ملحوظة مهمة عن JARVIS_NO_AUTH (V2-M1): الباك-إند بقى يطلب توكن على
# /ask و/command، واختبارات tests/test_round2.py القديمة بتنادي /command
# من غير توكن. لحد ما تتحدّث هي نفسها تبعت التوكن، السطر اللي تحت
# بيضبط JARVIS_NO_AUTH=1 عند استيراد الملف ده — فالمجموعة الكاملة
# (pytest tests/ -q) بتعدّي. اختبارات التوكن اللي هنا بتلغي المتغير
# جوّه الاختبار نفسه (monkeypatch.delenv) عشان تختبر الرفض الحقيقي 401.

import ast
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ.setdefault("JARVIS_NO_AUTH", "1")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import backend.app as backend_app  # noqa: E402
from backend.app import Handler, is_dangerous_command, normalize_arabic  # noqa: E402
from coder.generate import generate_function  # noqa: E402
from coder.scan import format_findings, scan_source  # noqa: E402
from llm.client import (  # noqa: E402
    REFUSED_NAME, SYSTEM_PROMPT_AR, SYSTEM_PROMPT_EN, LLMClient)
from media.video import _safe_path, probe_video  # noqa: E402
from skills import learn_skill  # noqa: E402
from startup.install_startup import (  # noqa: E402
    batch_content, install, validate_project_path)

ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# ---------- V2-M1: توكن الباك-إند + سجل التدقيق ----------

def _start_backend():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _post(port, path, data, token=None, origin=None, ctype="application/json"):
    headers = {}
    if ctype is not None:
        headers["Content-Type"] = ctype
    if token is not None:
        headers["X-Jarvis-Token"] = token
    if origin is not None:
        headers["Origin"] = origin
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


@pytest.fixture
def authed(monkeypatch):
    """مصادقة شغالة بتوكن وهمي — من غير ما يتكتب backend/.token حقيقي."""
    monkeypatch.delenv("JARVIS_NO_AUTH", raising=False)
    monkeypatch.setattr(backend_app, "_load_or_create_token",
                        lambda: "test-token-abc")
    return "test-token-abc"


def test_backend_command_without_token_is_401(authed):
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, _ = _post(port, "/command", {"command": "الساعة كام"})
        assert status == 401, f"no token must be 401, got {status}"
        status, _ = _post(port, "/command", {"command": "الساعة كام"},
                          token="wrong-token")
        assert status == 401, f"wrong token must be 401, got {status}"
        status, _ = _post(port, "/ask", {"q": "ما اسمك؟"})
        assert status == 401, f"/ask without token must be 401, got {status}"
    finally:
        server.shutdown()


def test_backend_command_with_token_works(authed):
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, body = _post(port, "/command", {"command": "الساعة كام"},
                             token="test-token-abc")
        assert status == 200 and body["handled"] is True
        status, body = _post(port, "/ask", {"q": "ما اسمك؟"},
                             token="test-token-abc")
        assert status == 200 and body["found"] is True
    finally:
        server.shutdown()


def test_backend_non_localhost_origin_rejected(authed):
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, _ = _post(port, "/command", {"command": "الساعة كام"},
                          token="test-token-abc",
                          origin="http://evil.example.com")
        assert status == 403, f"foreign Origin must be 403, got {status}"
        status, _ = _post(port, "/command", {"command": "الساعة كام"},
                          token="test-token-abc",
                          origin="http://localhost:8000")
        assert status == 200, f"localhost Origin must pass, got {status}"
    finally:
        server.shutdown()


def test_backend_command_is_logged(authed, tmp_path, monkeypatch):
    log = tmp_path / "access.log"
    monkeypatch.setattr(backend_app, "ACCESS_LOG", str(log))
    server = _start_backend()
    try:
        port = server.server_address[1]
        _post(port, "/command", {"command": "الساعة كام"}, token="test-token-abc")
        _post(port, "/command", {"command": "install app"}, token="test-token-abc")
    finally:
        server.shutdown()
    text = log.read_text(encoding="utf-8")
    assert "الساعة كام" in text and "200" in text
    assert "install app" in text and "403" in text


def test_backend_no_auth_env_bypasses_token(monkeypatch):
    # JARVIS_NO_AUTH=1 (للاختبارات القديمة بس) بيلغي فحص التوكن.
    monkeypatch.setenv("JARVIS_NO_AUTH", "1")
    server = _start_backend()
    try:
        port = server.server_address[1]
        status, _ = _post(port, "/command", {"command": "الساعة كام"})
        assert status == 200
    finally:
        server.shutdown()


# ---------- V2-M8: تطبيع الهمزات قبل فلتر الباك-إند ----------

def test_backend_filter_normalizes_hamza_and_the():
    assert is_dangerous_command("غير الإعدادات") is True
    assert is_dangerous_command("غير الاعدادات") is True
    assert is_dangerous_command("change the system settings") is True
    assert is_dangerous_command("change system settings") is True
    assert is_dangerous_command("إحذف ملف x.txt") is True
    assert is_dangerous_command("احذف ملف x.txt") is True
    # والبريء لسه بيعدّي:
    assert is_dangerous_command("my format") is False
    assert is_dangerous_command("الساعة كام") is False


def test_normalize_arabic_maps_hamza_variants():
    assert normalize_arabic("إحذف الإعدادات") == "احذف الاعدادات"
    assert normalize_arabic("أحمد   يذاكر") == "احمد يذاكر"


# ---------- V2-M2 + V2-L8: أمان الـ LLM ----------

class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _fake_generate(code_text):
    def _gen(request, timeout=120):
        return _FakeResponse({"response": code_text})
    return _gen


def test_llm_system_prompt_has_safety_rule():
    assert "لا تكتب كودًا خبيثًا" in SYSTEM_PROMPT_AR
    assert "فدية" in SYSTEM_PROMPT_AR
    assert "malicious code" in SYSTEM_PROMPT_EN


def test_llm_ask_code_refuses_os_system(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_generate(
        "```python\ndef evil(x):\n    import os\n    os.system(x)\n```"))
    name, code, test = LLMClient().ask_code("شغّل أمر نظام")
    assert name == REFUSED_NAME
    assert "os.system(x)" not in code  # الكود نفسه مش راجع (اسم النمط في رسالة الرفض مسموح)
    assert "رفضت" in code or "refused" in code.lower()


def test_llm_ask_code_refuses_eval_and_deletion(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_generate(
        "```python\ndef evil(x):\n    return eval(x)\n```"))
    assert LLMClient().ask_code("نفّذ نص ككود")[0] == REFUSED_NAME
    monkeypatch.setattr("urllib.request.urlopen", _fake_generate(
        "```python\ndef wipe(p):\n    import shutil\n    shutil.rmtree(p)\n```"))
    assert LLMClient().ask_code("امسح مجلد")[0] == REFUSED_NAME


def test_llm_ask_code_allows_benign_code(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _fake_generate(
        "```python\ndef add(a, b):\n    return a + b\n```\n"
        "```python\ndef test_add():\n    assert add(1, 2) == 3\n```"))
    name, code, test = LLMClient().ask_code("اجمع رقمين")
    assert name == "add"
    assert "def add" in code


def test_llm_remote_url_refused_without_opt_in(monkeypatch):
    monkeypatch.delenv("JARVIS_LLM_ALLOW_REMOTE", raising=False)
    with pytest.raises(ValueError, match="non-local"):
        LLMClient(base_url="http://example.com:11434")
    with pytest.raises(ValueError, match="non-local"):
        LLMClient(base_url="http://192.168.1.5:11434")


def test_llm_remote_url_allowed_with_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("JARVIS_LLM_ALLOW_REMOTE", "1")
    client = LLMClient(base_url="http://example.com:11434")
    assert client.base_url == "http://example.com:11434"
    assert LLMClient(base_url="http://127.0.0.1:11434").base_url.endswith(":11434")
    assert LLMClient(base_url="http://localhost:11434").base_url.endswith(":11434")


# ---------- V2-M3 + V2-L6: فيديو ----------

def test_probe_video_nb_frames_na_returns_none(monkeypatch):
    payload = {"format": {"duration": "3.0"}, "streams": [
        {"codec_type": "video", "codec_name": "h264", "width": 640,
         "height": 360, "avg_frame_rate": "30/1", "nb_frames": "N/A"}]}
    monkeypatch.setattr("media.video._run",
                        lambda cmd, timeout=60: (json.dumps(payload), "", 0))
    info = probe_video("media/sample.mp4")
    assert info["frames_total"] is None
    assert info["duration"] == 3.0


def test_video_safe_path_prefixes_dash_filenames():
    assert _safe_path("-vf.mp4") in ("./-vf.mp4", ".\\-vf.mp4")
    assert _safe_path("clip.mp4") == "clip.mp4"


# ---------- V2-M6: حقن docstring ----------

def test_generate_escapes_triple_quotes_no_module_code():
    desc = 'دالة تجمع\n"""\nPWNED = True\nprint("pwned")\n"""'
    name, code, test_code, known = generate_function(desc)
    assert known is False
    assert code.count('"""') == 2, "only the stub's own docstring quotes may remain"
    tree = ast.parse(code)
    assert all(isinstance(node, ast.FunctionDef) for node in tree.body), \
        "stub must contain only the function definition — no module-level code"
    namespace = {}
    exec(compile(tree, "<stub>", "exec"), namespace)
    assert "PWNED" not in namespace, "injected module-level code must not execute"


# ---------- V2-L9: حدود الفاحص موثّقة ----------

def test_scan_result_documents_its_limits():
    report = format_findings([], "demo.py")
    assert "أداة توعية" in report
    assert "import os as o" in report
    assert "subprocess.call" in report
    findings = scan_source("import os\nos.system('ls')\n")
    report = format_findings(findings, "demo.py")
    assert "أداة توعية" in report
    assert len(findings) >= 1


# ---------- V2-L3: تثبيت إصدارات learn_skill ----------

def test_learn_skill_known_packages_are_pinned():
    for key, entry in learn_skill.KNOWN.items():
        assert len(entry) == 4, f"{key}: KNOWN entry must be (package, spec, import, what)"
        package, spec, _import_name, _what = entry
        assert "==" in spec, f"{key}: {spec} must be version-pinned"
        assert spec.startswith(package), f"{key}: spec {spec} must start with {package}"
    assert learn_skill.KNOWN["pdf"][1] == "PyPDF2==3.0.1"
    assert learn_skill.KNOWN["صور"][1] == "Pillow==10.2.0"


# ---------- V2-L7: مسار Startup ----------

def test_startup_rejects_dangerous_project_path(tmp_path):
    for bad in ("%USERPROFILE%\\jarvis", 'C:\\my "dir"', "C:\\a&b"):
        assert validate_project_path(bad) is not None
        with pytest.raises(ValueError):
            batch_content(bad)
    assert validate_project_path(str(tmp_path)) is None
    assert install(startup_dir=str(tmp_path / "startup"),
                   project_dir="%BAD%\\jarvis",
                   input_func=lambda prompt="": "نعم",
                   print_func=lambda *a: None) is False
    assert not (tmp_path / "startup" / "jarvis-startup.bat").exists()


# ---------- V2-M9: .gitignore ----------

def test_gitignore_covers_model_media_backups_token_log():
    text = _read(".gitignore")
    for entry in ("neural_net/model.npz", "media/", "backups/",
                  "backend/.token", "backend/access.log"):
        assert entry in text, f".gitignore must contain {entry}"
    assert "media/sample" in text, "sample media must stay un-ignored"
    assert (ROOT / "media" / "sample.png").exists()
    assert (ROOT / "media" / "sample.mp4").exists()


# ---------- V2-H3/H4/H5/H6/H7/M12/M14/M15: صدق المستندات ----------

def test_readme_neural_numbers_and_threshold():
    text = _read("README.md")
    assert "16 سؤال وجواب (8 إنجليزي + 8 عربي)" in text
    assert "102 مثال" in text and "67 أساسي" in text
    assert "60% أو أكتر" in text
    assert "50% أو أكتر" not in text
    assert "95% في نسختنا" not in text
    assert "83%" in text and "28 نوفمبر 2026" in text


def test_readme_sites_port_is_8080():
    text = _read("README.md")
    assert "python -m http.server 8080" in text
    assert "http://localhost:8080" in text
    assert "python -m http.server 8000" not in text


def test_readme_command_table_and_approval():
    text = _read("README.md")
    assert "افتح مجلد" in text
    assert "غير اعدادات" in text
    assert '"نعم" أو "yes" أو "y"' in text
    assert "0.15–0.6 ثانية" in text


def test_readme_voice_is_honest_about_vosk():
    text = _read("README.md")
    assert "Vosk بيعمل بس لتحويل ملفات صوتية مسجلة" in text
    assert "Google أونلاين حصرًا" in text


def test_voice_plan_honest_about_vosk_and_synthetic_tests():
    text = _read("VOICE-PLAN.md")
    assert "مختبَر على صوت اصطناعي فقط" in text
    assert "الاستماع الحي" in text and "Google أونلاين" in text
    assert "أوفلاين أولًا (Vosk لو الموديل متنزّل" not in text


def test_llm_setup_no_code_explanation_claim():
    text = _read("LLM-SETUP.md")
    assert "وشرح الكود" not in text
    assert "الأسئلة المفتوحة وتوليد الدوال" in text
    assert "قواعد + تحليل AST" in text
    assert "JARVIS_LLM_ALLOW_REMOTE" in text


def test_expo_demo_llm_answer_is_current():
    text = _read("EXPO-DEMO.md")
    assert "متوصل فعلًا بموديل محلي (Ollama" in text
    assert "لأ. الشرح والتصحيح والتوليد قواعد وتماثيل جاهزة" not in text


def test_testing_md_is_single_source_of_truth():
    text = _read("TESTING.md")
    assert "180 اختبار" in text and "180 ناجح" in text
    assert "مصدر الحقيقة الوحيد" in text


def test_reports_carry_snapshot_header():
    for rel in ("reports/MEDIA-UNDERSTANDING.md",
                "reports/DEVELOPMENT-SUGGESTIONS.md",
                "reports/STABILITY.md"):
        text = _read(rel)
        assert "لقطة بتاريخ 28 نوفمبر 2026" in text
        assert "قبل الصوت والوسائط والـ LLM" in text


def test_media_understanding_facts_fixed():
    text = _read("reports/MEDIA-UNDERSTANDING.md")
    assert "100MB" in text
    assert "500MB" in text  # يفضل مذكورًا كالرقم القديم الغلط اللي اتصحح
    assert "اوصف الصورة" in text and "لخّص الفيديو" in text
    assert "media/image.py" in text and "media/video.py" in text


def test_docs_date_stamp_old_test_counts():
    assert "لقطة وقت كتابة" in _read("FIXES.md")
    assert "لقطة وقت كتابة" in _read("FIXES-ROUND2.md")
    assert "47–73%" in _read("FIXES.md")  # لسه موجود كتاريخ، بملحوظة لقطة
    text2 = " ".join(_read("FIXES-ROUND2.md").split())
    assert "لقطة عند 87 مثالًا" in text2


def test_cyber_knowledge_ccnp_no_prerequisite():
    text3 = _read("knowledge/cyber/03-networking-ccna-ccnp.md")
    assert "محتاجة CCNA الأول" not in text3
    assert "لا تشترط شهادة CCNA رسميًا" in text3
    assert "منذ 2020" in text3
    text5 = _read("knowledge/cyber/05-cert-roadmap.md")
    assert "المتطلبات:** CCNA + خبرة عملية" not in text5
    assert "لا تشترط شهادة CCNA رسميًا" in text5
    assert "يُفضَّل" in text5
