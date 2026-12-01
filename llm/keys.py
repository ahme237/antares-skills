# llm/keys.py — مدير مفاتيح API بتاع جارفيس (مكتبة قياسية بس).
#
# أحمد يضيف مفاتيحه بنفسه، والمفاتيح بتتخزن في ملف محلي بس:
# - ملف `.env` في جذر المشروع — وهو أصلًا في `.gitignore` بتاع الريبو،
#   فعمره ما بيترفع GitHub، وعمره ما بيتكتب في memory.json، وعمره ما بيتسجّل
#   في أي لوج. الملف بيتعمل بصلاحيات 0600 (قراءة/كتابة لصاحبه بس).
# - الأولوية في القراءة: متغير البيئة أولًا (JARVIS_KIMI_API_KEY...)،
#   بعدين ملف `.env`. يعني مفتاح في البيئة بيكسب على اللي في الملف.
# - list_keys() بترجّع قيم مموّهة بس (أول 4 + آخر 4 حروف) — المفتاح الكامل
#   عمره ما بيطلع من المدير ده إلا لـ get_key()، اللي بيستخدمه العميل
#   نفسه عشان ينادي السيرفر، ومش بيتطبع ولا بيتسجّل أبدًا.
#
# ملحوظة: ده مدير تخزين بس — أمر الشات نفسه ("أضف مفتاح كيمي...") وربطه
# في jarvis.py خطوة تانية لسه متعملتش. لحد ما تتعمل، أحمد يضيف مفتاحه
# بالأمر اليدوي في LLM-DUAL-SETUP.md أو بمتغير بيئة في ويندوز.

import os
import re

# المزودين المعروفين: الاسم -> متغير البيئة بتاعه.
PROVIDER_ENV = {
    "kimi": "JARVIS_KIMI_API_KEY",
}

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_KEYS_FILE = os.path.join(_PROJECT_ROOT, ".env")

_PROVIDER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")


def _keys_file():
    """مسار ملف المفاتيح. JARVIS_KEYS_FILE تجاوز للاختبارات/المتقدمين بس."""
    return os.environ.get("JARVIS_KEYS_FILE") or _DEFAULT_KEYS_FILE


def _env_name(provider):
    """اسم متغير البيئة لمزود — 'kimi' -> 'JARVIS_KIMI_API_KEY'."""
    known = PROVIDER_ENV.get((provider or "").lower())
    if known:
        return known
    clean = re.sub(r"[^A-Z0-9]", "_", (provider or "").upper())
    return f"JARVIS_{clean}_API_KEY"


def _valid_provider(provider):
    return isinstance(provider, str) and bool(_PROVIDER_RE.match(provider))


def _valid_key(key):
    return (isinstance(key, str) and bool(key.strip())
            and "\n" not in key and "\r" not in key)


def _read_dotenv(path):
    """يقرأ ملف .env ويرجّع dict مرتب — ملف مش موجود = dict فاضي."""
    data = {}
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return data
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if name:
            data[name] = value
    return data


def _write_dotenv(path, data):
    """يكتب الـ dict في ملف .env. ملف جديد بيتعمل بصلاحيات 0600."""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    created = not os.path.exists(path)
    with open(path, "w", encoding="utf-8") as f:
        for name, value in data.items():
            f.write(f"{name}={value}\n")
    if created:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _mask(value):
    """تمويه: أول 4 + '...' + آخر 4 — 'sk-t...cdef'. قصير جدًا = '****'."""
    if not value or len(value) <= 8:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def get_key(provider):
    """يرجّع المفتاح الكامل لمزود، أو None لو مش موجود.
    الأولوية: متغير البيئة، بعدين ملف .env. اسم مزود غلط = None."""
    if not _valid_provider(provider):
        return None
    env_name = _env_name(provider)
    from_env = os.environ.get(env_name)
    if from_env and from_env.strip():
        return from_env.strip()
    return _read_dotenv(_keys_file()).get(env_name) or None


def add_key(provider, key):
    """يحفظ مفتاح مزود في ملف .env المحلي. يرجّع True.
    بيرمي ValueError لو الاسم أو المفتاح مش سليم (اسم فيه رموز، أو مفتاح
    فاضي/فيه سطر جديد). المفتاح عمره ما بيتطبع ولا بيتسجّل هنا."""
    if not _valid_provider(provider):
        raise ValueError(f"provider name invalid: {provider!r}")
    if not _valid_key(key):
        raise ValueError("API key must be a non-empty single-line string")
    path = _keys_file()
    data = _read_dotenv(path)
    data[_env_name(provider)] = key.strip()
    _write_dotenv(path, data)
    return True


def delete_key(provider):
    """يمسح مفتاح مزود من ملف .env بس. يرجّع True لو اتمسح، False لو
    مكنش موجود أصلًا في الملف. ملحوظة: لو المفتاح موجود في متغير بيئة،
    المسح من الملف مش بيلغيه — get_key() هيفضل يرجّع قيمة البيئة."""
    if not _valid_provider(provider):
        return False
    path = _keys_file()
    data = _read_dotenv(path)
    env_name = _env_name(provider)
    if env_name not in data:
        return False
    del data[env_name]
    _write_dotenv(path, data)
    return True


def list_keys():
    """قايمة المفاتيح الموجودة — بقيم مموّهة بس، عمرها ما فيها مفتاح كامل.
    كل عنصر: {"provider", "env_var", "masked", "source"} حيث source هي
    "env" (من متغير البيئة) أو "file" (من ملف .env)."""
    found = {}
    for provider, env_name in PROVIDER_ENV.items():
        value = get_key(provider)
        if value:
            source = "env" if os.environ.get(env_name) else "file"
            found[provider] = {"provider": provider, "env_var": env_name,
                               "masked": _mask(value), "source": source}
    for env_name, value in _read_dotenv(_keys_file()).items():
        if not value or not env_name.startswith("JARVIS_"):
            continue
        provider = env_name[len("JARVIS_"):].lower()
        provider = re.sub(r"_api_key$", "", provider)
        provider = provider.replace("_", "-")
        if provider in found:
            continue
        found[provider] = {"provider": provider, "env_var": env_name,
                           "masked": _mask(value), "source": "file"}
    return [found[name] for name in sorted(found)]
