# تقرير الاختبارات — جارفيس v1

> **مصدر الحقيقة الوحيد لعدد الاختبارات هو الملف ده (V2-M11).**
> أي رقم في مستند تاني (VOICE-PLAN.md 107، FIXES-ROUND2.md 65، FIXES.md 46،
> reports 29) هو لقطة بتاريخه — شوف هنا للعدد الحالي.

## إزاي تشغّلها
من مجلد `jarvis-v1`:
```
pip install pytest numpy
python -m pytest tests/ -v
```
**ملحوظة عن الباك-إند (28 نوفمبر 2026 — V2-M1):** اختبارات `tests/test_round2.py`
القديمة بتنادي `/command` من غير توكن، فهي محتاجة `JARVIS_NO_AUTH=1`:
```
JARVIS_NO_AUTH=1 python -m pytest tests/test_round2.py -q
```
أو شغّل المجموعة الكاملة — ملف `tests/test_fixes_v2c.py` بيضبط المتغير ده
تلقائيًا عند الاستيراد لنفس السبب. اختبارات التوكن الجديدة في
`tests/test_fixes_v2c.py` بتلغي المتغير جوّه الاختبار نفسه عشان تختبر
الرفض الحقيقي (401). (الصح على المدى الطويل: تحديث `test_round2.py`
عشان يبعت التوكن — مش في نطاق جولة الإصلاح دي.)

## النتيجة (آخر تشغيل: 28 نوفمبر 2026، على بيئة الاختبار هنا — Linux + Python 3.12)
**180 اختبار — 180 ناجح، 0 فاشل** (حسب `REVIEW-v2.md`: التشغيل الكامل
14.94 ثانية، تحذيران بس عن `aifc` و`audioop` المهملتين في Python 3.13).

| ملف الاختبار | العدد |
|---|---|
| tests/test_coder.py | 26 |
| tests/test_jarvis.py | 22 |
| tests/test_lecturer.py | 14 |
| tests/test_llm_memory.py | 18 |
| tests/test_media.py | 29 |
| tests/test_neural_net.py | 14 |
| tests/test_round2.py | 19 |
| tests/test_startup.py | 10 |
| tests/test_voice.py | 28 |
| **المجموع** | **180** |

الاختبارات معزولة (H5): بتكتب في مجلدات مؤقتة بس — تشغيلها مش بيغيّر `sites/` ولا `model.npz` الحقيقي ولا `logs/learning_log.csv` الحقيقي.

## لقطة قديمة — جداول الـ 46 اختبار (28 نوفمبر 2026، قبل الصوت والوسائط والـ LLM)
الجداول اللي تحت من تشغيل الـ 46 اختبار وقت `FIXES.md`؛ محفوظة كتاريخ،
والعدد الحالي هو 180 اللي فوق.

### tests/test_jarvis.py — 22 اختبار، كلهم ناجحين
| الاختبار | بيأكد إيه |
|---|---|
| test_knowledge_has_15_pairs | ملف المعرفة فيه 15 سؤال وجواب بالظبط |
| test_find_answer_arabic_and_english | الإجابة شغالة بالعربي والإنجليزي، والغريب بيرجع "مش عارف" |
| test_find_answer_no_false_positives | "ازاي افتح يوتيوب؟" و"I am" لوحدهم مش بيرجعوا إجابة غلط (H9) |
| test_requirements_are_pinned_and_uncommented | requirements.txt فيه numpy/pytest/pyautogui مثبّتة (C1) |
| test_license_exists_and_is_mit | ملف LICENSE موجود ورخصة MIT |
| test_dangerous_command_never_deletes_outside_project_dir | المسح مقيد بمجلد المشروع مش cwd (H2) |
| test_protected_files_case_and_trailing_dot_bypass | "JARVIS.PY" و"jarvis.py." محميين (H1) |
| test_protected_files_cover_whole_project | كل ملفات المشروع محمية: app.py وmodel.npz وintents.csv والاختبارات... (H2) |
| test_webdev_escapes_title_and_confirms_overwrite | العنوان بيتهرّب، والكتابة فوق موقع موجود لازم تأكيد |
| test_site_name_extraction_english | "create site mysite" بتطلع "mysite" مش "create" (H8) |
| test_handle_webdev_creates_english_site | "create site mysite" بتعمل sites/mysite/ فعلًا (H8) |
| test_help_command_lists_stop_and_exit | أمر "مساعدة" بيعرض قف/اخرج وكل الأوامر |
| test_stop_during_approval_sleeps_jarvis | "قف" أثناء الموافقة بتنيّم جارفيس |
| test_bilingual_detection | كشف اللغة + كلمة الصحيان جارفيس/jarvis |
| test_safe_command_time_runs_immediately | الأمر الآمن (الساعة) بيتنفذ من غير أي سؤال موافقة |
| test_dangerous_command_refused_without_yes | أمر المسح مع "لا" — الملف بيفضل موجود |
| test_dangerous_command_runs_only_with_yes | نفس الأمر مع "نعم" — بس ساعتها بيتمسح |
| test_dangerous_command_never_deletes_protected_files | حتى مع "نعم"، ملف jarvis.py مرفوض مسحه |
| test_webdev_creates_site | موقع جديد فيه index.html + style.css + script.js، والاسم الغلط بيترفض |
| test_main_loop_wake_arabic_english_safe_dangerous_and_exit | جلسة كاملة: صحيان، عربي، إنجليزي، أمر آمن، أمر خطير مرفوض، موقع، خروج |
| test_backend_health_and_ask | الباك-إند: /health بيرجع ok، و/ask بيجاوب من knowledge.txt |
| test_backend_rejects_dangerous_commands | الباك-إند بيرفض أمر المسح بـ 403، و/sites شغال |

