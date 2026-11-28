# media/video.py — تلخيص فيديو قصير بالعربي.
# الفكرة (من خطة reports/MEDIA-UNDERSTANDING.md): الفيديو = إطارات + صوت.
# اللي بيعمله فعلًا (محلي 100%، من غير إنترنت):
# - معلومات الفيديو بـ ffprobe: المدة، الأبعاد، الـ fps، عدد الإطارات.
# - استخراج إطار كل ثانية (بحد أقصى 30 إطار) بـ ffmpeg في مجلد مؤقت.
# - وصف كل إطار بتحليل الألوان (media/image.py) + OCR لو Tesseract مثبّت.
# - ملخص واحد بالعربي: المدة + الألوان بتتغير إزاي + أي نص ظهر في الإطارات.
# الحدود الصادقة:
# - مقاطع لحد 30 ثانية بس — الأطول من كده بنلخّص أول 30 ثانية وبنقول كده.
# - مفيش تفريغ للصوت (Whisper مش مثبّت) — فالملخص بصري بس، مش بيقول
#   الفيديو "بيقول إيه". لو اتثبّت Whisper مستقبلًا، نضيف التفريغ هنا.
# - مفيش وصف محتوى دقيق من غير موديل رؤية محلي شغال (شوف image.py).
# - مفيش تعرّف على وشوش أبدًا.

import json
import os
import shutil
import subprocess
import tempfile

from media.image import describe_image

SUPPORTED_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
MAX_SUMMARY_SECONDS = 30  # بنلخّص أول 30 ثانية بس — CPU وبساطة
MAX_FILE_BYTES = 100 * 1024 * 1024  # 100MB


