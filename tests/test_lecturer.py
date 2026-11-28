# tests/test_lecturer.py — اختبارات وضع المحاضر (Lecturer Mode)
# دروس توعية أمنية بالعربي: شرح مفاهيمي ودفاعي بس، من غير أي كود هجومي.
# بتشتغل بـ pytest:  python -m pytest tests/ -q
# قاعدة ذهبية (H5): كل الكتابة في tmp_path — عمرها ما بتكتب في ملفات المشروع
# الحقيقية، والاختبارات معزولة وبترجّع أي حالة عامة بعدها.

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jarvis  # noqa: E402
from neural_net.train import load_examples  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LECTURER_DIR = Path(ROOT, "knowledge", "lecturer")

LECTURER_FILES = (
    "01-ransomware-explained.md",
    "02-reverse-engineering-basics.md",
    "03-malware-families.md",
    "04-awareness-talk.md",
)


# ---------- ملفات الدروس ----------

def test_lecturer_files_exist_with_5_questions_each():
    for name in LECTURER_FILES:
        path = LECTURER_DIR / name
        assert path.exists(), f"missing lecturer file: {name}"
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        # عدّ سطور الأسئلة بس (مش أي "س:" جوّه كلمة زي "الدرس:").
        assert sum(1 for l in lines if l.startswith("س:")) == 5, f"{name} must have exactly 5 practice questions"
        assert sum(1 for l in lines if l.startswith("ج:")) == 5, f"{name} must have exactly 5 answers"
        # كل درس فيه نص محاضرة يُقرأ بصوت عالٍ + مصطلحات إنجليزي/عربي.
        assert "نص الدرس" in text or "نص المحاضرة" in text, f"{name} must have a read-aloud script"
        assert "مصطلحات" in text, f"{name} must have a key-terms section"
        assert "English" in text, f"{name} must have English key terms"


def test_lecturer_knowledge_has_20_qa():
    pairs = jarvis.load_lecturer_knowledge()
    assert len(pairs) == 20, f"expected 20 lecturer Q&As (4 files x 5), got {len(pairs)}"
    lessons = jarvis.load_lecturer_lessons()
    assert len(lessons) == 4, f"expected 4 lessons, got {len(lessons)}"
    assert all(len(qa) == 5 for _, qa in lessons)


def test_total_knowledge_includes_lecturer():
    pairs = jarvis.load_knowledge()
    assert len(pairs) == 86, f"expected 86 total Q&As (16 base + 25 cyber + 20 lecturer + 20 marketing + 5 competitors), got {len(pairs)}"


# ---------- جارفيس بيجاوب أسئلة المحاضر ----------

LECTURER_QUESTIONS = [
    ("ما هي دورة حياة برنامج الفدية؟", "الوصول"),
    ("ما الفرق بين التحليل الثابت والتحليل الديناميكي؟", "من غير تشغيله"),
    ("ما هي علامات إصابة جهازي ببرنامج تحكم عن بعد؟", "الكاميرا"),
    ("ما هي أفضل طريقة للنسخ الاحتياطي ضد برنامج الفدية؟", "3-2-1"),
]


def test_jarvis_answers_lecturer_questions():
    pairs = jarvis.load_knowledge()
    for question, expected in LECTURER_QUESTIONS:
        answer = jarvis.find_answer(pairs, question)
        assert answer is not None, f"Jarvis must answer: {question}"
        assert expected in answer, f"answer to {question!r} must mention {expected!r}"


def test_lecturer_answers_say_do_not_pay_ransom():
    pairs = jarvis.load_lecturer_knowledge()
    answer = jarvis.find_answer(pairs, "لماذا لا يجب دفع الفدية؟")
    assert answer is not None and "متدفعش" in answer
    answer = jarvis.find_answer(pairs, "ما هي دورة حياة برنامج الفدية؟")
    assert answer is not None and "متدفعش" in answer


# ---------- وضع المحاضر في الحلقة الرئيسية ----------

def test_lecturer_mode_triggers():
    assert jarvis.is_lecturer_trigger("وضع المحاضر") is True
    assert jarvis.is_lecturer_trigger("اشرح لي برنامج الفدية") is True
    assert jarvis.is_lecturer_trigger("lecturer mode") is True
    assert jarvis.is_lecturer_trigger("اشرح") is True
    assert jarvis.is_lecturer_trigger("الساعة كام") is False
    assert jarvis.is_lecturer_trigger("افتح يوتيوب") is False
    assert jarvis.is_lecturer_off("اقفل وضع المحاضر") is True
    assert jarvis.is_lecturer_off("اخرج من وضع المحاضر") is True
    assert jarvis.is_quiz_request("اختبرني") is True
    assert jarvis.is_quiz_answers_request("وريني الإجابات") is True


