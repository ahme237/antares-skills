# tests/test_media.py — اختبارات فهم الصور والفيديو (جارفيس)
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# كل الاختبارات من غير Tesseract حقيقي ومن غير كاميرا: صور وفيديو مولّدين
# في tmp_path، ومسار الـ OCR بيتعمل mock لما Tesseract يبقى غايب.
# قاعدة ذهبية (H5): الكتابة في tmp_path بس — عمرها ما بتكتب في ملفات المشروع.

import os
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from media.image import _nearest_color_name  # noqa: E402
from media.image import describe_image, format_description, short_summary  # noqa: E402
from media.video import format_summary, probe_video, summarize_video  # noqa: E402
from media.video import short_summary as video_short_summary  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _make_image(path, size=(200, 100), color=(255, 0, 0), text=None):
    """صورة اختبار: لون واحد + نص اختياري."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, color)
    if text:
        ImageDraw.Draw(im).text((10, 10), text, fill=(255, 255, 255))
    im.save(path)
    return path


def _make_video(path, duration=2, size="320x240"):
    """فيديو اختبار صغير بـ ffmpeg (testsrc) — None لو ffmpeg مش موجود."""
    if not FFMPEG:
        return None
    proc = subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
        "-i", f"testsrc=duration={duration}:size={size}:rate=10",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", path],
        capture_output=True, text=True, timeout=60)
    return path if proc.returncode == 0 else None


# ---------- تسمية الألوان ----------

def test_nearest_color_red():
    ar, en = _nearest_color_name((250, 10, 10))
    assert ar == "أحمر" and en == "red"


def test_nearest_color_blue():
    ar, en = _nearest_color_name((10, 10, 250))
    assert ar == "أزرق" and en == "blue"


def test_nearest_color_white_black():
    assert _nearest_color_name((255, 255, 255))[0] == "أبيض"
    assert _nearest_color_name((0, 0, 0))[0] == "أسود"


# ---------- وصف الصور ----------

def test_describe_solid_red_image(tmp_path):
    path = _make_image(str(tmp_path / "red.png"))
    info = describe_image(path)
    assert "error" not in info
    assert info["width"] == 200 and info["height"] == 100
    assert info["format"] == "PNG"
    assert info["orientation"] == "أفقية"
    assert info["solid_color"] is True
    assert info["dominant_colors"][0]["ar"] == "أحمر"
    assert info["dominant_colors"][0]["percent"] >= 90


def test_describe_square_blue_image(tmp_path):
    path = _make_image(str(tmp_path / "blue.png"), size=(100, 100), color=(0, 0, 255))
    info = describe_image(path)
    assert info["orientation"] == "مربعة"
    assert info["dominant_colors"][0]["ar"] == "أزرق"


def test_describe_brightness_dark_and_bright(tmp_path):
    dark = describe_image(_make_image(str(tmp_path / "d.png"), color=(10, 10, 10)))
    bright = describe_image(_make_image(str(tmp_path / "b.png"), color=(250, 250, 250)))
    assert dark["brightness"] == "غامقة"
    assert bright["brightness"] == "فاتحة"


def test_describe_missing_file():
    info = describe_image(os.path.join(ROOT, "media", "no_such_file.png"))
    assert "error" in info and "مش موجود" in info["error"]


def test_describe_unsupported_format(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello", encoding="utf-8")
    info = describe_image(str(path))
    assert "error" in info and "مش مدعومة" in info["error"]


def test_describe_corrupt_image(tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"this is not a png at all")
    info = describe_image(str(path))
    assert "error" in info


def test_describe_never_raises_on_missing_pillow(monkeypatch, tmp_path):
    """لو Pillow مش موجودة، بيرجع error ودي مش استثناء."""
    path = _make_image(str(tmp_path / "r.png"))
    monkeypatch.setattr("builtins.__import__", _raising_import("PIL"))
    # describe_image بيستورد PIL جوّه الدالة — بنمنع الاستيراد ده.
    info = describe_image(path)
    assert "error" in info


def _raising_import(blocked):
    import builtins
    real = builtins.__import__

    def fake(name, *args, **kwargs):
        if name == blocked or name.startswith(blocked + "."):
            raise ImportError("mocked missing " + blocked)
        return real(name, *args, **kwargs)
    return fake


def test_ocr_path_mocked_when_tesseract_absent(monkeypatch, tmp_path):
    """من غير Tesseract: ocr_available False، والنص None، والوصف بيقول كده صراحة."""
    path = _make_image(str(tmp_path / "t.png"), text="Hello")
    info = describe_image(path)
    assert info["ocr_available"] is False
    assert info["ocr_text"] is None
    text = format_description(info)
    assert "OCR مش مثبّت" in text


def test_ocr_text_used_when_available(monkeypatch, tmp_path):
    """لو OCR رجّع نص (mock)، الوصف بيحطه والملخص القصير بيحطه."""
    import media.image as image_mod
    monkeypatch.setattr(image_mod, "_ocr_available", lambda: True)
    monkeypatch.setattr(image_mod, "_ocr_text", lambda img: "Hello Jarvis")
    path = _make_image(str(tmp_path / "t.png"), text="Hello")
    info = describe_image(path)
    assert info["ocr_text"] == "Hello Jarvis"
    assert "Hello Jarvis" in format_description(info)
    assert "Hello Jarvis" in short_summary(info)


def test_vision_skipped_gracefully_when_no_ollama(tmp_path):
    """من غير Ollama شغال: مفيش وصف رؤية، والوصف بيقول كده صراحة."""
    path = _make_image(str(tmp_path / "r.png"))
    info = describe_image(path)
    assert info["vision_description"] is None
    assert "مفيش موديل رؤية" in format_description(info)


def test_short_summary_is_short(tmp_path):
    info = describe_image(_make_image(str(tmp_path / "r.png")))
    s = short_summary(info)
    assert len(s.splitlines()) <= 2
    assert "200" in s and "أحمر" in s


def test_format_description_english(tmp_path):
    info = describe_image(_make_image(str(tmp_path / "r.png")))
    text = format_description(info, lang="en")
    assert "Image" in text and "red" in text


# ---------- الفيديو ----------

def test_probe_video(tmp_path):
    if not FFMPEG:
        pytest.skip("ffmpeg/ffprobe مش مثبّتين هنا")
    path = _make_video(str(tmp_path / "v.mp4"))
    assert path is not None
    info = probe_video(path)
    assert "error" not in info
    assert info["duration"] == pytest.approx(2.0, abs=0.3)
    assert info["width"] == 320 and info["height"] == 240
    assert info["fps"] == pytest.approx(10.0, abs=0.5)


def test_summarize_short_video(tmp_path):
    if not FFMPEG:
        pytest.skip("ffmpeg/ffprobe مش مثبّتين هنا")
    path = _make_video(str(tmp_path / "v.mp4"), duration=3)
    info = summarize_video(path)
    assert "error" not in info
    assert info["duration"] == pytest.approx(3.0, abs=0.3)
    assert info["frames_analyzed"] == 3
    assert info["truncated"] is False
    assert info["top_colors"]
    text = format_summary(info)
    assert "3" in text and "إطار" in text
    assert "Whisper مش مثبّت" in text  # بصراحة: الملخص بصري بس


def test_summarize_long_video_truncates(monkeypatch, tmp_path):
    """فيديو أطول من 30 ثانية: بنلخّص أول 30 بس وبنقول كده."""
    if not FFMPEG:
        pytest.skip("ffmpeg/ffprobe مش مثبّتين هنا")
    path = _make_video(str(tmp_path / "v.mp4"), duration=2)
    import media.video as video_mod
    monkeypatch.setattr(video_mod, "probe_video", lambda p: {
        "duration": 120.0, "width": 320, "height": 240, "fps": 10.0,
        "codec": "h264", "frames_total": 1200})
    info = summarize_video(path)
    assert "error" not in info
    assert info["truncated"] is True
    assert info["analyzed_seconds"] == 30
    assert "أول 30 ثانية" in format_summary(info)


def test_summarize_missing_file():
    info = summarize_video(os.path.join(ROOT, "media", "no_such.mp4"))
    assert "error" in info and "مش موجود" in info["error"]


def test_summarize_unsupported_format(tmp_path):
    path = tmp_path / "clip.txt"
    path.write_text("not a video", encoding="utf-8")
    info = summarize_video(str(path))
    assert "error" in info and "مش مدعومة" in info["error"]


def test_summarize_without_ffmpeg(monkeypatch, tmp_path):
    """من غير ffmpeg: error واضح مش crash."""
    import media.video as video_mod
    monkeypatch.setattr(video_mod, "_ffmpeg_available", lambda: False)
    path = tmp_path / "v.mp4"
    path.write_bytes(b"fake")
    info = summarize_video(str(path))
    assert "error" in info and "ffmpeg مش مثبّت" in info["error"]


def test_video_short_summary_is_short(tmp_path):
    if not FFMPEG:
        pytest.skip("ffmpeg/ffprobe مش مثبّتين هنا")
    path = _make_video(str(tmp_path / "v.mp4"), duration=2)
    info = summarize_video(path)
    s = video_short_summary(info)
    assert len(s.splitlines()) <= 2
    assert "ثانية" in s


# ---------- أوامر جارفيس ----------

def _run_session(inputs):
    """جلسة جارفيس نصية كاملة بإدخالات جاهزة — بترجّع كل اللي اتطبع."""
    out = []
    it = iter(inputs)

    def fake_input(prompt=""):
        return next(it)

    def fake_print(*args):
        out.append(" ".join(str(a) for a in args))
    jarvis.main(input_func=fake_input, print_func=fake_print)
    return "\n".join(out)


def test_jarvis_describe_sample_image():
    out = _run_session(["جارفيس", "اوصف الصورة media/sample.png", "اخرج"])
    assert "640" in out and "360" in out
    assert "أزرق" in out  # السماء في العينة زرقا


def test_jarvis_describe_image_english():
    out = _run_session(["jarvis", "describe image media/sample.png", "exit"])
    assert "Image" in out and "blue" in out


def test_jarvis_summarize_sample_video():
    if not FFMPEG:
        pytest.skip("ffmpeg/ffprobe مش مثبّتين هنا")
    out = _run_session(["جارفيس", "لخّص الفيديو media/sample.mp4", "اخرج"])
    assert "ثانية" in out and "إطار" in out


def test_jarvis_media_missing_path():
    out = _run_session(["جارفيس", "اوصف الصورة", "اخرج"])
    assert "اوصف الصورة media/sample.png" in out


def test_jarvis_media_path_traversal_blocked():
    """'../' أو مسار برّه المشروع: بيرفض بأدب مش بيقرأه."""
    assert jarvis._resolve_media_path("اوصف الصورة ../secret.png") is None
    assert jarvis._resolve_media_path("اوصف الصورة /etc/passwd.png") is None
    assert jarvis._resolve_media_path("اوصف الصورة media/sample.png") is not None


def test_jarvis_media_missing_file():
    out = _run_session(["جارفيس", "اوصف الصورة media/nope.png", "اخرج"])
    assert "مش موجود" in out


def test_media_in_help():
    assert "اوصف الصورة" in jarvis.HELP_TEXT_AR
    assert "describe image" in jarvis.HELP_TEXT_EN
