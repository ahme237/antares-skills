# media/image.py — وصف صورة (PNG/JPG/WebP/BMP/GIF) بالعربي.
# اللي بيعمله فعلًا (محلي 100%، من غير إنترنت):
# - الأبعاد والصيغة وحجم الملف والاتجاه (أفقي/عمودي/مربع).
# - الألوان السائدة (أكتر 3 ألوان) بأسماء عربي + إنجليزي.
# - السطوع العام (فاتح/متوسط/غامق) + هل الصورة لون واحد تقريبًا.
# - قراءة أي نص في الصورة (OCR) — بس لو Tesseract مثبّت على الجهاز
#   (pytesseract + برنامج tesseract.exe)؛ لو مش مثبّت بنقول كده
#   وبنكمل من غير OCR بدل ما نوقّع.
# - وصف أعمق بموديل رؤية محلي (Ollama + moondream) — بس لو شغال
#   على الجهاز؛ لو مش شغال بنقول كده وبنكمل من غيره.
# اللي مش بيعمله: وصف محتوى دقيق ("قط بيلعب بكورة") من غير موديل
# رؤية، وتعرّف على وشوش (ممنوع أصلًا).

import base64
import os

# تسمية الألوان بتدرّج اللون (HSV) — أدق بكتير من المسافة في RGB،
# لأن الأزرق السماوي (30,120,200) مثلًا أقرب للرمادي في RGB رغم إنه أزرق واضح.
# القاعدة: تشبّع قليل = أبيض/أسود/رمادي حسب الإضاءة؛ وبعدين التدرّج.

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10MB — أكبر من كده بنرفض بأدب
MAX_DIMENSION = 1024  # بنصغّر لـ 1024 قبل التحليل (توفير وقت وذاكرة)
SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