def _run(cmd, timeout=60):
    """يشغّل أمر ويرجّع (stdout, stderr, returncode) — من غير ما يرمي استثناء."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
        return proc.stdout, proc.stderr, proc.returncode
    except Exception as e:  # noqa: BLE001 - فشل التشغيل = الأداة مش متاحة
        return "", str(e), 1


def _ffmpeg_available():
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _safe_path(path):
    """مسار آمن لـ ffmpeg/ffprobe: لو اسم الملف بيبدأ بـ "-" (زي -vf.mp4)
    ممكن يتفسّر كخيار — بنحط ./ قدامه (V2-L6)."""
    if os.path.basename(path).startswith("-"):
        return os.path.join(".", path)
    return path


def probe_video(path):
    """معلومات الفيديو بـ ffprobe — أو {"error": ...} لو مش متاح/مش فيديو."""
    if not _ffmpeg_available():
        return {"error": "ffmpeg مش مثبّت — ثبّته الأول (شوف MEDIA-SETUP.md)."}
    out, _, code = _run([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", "--", _safe_path(path)])
    if code != 0:
        return {"error": "مش قادر أقرأ الملف ده كفيديو — ممكن يكون تالف أو مش فيديو."}
    try:
        data = json.loads(out)
    except Exception:  # noqa: BLE001
        return {"error": "ffprobe رجّع بيانات مش مفهومة."}
    video_stream = None
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            video_stream = stream
            break
    if video_stream is None:
        return {"error": "الملف مفيهوش مسار فيديو (ممكن يكون صوت بس)."}
    try:
        duration = float(data.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    fps_raw = video_stream.get("avg_frame_rate", "0/1")
    try:
        num, den = fps_raw.split("/")
        fps = float(num) / float(den) if float(den) else 0.0
    except Exception:  # noqa: BLE001
        fps = 0.0
    return {
        "duration": round(duration, 1),
        "width": int(video_stream.get("width") or 0),
        "height": int(video_stream.get("height") or 0),
        "fps": round(fps, 1),
        "codec": video_stream.get("codec_name", "?"),
        # (V2-M3) nb_frames ممكن يبقى "N/A" (نص مش رقمي) في بعض الحاويات —
        # int("N/A") كان بيرمي ValueError ويوقّع جارفيس كله. دلوقتي None.
        "frames_total": _safe_int_frames(video_stream.get("nb_frames")),
    }


def _safe_int_frames(value):
    """int آمن لـ nb_frames: رقم → رقم، و"N/A"/فارغ/غلط → None."""
    try:
        return int(value or 0) or None
    except (TypeError, ValueError):
        return None


def _extract_frames(path, seconds, tmpdir):
    """يستخرج إطار كل ثانية بـ ffmpeg — يرجّع قايمة مسارات الإطارات."""
    out_pattern = os.path.join(tmpdir, "frame_%03d.png")
    _, _, code = _run([
        "ffmpeg", "-y", "-v", "error", "-i", _safe_path(path),
        "-vf", f"fps=1,scale=640:-1", "-t", str(seconds), out_pattern],
        timeout=120)
    if code != 0:
        return []
    frames = sorted(
        os.path.join(tmpdir, f) for f in os.listdir(tmpdir)
        if f.startswith("frame_") and f.endswith(".png"))
    return frames


def summarize_video(path):
    """يلخّص فيديو قصير ويرجّع قاموس — أو {"error": "..."} لو فيه مشكلة.
    مبيطلعش استثناء أبدًا."""
    if not os.path.isfile(path):
        return {"error": "الملف مش موجود: " + os.path.basename(path)}
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTS:
        return {"error": f"الصيغة {ext or '(من غير امتداد)'} مش مدعومة — جرّب MP4."}
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        return {"error": "الفيديو أكبر من 100MB — قصّره أو صغّره الأول."}
    info = probe_video(path)
    if "error" in info:
        return info
    duration = info["duration"]
    if duration <= 0:
        return {"error": "مش قادر أعرف مدة الفيديو ده."}
    truncated = duration > MAX_SUMMARY_SECONDS
    seconds = min(duration, MAX_SUMMARY_SECONDS)

    frame_infos = []
    all_texts = []
    with tempfile.TemporaryDirectory(prefix="jarvis_frames_") as tmpdir:
        frames = _extract_frames(path, seconds, tmpdir)
        if not frames:
            return {"error": "مش قادر أستخرج إطارات من الفيديو ده."}
        for frame in frames:
            desc = describe_image(frame)
            if "error" in desc:
                continue
            frame_infos.append(desc)
            if desc.get("ocr_text") and desc["ocr_text"] not in all_texts:
                all_texts.append(desc["ocr_text"])
    # الألوان السائدة عبر كل الإطارات (بنجمّع النسب).
    color_totals = {}
    for fi in frame_infos:
        for c in fi["dominant_colors"]:
            color_totals[c["ar"]] = color_totals.get(c["ar"], 0) + c["percent"]
    top_colors = sorted(color_totals.items(), key=lambda kv: -kv[1])[:3]
    brightnesses = [fi["brightness"] for fi in frame_infos]
    main_brightness = max(set(brightnesses), key=brightnesses.count) if brightnesses else "؟"
    vision_texts = [fi["vision_description"] for fi in frame_infos
                    if fi.get("vision_description")]
    return {
        "path": path,
        "filename": os.path.basename(path),
        "duration": duration,
        "truncated": truncated,
        "analyzed_seconds": seconds,
        "width": info["width"],
        "height": info["height"],
        "fps": info["fps"],
        "codec": info["codec"],
        "frames_analyzed": len(frame_infos),
        "top_colors": [c for c, _ in top_colors],
        "brightness": main_brightness,
        "texts_found": all_texts,
        "vision_descriptions": vision_texts[:3],
        "ocr_available": frame_infos[0]["ocr_available"] if frame_infos else False,
    }


def format_summary(info, lang="ar"):
    """يحوّل نتيجة summarize_video لملخص عربي مقروء (للطباعة)."""
    if "error" in info:
        return info["error"]
    if lang == "en":
        lines = [f"Video {info['filename']}: {info['duration']}s, "
                 f"{info['width']}x{info['height']} at {info['fps']} fps, "
                 f"codec {info['codec']}."]
    else:
        lines = [f"الفيديو «{info['filename']}»: مدته {info['duration']} ثانية، "
                 f"أبعاده {info['width']}×{info['height']}، {info['fps']} إطار في الثانية، "
                 f"الترميز {info['codec']}."]
    if info["truncated"]:
        lines.append(f"ملحوظة: الفيديو أطول من {MAX_SUMMARY_SECONDS} ثانية — لخّصت أول "
                     f"{MAX_SUMMARY_SECONDS} ثانية بس." if lang == "ar"
                     else f"Note: the video is longer than {MAX_SUMMARY_SECONDS}s — "
                     f"I summarized the first {MAX_SUMMARY_SECONDS}s only.")
    lines.append(f"حلّلت {info['frames_analyzed']} إطار (إطار كل ثانية) — "
                 f"الإضاءة الغالبة {info['brightness']}، "
                 f"والألوان السائدة: {'، '.join(info['top_colors'])}." if lang == "ar"
                 else f"Analyzed {info['frames_analyzed']} frames (1 per second) — "
                 f"brightness {info['brightness']}, dominant colors: "
                 f"{', '.join(info['top_colors'])}.")
    if info["texts_found"]:
        joined = " | ".join(f"«{t}»" for t in info["texts_found"])
        lines.append("النص اللي ظهر في الفيديو: " + joined if lang == "ar"
                     else "Text seen in the video: " + joined)
    elif not info["ocr_available"]:
        lines.append("ملحوظة: الـ OCR مش مثبّت (Tesseract) — فمقدرش أقرأ نص من الإطارات لسه. شوف MEDIA-SETUP.md." if lang == "ar"
                     else "Note: OCR (Tesseract) is not installed — I cannot read text from frames yet. See MEDIA-SETUP.md.")
    if info["vision_descriptions"]:
        lines.append("وصف موديل الرؤية للإطارات: " + " / ".join(info["vision_descriptions"]) if lang == "ar"
                     else "Vision model frame descriptions: " + " / ".join(info["vision_descriptions"]))
    lines.append("ملحوظة: الملخص ده بصري بس — مفيش تفريغ للصوت (Whisper مش مثبّت)، فمش بيقول الفيديو «بيقول إيه»." if lang == "ar"
                 else "Note: this summary is visual only — no audio transcription (Whisper is not installed), so it does not say what the video \"says\".")
    return "\n".join(lines)


def short_summary(info, lang="ar"):
    """ملخص قصير (سطر أو سطرين) — ده اللي بيتقال صوت في وضع الصوت."""
    if "error" in info:
        return info["error"]
    base = (f"الفيديو مدته {info['duration']} ثانية، {info['width']}×{info['height']}، "
            f"حلّلت {info['frames_analyzed']} إطار، والألوان السائدة "
            f"{' و'.join(info['top_colors'][:2])}." if lang == "ar"
            else f"Video is {info['duration']}s, {info['width']}x{info['height']}, "
            f"analyzed {info['frames_analyzed']} frames, dominant colors "
            f"{' and '.join(info['top_colors'][:2])}.")
    if info["truncated"]:
        base += f" (لخّصت أول {MAX_SUMMARY_SECONDS} ثانية بس)" if lang == "ar" else f" (first {MAX_SUMMARY_SECONDS}s only)"
    if info["texts_found"]:
        base += " النص اللي ظهر: «" + info["texts_found"][0] + "»" if lang == "ar" else " Text seen: \"" + info["texts_found"][0] + "\""
    return base
