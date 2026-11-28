# tests/test_startup.py — اختبارات شاشة التشغيل زي آيرون مان + التشغيل التلقائي
# بتشتغل بـ pytest:  python -m pytest tests/ -v
# ملحوظة أمان: اختبارات التثبيت بتستخدم مجلد مؤقت (tmp_path) بس —
# عمرها ما بتكتب في مجلد Startup الحقيقي بتاع ويندوز.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "startup"))

import jarvis  # noqa: E402
from install_startup import STARTUP_FILENAME, batch_content, install  # noqa: E402
from uninstall_startup import uninstall  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUD = os.path.join(ROOT, "startup", "hud.html")


def test_hud_file_exists_and_has_jarvis():
    assert os.path.isfile(HUD), "startup/hud.html is missing"
    with open(HUD, encoding="utf-8") as f:
        html = f.read()
    assert "J.A.R.V.I.S." in html
    assert "J.A.R.V.I.S. ONLINE" in html
    # سطور التشغيل — عربي + إنجليزي
    assert "Systems check" in html
    assert "Good morning Ahmed" in html or "Good morning, Ahmed" in html
    assert "صباح الخير يا أحمد" in html
    assert "Neural net" in html
    assert "Backend" in html
    # مفاعل آرك CSS بس — من غير أي صور خارجية
    assert "reactor" in html
    assert "<img" not in html
    assert "http://" not in html and "https://" not in html


def test_boot_lines_match_hud():
    lines = jarvis.boot_lines()
    text = "\n".join(lines)
    assert "J.A.R.V.I.S. ONLINE" in text
    assert "Systems check" in text
    assert "Backend" in text
    assert "Neural net" in text
    assert "صباح الخير يا أحمد" in text
    assert "Good morning Ahmed" in text


def test_print_boot_sequence(capsys):
    jarvis.print_boot_sequence()
    out = capsys.readouterr().out
    assert "J.A.R.V.I.S. ONLINE" in out
    assert "صباح الخير يا أحمد" in out


def test_main_prints_boot_sequence(capsys):
    # جلسة قصيرة: صحيان + خروج — لازم سطور التشغيل تظهر في الأول.
    inputs = iter(["جارفيس", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "J.A.R.V.I.S. ONLINE" in out
    assert "نعم يا أحمد" in out
    assert "مع السلامة" in out


def test_load_knowledge_missing_file_returns_empty(tmp_path, monkeypatch):
    # Critical C2: غياب knowledge.txt مش لازم يوقّع البرنامج.
    # من الجولة 2: ملف الأساس لو مش موجود، أسئلة حزمة الأمن السيبراني
    # لسه موجودة — المهم مفيش استثناء، وأسئلة الأساس مش موجودة.
    monkeypatch.chdir(tmp_path)
    pairs = jarvis.load_knowledge(path="no-such-file.txt")  # must not raise
    questions = [q for q, _ in pairs]
    assert not any("I am Ahmed" in q for q in questions), "base file is missing — its Q&As must be gone"
    assert any("pentest" in q.lower() for q in questions), "cyber pack must still load"
    assert jarvis.find_answer(pairs, "ما هو ال pentest؟") is not None


def test_install_startup_creates_bat_in_temp_folder(tmp_path):
    # التثبيت في مجلد مؤقت بس — عمره ما يلمس Startup الحقيقي.
    fake_startup = tmp_path / "Startup"
    fake_startup.mkdir()
    ok = install(startup_dir=str(fake_startup), project_dir=str(tmp_path),
                 input_func=lambda prompt="": "نعم")
    assert ok is True
    target = fake_startup / STARTUP_FILENAME
    assert target.exists()
    content = target.read_text(encoding="utf-8")
    assert "jarvis.py" in content
    assert "--hud" in content
    assert str(tmp_path) in content


def test_install_startup_refuses_without_yes(tmp_path):
    fake_startup = tmp_path / "Startup"
    fake_startup.mkdir()
    ok = install(startup_dir=str(fake_startup), project_dir=str(tmp_path),
                 input_func=lambda prompt="": "لا")
    assert ok is False
    assert not (fake_startup / STARTUP_FILENAME).exists()


def test_uninstall_startup_removes_bat(tmp_path):
    fake_startup = tmp_path / "Startup"
    fake_startup.mkdir()
    install(startup_dir=str(fake_startup), project_dir=str(tmp_path),
            input_func=lambda prompt="": "نعم")
    assert (fake_startup / STARTUP_FILENAME).exists()
    ok = uninstall(startup_dir=str(fake_startup),
                   input_func=lambda prompt="": "نعم")
    assert ok is True
    assert not (fake_startup / STARTUP_FILENAME).exists()


def test_uninstall_startup_refuses_without_yes(tmp_path):
    fake_startup = tmp_path / "Startup"
    fake_startup.mkdir()
    install(startup_dir=str(fake_startup), project_dir=str(tmp_path),
            input_func=lambda prompt="": "نعم")
    ok = uninstall(startup_dir=str(fake_startup),
                   input_func=lambda prompt="": "لا")
    assert ok is False
    assert (fake_startup / STARTUP_FILENAME).exists()


def test_batch_content_points_to_jarvis():
    content = batch_content(r"C:\Users\Ahmed\jarvis-v1")
    assert "jarvis.py" in content
    assert "--hud" in content
    assert r"C:\Users\Ahmed\jarvis-v1" in content