def _nearest_color_name(rgb):
    """اسم اللون (عربي، إنجليزي) للـ RGB — بحساب HSV: التدرّج + التشبع + القيمة."""
    import colorsys
    r, g, b = (int(v) / 255.0 for v in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue = h * 360.0
    if v < 0.15:
        return "أسود", "black"
    if s < 0.12:
        if v > 0.85:
            return "أبيض", "white"
        return "رمادي", "gray"
    if 15 <= hue < 45 and s < 0.65 and v < 0.65:
        return "بني", "brown"
    if hue < 15 or hue >= 345:
        return "أحمر", "red"
    if hue < 45:
        return "برتقالي", "orange"
    if hue < 75:
        return "أصفر", "yellow"
    if hue < 165:
        return "أخضر", "green"
    if hue < 195:
        return "سماوي", "cyan"
    if hue < 255:
        return "أزرق", "blue"
    if hue < 285:
        return "بنفسجي", "purple"
    return "وردي", "pink"


def _brightness_label(luminance):
    """0-255 -> فاتح/متوسط/غامق."""
    if luminance >= 170:
        return "فاتحة"
    if luminance >= 85:
        return "متوسطة الإضاءة"
    return "غامقة"


def _ocr_available():
    """True لو pytesseract + برنامج tesseract مثبّتين فعلًا."""
    try:
        import pytesseract  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    try:
        import shutil
        return shutil.which("tesseract") is not None
    except Exception:  # noqa: BLE001
        return False


def _ocr_text(image):
    """يقرأ النص من الصورة (عربي + إنجليزي) — None لو OCR مش متاح
    أو مفيش نص واضح. الـ OCR ممكن يغلط في العربي، فبنرجّع النص زي
    ما هو من غير ما ندّعي إنه أكيد."""
    if not _ocr_available():
        return None
    try:
        import pytesseract
        text = pytesseract.image_to_string(image, lang="ara+eng")
        text = " ".join((text or "").split())
        return text or None
    except Exception:  # noqa: BLE001 - أي فشل في OCR = مفيش نص
        return None


def _vision_description(path, lang="ar"):
    """وصف أعمق بموديل رؤية محلي عبر Ollama (moondream افتراضيًا).
    يرجّع (وصف، اسم الموديل) أو (None, None) لو Ollama مش شغال
    أو مفيش موديل رؤية متنزّل — من غير ما يوقّع حاجة.
    الصورة بتتبعت لـ Ollama على 127.0.0.1 بس — مش للإنترنت."""
    try:
        from llm.client import LLMClient
    except Exception:  # noqa: BLE001
        return None, None
    model = os.environ.get("JARVIS_VISION_MODEL") or "moondream"
    try:
        client = LLMClient(model=model)
        if not client.is_available() or not client.model_available():
            return None, None
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        prompt = ("صف هذه الصورة بالعربي المصري البسيط في جملتين: "
                  "إيه اللي فيها؟" if lang == "ar"
                  else "Describe this image briefly in two sentences.")
        result = client._request("POST", "/api/generate", {
            "model": model, "prompt": prompt, "images": [b64],
            "stream": False}, timeout=120)
        if not result or result[0] != 200:
            return None, None
        text = (result[1].get("response") or "").strip()
        return (text or None), model
    except Exception:  # noqa: BLE001 - أي فشل = مفيش وصف رؤية
        return None, None


def describe_image(path):
    """يوصف صورة ويرجّع قاموس بالنتايج — أو {"error": "..."} لو فيه مشكلة.
    مبيطلعش استثناء أبدًا: أي فشل بيرجع error ودي رسالة عربي واضحة."""
    if not os.path.isfile(path):
        return {"error": "الملف مش موجود: " + os.path.basename(path)}
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTS:
        return {"error": f"الصيغة {ext or '(من غير امتداد)'} مش مدعومة — جرّب PNG أو JPG."}
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        return {"error": "الصورة أكبر من 10MB — صغّرها الأول وبعدين جرّب تاني."}
    try:
        from PIL import Image
    except Exception:  # noqa: BLE001
        return {"error": "مكتبة Pillow مش مثبّتة — ثبّتها بـ: pip install Pillow"}
    try:
        image = Image.open(path)
        image.load()
    except Exception:  # noqa: BLE001 - ملف تالف أو مش صورة فعلًا
        return {"error": "مش قادر أفتح الملف ده كصورة — ممكن يكون تالف."}
    width, height = image.size
    fmt = (image.format or ext.lstrip(".")).upper()
    if width >= height:
        orientation = "أفقية" if width > height else "مربعة"
    else:
        orientation = "عمودية"

    # التحليل على نسخة مصغّرة (أسرع) وبألوان RGB.
    small = image.convert("RGB")
    small.thumbnail((MAX_DIMENSION, MAX_DIMENSION))
    pixels = list(small.getdata())
    n = len(pixels)
    mean_r = sum(p[0] for p in pixels) / n
    mean_g = sum(p[1] for p in pixels) / n
    mean_b = sum(p[2] for p in pixels) / n
    luminance = 0.299 * mean_r + 0.587 * mean_g + 0.114 * mean_b

    # الألوان السائدة: بنكمّم الألوان لـ 4-bit لكل قناة وبنعدّ.
    counts = {}
    for r, g, b in pixels:
        key = (r >> 4, g >> 4, b >> 4)
        counts[key] = counts.get(key, 0) + 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
    dominant = []
    for (qr, qg, qb), count in top:
        rgb = (qr * 16 + 8, qg * 16 + 8, qb * 16 + 8)
        ar, en = _nearest_color_name(rgb)
        dominant.append({"rgb": rgb, "ar": ar, "en": en,
                         "percent": round(100 * count / n, 1)})
    solid = top and top[0][1] / n >= 0.9  # 90%+ لون واحد تقريبًا

    ocr = _ocr_text(image.convert("RGB"))
    vision, vision_model = _vision_description(path)

    return {
        "path": path,
        "filename": os.path.basename(path),
        "format": fmt,
        "width": width,
        "height": height,
        "orientation": orientation,
        "size_bytes": size,
        "brightness": _brightness_label(luminance),
        "luminance": round(luminance, 1),
        "dominant_colors": dominant,
        "solid_color": bool(solid),
        "ocr_available": _ocr_available(),
        "ocr_text": ocr,
        "vision_description": vision,
        "vision_model": vision_model,
    }


_ORIENTATION_EN = {"أفقية": "landscape", "عمودية": "portrait", "مربعة": "square"}
_BRIGHTNESS_EN = {"فاتحة": "bright", "متوسطة الإضاءة": "medium brightness", "غامقة": "dark"}


def _color_label(color, lang):
    return color["en"] if lang == "en" else color["ar"]


def format_description(info, lang="ar"):
    """يحوّل نتيجة describe_image لوصف عربي مقروء (للطباعة).
    لو فيه error بيرجّع رسالة الخطأ زي ما هي."""
    if "error" in info:
        return info["error"]
    lines = []
    if lang == "en":
        lines.append(f"Image {info['filename']}: {info['format']}, "
                     f"{info['width']}x{info['height']} "
                     f"({_ORIENTATION_EN.get(info['orientation'], info['orientation'])}), "
                     f"{info['size_bytes'] // 1024} KB, "
                     f"{_BRIGHTNESS_EN.get(info['brightness'], info['brightness'])}.")
    else:
        lines.append(f"الصورة «{info['filename']}»: {info['format']}، "
                     f"أبعادها {info['width']}×{info['height']} ({info['orientation']})، "
                     f"حجمها {info['size_bytes'] // 1024} كيلوبايت، إضاءتها {info['brightness']}.")
    colors = ", ".join(
        f"{_color_label(c, lang)} ({c['percent']}%)" for c in info["dominant_colors"])
    lines.append("الألوان السائدة: " + colors + "." if lang == "ar"
                 else "Dominant colors: " + colors + ".")
    if info["solid_color"]:
        lines.append("الصورة لون واحد تقريبًا (مفيهاش تفاصيل كتير)." if lang == "ar"
                     else "The image is almost one solid color.")
    if info["ocr_text"]:
        lines.append(f"النص اللي لقيته في الصورة: «{info['ocr_text']}»" if lang == "ar"
                     else f"Text found in the image: \"{info['ocr_text']}\"")
    elif not info["ocr_available"]:
        lines.append("ملحوظة: الـ OCR مش مثبّت (Tesseract) — فمقدرش أقرأ نص من الصور لسه. شوف MEDIA-SETUP.md." if lang == "ar"
                     else "Note: OCR (Tesseract) is not installed — I cannot read text from images yet. See MEDIA-SETUP.md.")
    if info["vision_description"]:
        lines.append(f"وصف موديل الرؤية ({info['vision_model']}): {info['vision_description']}" if lang == "ar"
                     else f"Vision model ({info['vision_model']}): {info['vision_description']}")
    else:
        lines.append("ملحوظة: مفيش موديل رؤية محلي شغال — الوصف ده من تحليل الألوان والأبعاد بس، مش فهم حقيقي للمحتوى. شوف MEDIA-SETUP.md." if lang == "ar"
                     else "Note: no local vision model is running — this description is from colors and dimensions only, not real content understanding. See MEDIA-SETUP.md.")
    return "\n".join(lines)


def short_summary(info, lang="ar"):
    """ملخص قصير (سطر أو سطرين) — ده اللي بيتقال صوت في وضع الصوت."""
    if "error" in info:
        return info["error"]
    colors = " و".join(_color_label(c, lang) for c in info["dominant_colors"][:2])
    base = (f"الصورة {info['width']}×{info['height']}، {info['orientation']}، "
            f"إضاءتها {info['brightness']}، وألوانها السائدة {colors}." if lang == "ar"
            else f"Image {info['width']}x{info['height']}, "
            f"{_ORIENTATION_EN.get(info['orientation'], info['orientation'])}, "
            f"{_BRIGHTNESS_EN.get(info['brightness'], info['brightness'])}, "
            f"dominant colors {colors}.")
    if info["vision_description"]:
        return base + " " + info["vision_description"]
    if info["ocr_text"]:
        return base + (f" النص اللي فيها: «{info['ocr_text']}»" if lang == "ar"
                       else f" Text in it: \"{info['ocr_text']}\"")
    return base