### tests/test_neural_net.py — 14 اختبار، كلهم ناجحين
| الاختبار | بيأكد إيه |
|---|---|
| test_training_runs_and_saves_model | التدريب بيشتغل وبيحفظ model.npz، دقة التدريب 100% ودقة الاختبار 47% (على 59 مثال، تقسيم train/test) |
| test_load_model_without_pickle | النموذج بيتحمّل بـ allow_pickle=False (H3) |
| test_retrain_filters_command_and_rejected_rows | "command" والمرفوض ميدخلوش إعادة التدريب (H4) |
| test_retrain_backs_up_old_model | نسخة احتياطية بطابع زمني قبل الكتابة فوق النموذج (H4) |
| test_retrain_keeps_old_model_when_new_is_worse | النموذج الجديد الأسوأ بيترفض والقديم بيفضل (H4) |
| test_learned_skill_is_registered_in_tools_json | المهارة المتعلمة بتتسجل في tools.json (H6) |
| test_find_in_registry_searches_learned_skill_files | البحث بيلاقي skills/*.json كمان (H6) |
| test_prediction_works_on_paraphrases | "شغل يوتيوب" → open_youtube، والكلام الغريب → مفيش تخمين |
| test_prediction_without_model_returns_none | من غير نموذج مدرّب، التنبؤ بيرجع None مش بيخمن |
| test_vocab_and_vector | القاموس والمتجهات مظبوطين |
| test_retrain_from_log_works | إعادة التدريب من سجل فيه تصحيح بتشتغل، والتصحيح بيتاخد |
| test_retrain_with_empty_log_still_trains | السجل الفاضي مش بيوقّع إعادة التدريب — بيدرّب من الأمثلة الأصلية |
| test_jarvis_logs_every_command | كل أمر بيتسجل في learning_log.csv بنجاحه |
| test_jarvis_uses_neural_net_for_paraphrase | جارفيس بيفهم "شغل يوتيوب" عن طريق الشبكة وبيطبع "الشبكة فهمت قصدك" |

## اللي اتجرّب يدويًا كمان (من غير pytest)
- `python -m neural_net.train` — درّب على 59 مثال، دقة التدريب 100% ودقة الاختبار 47% (تقسيم train/test بذرة 42 — الدقة بتتغير 47–73% حسب التقسيم، والمتوسط ~64% على 5 تقسيمات)، وحفظ `neural_net/model.npz`.
  **ملحوظة 28 نوفمبر 2026 (V2-M16): دي لقطة عند 59 مثالًا. القياس الحالي
  على 102 مثال: دقة تدريب 99% ودقة اختبار 83% (بذرة 42) — شوف `README.md`.**
- تنبؤات يدوية: "شغل يوتيوب" → open_youtube (97%)، "الساعة كام" → tell_time (95%)، "create site mysite" → new_site (99%)، "كلام غريب تماما ززز" → مفيش تخمين.
- جلسة `jarvis.py` بإدخال جاهز (piped): صحيان، عربي، إنجليزي، أمر آمن، أمر خطير مع "لا" (الملف فضل موجود)، موقع جديد، خروج — كلها اشتغلت.

## اللي لسه محتاج جهاز أحمد نفسه (متجرّبش هنا ومش مدّعي إنه شغال)
- **الصوت والتسقيف (clap):** محتاجين المايك على جهاز أحمد (سماعة HP H100) — النسخة دي بالكتابة.
- **فتح كروم/يوتيوب فعليًا على ويندوز:** الكود بيطلب الفتح وبيبلّغ، بس التأكيد البصري لازم على جهازه.
- **Run as administrator:** لازم أحمد يشغّل التيرمينال كأدمن بنفسه لما يحتاج مهمة أدمن.
- **تثبيت مكتبات على ويندوز:** `pip install numpy pytest pyautogui` على جهازه لسه متعملش.
