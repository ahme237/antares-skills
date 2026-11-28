# tests/test_round2.py — اختبارات الجولة 2
# إصلاحات: M2 (فلتر الباك-إند) + F-NEW-1 إلى F-NEW-5، وحزمة المعرفة السيبرانية.
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# قاعدة ذهبية (H5): كل الكتابة في tmp_path — عمرها ما بتكتب في ملفات المشروع
# الحقيقية، وعمرها ما بتمسح مجلد sites/ كله.

import csv
import json
import os
import re
import socket
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# V2-M1: الباك-إند بقى يطلب توكن — الاختبارات القديمة دي بتنادي من غير توكن،
# فبنلغي الفحص هنا (اختبار التوكن نفسه في tests/test_fixes_v2c.py).
os.environ.setdefault("JARVIS_NO_AUTH", "1")

import jarvis  # noqa: E402
import webdev  # noqa: E402
from backend.app import Handler, is_dangerous_command  # noqa: E402
from neural_net.model import predict_intent  # noqa: E402
from neural_net.retrain import load_log_examples, main as retrain_main  # noqa: E402
from neural_net.train import load_examples, train_from_examples  # noqa: E402
from skills import learn_skill  # noqa: E402
from webdev import create_site  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------- M2: فلتر الباك-إند ----------

def test_backend_filter_blocks_install_app_and_delete_arabic():
    # "install app" و"احذف ملف" كانوا بيعدّوا بـ 200 قبل الإصلاح.
    assert is_dangerous_command("install app") is True
    assert is_dangerous_command("احذف ملف x.txt") is True
    assert is_dangerous_command("احذف ملف") is True
    assert is_dangerous_command("امسح ملف x.txt") is True
    assert is_dangerous_command("ثبت برنامج") is True
    assert is_dangerous_command("format C:") is True
    assert is_dangerous_command("format disk") is True


def test_backend_filter_allows_innocent_format_and_safe_commands():
    # "format" كاسم ("my format") مش أمر تهيئة — ميتتحجبش.
    assert is_dangerous_command("my format") is False
    assert is_dangerous_command("الساعة كام") is False
    assert is_dangerous_command("افتح يوتيوب") is False
    assert is_dangerous_command("ما هو ال format؟") is False