def test_lecturer_quiz_has_one_question_per_lesson():
    quiz = jarvis.lecturer_quiz_text()
    assert "اختبار سريع" in quiz
    # سؤال واحد من كل درس من الأربعة.
    for title in ("برنامج الفدية", "الهندسة العكسية",
                  "البرمجيات الخبيثة", "توعية"):
        assert title in quiz, f"quiz must include a question from: {title}"
    answers = jarvis.lecturer_quiz_answers_text()
    assert "إجابات الاختبار" in answers
    assert "الإجابة:" in answers


def test_lecturer_quiz_answers_without_quiz():
    jarvis._LAST_QUIZ = []
    assert "اختبرني" in jarvis.lecturer_quiz_answers_text()


def test_lecturer_mode_session(capsys, tmp_path, monkeypatch):
    # جلسة كاملة: صحيان، دخول وضع المحاضر، سؤال، اختبار، إجابات، خروج.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "logs" / "learning_log.csv"))
    inputs = iter([
        "جارفيس",
        "وضع المحاضر",
        "ما هي دورة حياة برنامج الفدية؟",
        "اختبرني",
        "وريني الإجابات",
        "اقفل وضع المحاضر",
        "اخرج",
    ])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "وضع المحاضر شغال" in out, "lecturer intro must list the lessons"
    assert "برنامج الفدية ببساطة" in out
    assert "خطوة بخطوة" in out, "lecturer answers must use the teaching style"
    assert "الوصول" in out, "ransomware lifecycle answer must appear"
    assert "اختبار سريع" in out
    assert "إجابات الاختبار" in out
    assert "قفلت وضع المحاضر" in out
    assert "مع السلامة" in out


def test_lecturer_trigger_with_topic_answers_at_once(capsys, tmp_path, monkeypatch):
    # "اشرح لي برنامج الفدية" بيدخّل وضع المحاضر وبيجاوب في نفس الرد.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jarvis, "LOG_PATH", str(tmp_path / "logs" / "learning_log.csv"))
    inputs = iter(["جارفيس", "اشرح لي برنامج الفدية", "اخرج"])
    jarvis.main(input_func=lambda prompt="": next(inputs))
    out = capsys.readouterr().out
    assert "وضع المحاضر شغال" in out
    assert "خطوة بخطوة" in out


# ---------- أمثلة النوايا ----------

def test_lecturer_intents_loaded_for_training():
    assert (Path(ROOT, "neural_net", "data", "lecturer_intents.csv")).exists()
    texts, intents = load_examples()
    assert len(texts) >= 95, f"expected 95+ training examples, got {len(texts)}"
    assert "ما هي دورة حياة برنامج الفدية؟" in texts
    assert intents[texts.index("ما هي دورة حياة برنامج الفدية؟")] == "answer_question"
    assert "ما الفرق بين التحليل الثابت والتحليل الديناميكي؟" in texts


# ---------- الأمان: لا كود هجومي في الريبو ----------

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
    # نفس نهج test_round2.py: فحص كل ملف .py و.md في المشروع
    # ضد أنماط كود التشفير والحمولات الهجومية — وملفات الاختبار
    # نفسها مستثناة لأنها بتحتوي القايمة دي كنص.
    offenders = []
    for dirpath, _dirs, files in os.walk(ROOT):
        if "__pycache__" in dirpath or ".pytest_cache" in dirpath:
            continue
        if os.path.basename(dirpath) == "tests":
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


def test_lecturer_files_are_conceptual_only():
    # دروس المحاضر شرح مفاهيمي ودفاعي بس: بتقول صراحة إنها
    # من غير كود، وبتقول متدفعش الفدية، وبتحذّر من التشغيل
    # على جهاز حقيقي.
    for name in LECTURER_FILES:
        text = (LECTURER_DIR / name).read_text(encoding="utf-8")
        assert "مفيهوش أي كود" in text, f"{name} must state it contains no code"
    ransom = (LECTURER_DIR / "01-ransomware-explained.md").read_text(encoding="utf-8")
    assert "متدفعش" in ransom
    re_basics = (LECTURER_DIR / "02-reverse-engineering-basics.md").read_text(encoding="utf-8")
    assert "ممنوع تمامًا" in re_basics
    assert "جهاز افتراضي معزول" in re_basics


# ---------- التوثيق ----------

def test_lecturer_mode_doc_exists():
    doc = Path(ROOT, "LECTURER-MODE.md")
    assert doc.exists(), "missing LECTURER-MODE.md"
    text = doc.read_text(encoding="utf-8")
    for title in ("برنامج الفدية", "الهندسة العكسية",
                  "البرمجيات الخبيثة", "محاضرة توعية"):
        assert title in text, f"doc must list lesson: {title}"
    assert "وضع المحاضر" in text
    assert "اختبرني" in text