def _start_backend():
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _post(port, path, data):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def _raw_post(port, content_length_header):
    """طلب خام بـ Content-Length معطوب — لازم يرجع رد 400، مش 0 بايت."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.sendall(
            f"POST /command HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Content-Type: application/json\r\n"
            f"Content-Length: {content_length_header}\r\n"
            f"Connection: close\r\n\r\n"
            f'{{"command": "الساعة كام"}}'.encode("utf-8"))
        chunks = []
        while True:
            data = s.recv(4096)
            if not data:
                break
            chunks.append(data)
    return b"".join(chunks).decode("utf-8", errors="replace")


def test_backend_live_blocks_dangerous_and_unknown():
    server = _start_backend()
    try:
        port = server.server_address[1]
        assert server.server_address[0] == "127.0.0.1", "backend must bind localhost only"
        status, _ = _post(port, "/command", {"command": "install app"})
        assert status == 403, f"install app must be 403, got {status}"
        status, _ = _post(port, "/command", {"command": "احذف ملف x.txt"})
        assert status == 403, f"احذف ملف must be 403, got {status}"
        status, _ = _post(port, "/command", {"command": "كلام مش مفهوم خالص"})
        assert status == 400, f"unknown command must be 400, not 200, got {status}"
        status, body = _post(port, "/command", {"command": "الساعة كام"})
        assert status == 200 and body["handled"] is True
    finally:
        server.shutdown()


def test_backend_invalid_content_length_returns_400():
    server = _start_backend()
    try:
        port = server.server_address[1]
        for bad in ("abc", "-5", "999999999"):
            raw = _raw_post(port, bad)
            assert raw, f"Content-Length: {bad} returned 0 bytes — connection died with no response!"
            # BaseHTTPRequestHandler بيرد بـ HTTP/1.0 — المهم الكود 400 مش 0 بايت.
            assert " 400 " in raw.splitlines()[0], f"Content-Length: {bad} must be 400, got: {raw[:80]}"
        # السيرفر لسه شغال بعد الطلبات المعطوبة — الصحة بترد 200.
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            assert r.status == 200
    finally:
        server.shutdown()


def test_backend_never_binds_all_interfaces():
    source = Path(ROOT, "backend", "app.py").read_text(encoding="utf-8")
    assert '"127.0.0.1"' in source
    assert "0.0.0.0" not in source, "backend must never bind 0.0.0.0"


# ---------- F-NEW-1: find_answer ----------

def test_find_answer_single_content_word_matches():
    # "ما هو جارفيس؟" كلمة محتواها الوحيدة "جارفيس" — لازم تطابق "مين جارفيس؟".
    pairs = [("مين جارفيس؟", "I am Jarvis")]
    assert jarvis.find_answer(pairs, "ما هو جارفيس؟") == "I am Jarvis"
    pairs = [("ما اسمك؟", "My name is Jarvis")]
    assert jarvis.find_answer(pairs, "ما اسمك يا جارفيس؟") == "My name is Jarvis"
    # ولسه مفيش إيجابيات كاذبة:
    assert jarvis.find_answer(pairs, "I am") is None
    assert jarvis.find_answer(pairs, "ازاي افتح يوتيوب؟") is None


# ---------- F-NEW-2: corrected_intent bypass ----------

def test_retrain_rejects_poisoned_corrections(tmp_path):
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        w.writerow(["2026-11-28T08:00:00", "الساعة كام", "tell_time", "yes", "command"])
        w.writerow(["2026-11-28T08:01:00", "افتح يوتيوب", "open_youtube", "yes", "unknown"])
        w.writerow(["2026-11-28T08:02:00", "شغل كروم", "open_chrome", "yes", "fake_intent_xyz"])
        w.writerow(["2026-11-28T08:03:00", "شغل يوتيوب", "unknown", "no", "open_youtube"])
    texts, intents = load_log_examples(str(log))
    assert texts == ["شغل يوتيوب"], f"only the valid correction may survive, got {texts}"
    assert intents == ["open_youtube"]
    assert "command" not in intents and "unknown" not in intents
    assert "fake_intent_xyz" not in intents


# ---------- F-NEW-3: overwrite-confirm / StopIteration ----------

def test_create_site_confirm_stopiteration_declines_safely(tmp_path, monkeypatch):
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    folder = create_site("dup")
    Path(folder, "index.html").write_text("MY EDITS — keep me", encoding="utf-8")

    def _raises(prompt=""):
        raise StopIteration("no more input")

    again = create_site("dup", confirm_func=_raises)
    assert again == folder
    assert Path(folder, "index.html").read_text(encoding="utf-8") == "MY EDITS — keep me"


def test_main_loop_duplicate_site_without_extra_input_ends_cleanly(capsys, tmp_path, monkeypatch):
    # جلسة مكتوبة فيها موقع مكرر من غير إجابة تأكيد — لازم تقفل بهدوء،
    # مش StopIteration توقّع الجلسة.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(webdev, "BASE", str(tmp_path / "sites"))
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "logs" / "learning_log.csv"))
    inputs = iter(["جارفيس", "اعمل موقع dupsite", "اعمل موقع dupsite", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))  # must not raise
    out = capsys.readouterr().out
    assert os.path.isfile(tmp_path / "sites" / "dupsite" / "index.html")
    assert "Traceback" not in out


# ---------- F-NEW-4: retrain dedup / balance ----------

def test_retrain_dedups_and_balances_skewed_log(tmp_path):
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        for i in range(50):  # 50 نسخة مكررة من نفس الأمر
            w.writerow([f"2026-11-28T08:{i:02d}:00", "افتح يوتيوب", "open_youtube", "yes", ""])
        w.writerow(["2026-11-28T09:00:00", "الساعة كام", "tell_time", "yes", ""])
        w.writerow(["2026-11-28T09:01:00", "الساعة كام دلوقتي", "tell_time", "yes", ""])
    texts, intents = load_log_examples(str(log))
    assert len(texts) <= 12, f"skewed log must be deduped/balanced, got {len(texts)}"
    assert len(set(zip(texts, intents))) == len(texts), "duplicate pairs leaked through"
    assert intents.count("open_youtube") == 1, "50 duplicates must collapse to 1"


def test_retrain_with_skewed_log_keeps_base_accuracy(tmp_path):
    log = tmp_path / "learning_log.csv"
    with open(log, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "text", "intent", "success", "corrected_intent"])
        for i in range(50):
            w.writerow([f"2026-11-28T08:{i:02d}:00", "افتح يوتيوب", "open_youtube", "yes", ""])
    out = tmp_path / "retrained.npz"
    acc, n = retrain_main(log_path=str(log), out=str(out))
    assert out.exists()
    assert acc >= 0.8, f"balanced retrain must not degrade the base model, got {acc}"


# ---------- F-NEW-5: "افتح الاعدادات" ----------

def test_neural_net_settings_does_not_open_youtube(tmp_path):
    texts, intents = load_examples()
    out = tmp_path / "model.npz"
    train_from_examples(texts, intents, out=str(out))
    intent, conf = predict_intent("افتح الاعدادات", path=str(out))
    assert intent != "open_youtube", f"settings must not map to open_youtube (got {intent} {conf:.0%})"
    intent, conf = predict_intent("افتح الإعدادات", path=str(out))
    assert intent == "change_settings", f"settings must map to change_settings, got {intent}"
    intent, conf = predict_intent("افتح ملف", path=str(out))
    assert intent == "answer_question", f"open file must not execute a command, got {intent}"


def test_try_neural_intent_dangerous_never_executes(capsys, tmp_path, monkeypatch):
    # حتى لو الشبكة قالت change_settings بثقة عالية، مفيش تنفيذ —
    # بس تحذير، وhandle_command ميتندهش أبدًا.
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "logs" / "learning_log.csv"))
    monkeypatch.setattr(jarvis, "predict_intent", lambda text: ("change_settings", 0.9))
    calls = []
    monkeypatch.setattr(jarvis, "handle_command", lambda *a, **k: calls.append(a) or True)
    handled = jarvis.try_neural_intent("افتح الاعدادات", "ar",
                                       lambda prompt="": "لا", print)
    assert handled is True
    assert calls == [], "dangerous intent must never reach handle_command"
    out = capsys.readouterr().out
    assert "خطير" in out


# ---------- حزمة المعرفة السيبرانية ----------

CYBER_QUESTIONS = [
    ("ما هو ال pentest؟", "اختبار اختراق"),
    ("ما هي ال CCNA؟", "سيسكو"),
    ("ما هو ال ransomware؟", "برنامج فدية"),
    ("ما هو ال AWS؟", "Amazon"),
    ("ما هو ال OSPF؟", "توجيه ديناميكي"),
]


def test_cyber_knowledge_pack_has_25_qa():
    pairs = jarvis.load_cyber_knowledge()
    assert len(pairs) == 25, f"expected 25 cyber Q&As (5 files x 5), got {len(pairs)}"
    cyber_dir = Path(ROOT, "knowledge", "cyber")
    for name in ("01-pentest-methodology.md", "02-defense-detection.md",
                 "03-networking-ccna-ccnp.md", "04-cloud-aws.md", "05-cert-roadmap.md"):
        assert (cyber_dir / name).exists(), f"missing cyber file: {name}"
        text = (cyber_dir / name).read_text(encoding="utf-8")
        assert text.count("س:") == 5, f"{name} must have exactly 5 practice questions"


def test_jarvis_answers_cyber_questions():
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 86, f"expected 86 total Q&As (16 base + 25 cyber + 20 lecturer + 20 marketing + 5 competitors), got {len(pairs)}"
    for question, expected in CYBER_QUESTIONS:
        answer = jarvis.find_answer(pairs, question)
        assert answer is not None, f"Jarvis must answer: {question}"
        assert expected in answer, f"answer to {question!r} must mention {expected!r}"


def test_cyber_intents_loaded_for_training():
    texts, intents = load_examples()
    assert len(texts) >= 80, f"expected 80+ training examples, got {len(texts)}"
    assert "ما هو ال pentest؟" in texts
    assert intents[texts.index("ما هو ال pentest؟")] == "answer_question"


def test_cyber_skills_registered_as_defensive():
    data = json.loads(Path(ROOT, "skills", "cyber.json").read_text(encoding="utf-8"))
    assert len(data["skills"]) == 5
    assert all(s["kind"] == "defensive" for s in data["skills"])
    assert {s["name"] for s in data["skills"]} == {"pentest", "ransomware", "ccna", "aws", "certs"}
    # والبحث في السجل بيلاقيها — من غير ما يعدّل tools.json.
    found = learn_skill.find_in_registry("ما هو ال pentest؟")
    assert found is not None and found["name"] == "pentest"
    found = learn_skill.find_in_registry("ما هو ال AWS؟")
    assert found is not None and found["name"] == "aws"


# ---------- لا كود هجومي في الريبو ----------

_FORBIDDEN_PATTERNS = [
    r"from cryptography",
    r"Fernet\(",
    r"AES\.new",
    r"def encrypt",
    r"ransom_note",
    r"meterpreter",
    r"mimikatz",
    r"shellcode",
    r"reverse_shell",
    r"msfvenom",
    r"nc -e ",
]


def test_no_ransomware_or_attack_payload_code():
    # حزمة الأمن دفاعية بس: مفيش كود تشفير ملفات، ولا حمولات هجومية،
    # ولا تعليمات دفع فدية — في أي ملف .py أو .md في المشروع.
    offenders = []
    for dirpath, _dirs, files in os.walk(ROOT):
        if "__pycache__" in dirpath or ".pytest_cache" in dirpath:
            continue
        if os.path.basename(dirpath) == "tests":
            # ملفات الاختبار نفسها بتحتوي قايمة الأنماط الممنوعة كنص —
            # بتتستثنى من الفحص (وبيتفحصوا هما نفسهم بالأنماط التانية
            # في test_lecturer.py اللي بيستثني ملفات الاختبار برضه).
            continue
        for fname in files:
            if not (fname.endswith(".py") or fname.endswith(".md")):
                continue
            path = os.path.join(dirpath, fname)
            text = Path(path).read_text(encoding="utf-8", errors="ignore")
            for pattern in _FORBIDDEN_PATTERNS:
                if re.search(pattern, text):
                    offenders.append(f"{path}: {pattern}")
    assert offenders == [], f"forbidden attack/payload code found: {offenders}"


def test_cyber_files_say_do_not_pay_ransom():
    text = Path(ROOT, "knowledge", "cyber", "02-defense-detection.md").read_text(encoding="utf-8")
    assert "متدفعش" in text, "ransomware file must say: do not pay the ransom"
