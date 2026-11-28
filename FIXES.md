# FIXES.md — إصلاحات ما بعد المراجعة (REVIEW.md) — جارفيس v1

**التاريخ:** 28 نوفمبر 2026
**المرجع:** `REVIEW.md` (تقرير فريق الـ 50 وكيل)
**الاختبارات:** قبل الإصلاحات **29 ناجح** — بعد الإصلاحات **46 ناجح، 0 فاشل** (`python -m pytest tests/ -q`).
الـ 17 اختبار الزيادة كلها اختبارات انحدار (regression) للإصلاحات دي.
**ملحوظة 28 نوفمبر 2026 (V2-M11): الأرقام دي لقطة وقت كتابة الملف ده؛
العدد الحالي مصدره الوحيد `TESTING.md` (180/180 يوم 28 نوفمبر 2026).**
**ملحوظة:** مفيش push لـ GitHub اتعمل هنا، ولا تغيير في visibility، ولا حذف لملفات المستخدم.
`logs/learning_log.csv` رجّع لحالته قبل الإصلاحات (70 سطر) بعد ما تلوث مؤقتًا في تشغيل وسيط.

---

## Critical

### C1 — requirements.txt كان كله تعليقات
- **الملف:** `requirements.txt:6,8,10`
- **اللي كان غلط:** حسب REVIEW كل الاعتماديات كانت معلّقة (`#`) فـ `pip install -r requirements.txt` مش بيثبّت حاجة.
- **اللي اتلاقى عند التحقق:** الملف كان متصلحًا أصلًا قبل بداية الشغل ده — `numpy==1.26.4` و`pytest==9.2.0` و`pyautogui==0.9.54` مش معلّقة ومثبّتة بإصدارات. مفيش تغيير في الملف.
- **اختبار الانحدار:** `test_requirements_are_pinned_and_uncommented` (في `tests/test_jarvis.py`) — بيأكد إن السطور مش معلّقة وإن التلات مكتبات مثبّتة بإصدار.

### C2 — غياب knowledge.txt بيوقّع البرنامج
- **الملف:** `jarvis.py:166`
- **اللي كان غلط:** حسب REVIEW غياب `knowledge.txt` بيوقّع البرنامج بـ `FileNotFoundError` غير ملتقطة.
- **اللي اتلاقى عند التحقق:** الإصلاح كان موجودًا أصلًا — `load_knowledge()` فيها `try/except FileNotFoundError` برسالة ودية و`return []`. مفيش تغيير في الكود.
- **اختبار الانحدار:** `test_load_knowledge_missing_file_returns_empty` (موجود أصلًا في `tests/test_startup.py`) — بيرجّع `[]` من غير استثناء.

---

## High

### H1 — حماية الملفات بتتخطى على ويندوز (حالة الحروف + نقطة زايدة)
- **الملف:** `commands.py:46-53` (`_normalize_name`)، `commands.py:89-110` (`_safe_delete`)
- **اللي كان غلط:** المقارنة كانت case-sensitive، فـ `"JARVIS.PY"` و`"jarvis.py."` مش محميين، وويندوز بيتعامل معاهم كأنهم `jarvis.py`.
- **اللي اتغيّر:** دالة `_normalize_name()` جديدة — بتشيل المسافات والنقط الزايدة من الآخر وتعمل `casefold()` قبل أي مقارنة. `_safe_delete()` بتقارن الاسم المطبّع ضد `PROTECTED`، وبتمسح بالاسم المطبّع نفسه.
- **اختبار الانحدار:** `test_protected_files_case_and_trailing_dot_bypass` — بيجرّب `"JARVIS.PY"` و`"jarvis.py."` و`"Jarvis.Py "` و`"JARVIS.PY."` مع "نعم"، وبيأكد إن `jarvis.py` لسه موجود وإن النتيجة `success=False`.

### H2 — قائمة PROTECTED ناقصة + المسح من os.getcwd()
- **الملف:** `commands.py:18-35` (`PROTECTED`)، `commands.py:37` (`BASE_DIR`)، `commands.py:89-110` (`_safe_delete`)
- **اللي كان غلط:** 8 أسماء بس — `app.py` و`model.py` و`model.npz` و`intents.csv` وملفات `tests/` كلها قابلة للمسح. والمسح كان من `os.getcwd()` مش من مجلد المشروع، فلو اتشغّل من مجلد تاني بيمسح ملفات برّه المشروع (ومثبت بحذف فعلي في المراجعة).
- **اللي اتغيّر:** `PROTECTED` اتوسعت لـ 27 اسمًا بتغطي كل ملفات المشروع (جذر، `backend/app.py`، `neural_net/`، `neural_net/data/intents.csv`، `model.npz`، `skills/`، `startup/`، `tests/*.py`، `.gitignore`، `TESTING.md`، `LICENSE`، `FIXES.md`...). والمسح بقى من `BASE_DIR` (مجلد `commands.py` نفسه) بس، مش من `os.getcwd()` أبدًا. و`_safe_delete()` بقت ترجّع `False` عند الرفض (كانت `True` على طول).
- **اختبار الانحدار:**
  - `test_protected_files_cover_whole_project` — بيأكد إن `app.py` و`model.py` و`train.py` و`retrain.py` و`intents.csv` و`model.npz` و`.gitignore` و`TESTING.md` و`test_jarvis.py` و`learn_skill.py` و`tools.json` لسه موجودين بعد "نعم".
  - `test_dangerous_command_never_deletes_outside_project_dir` — ملف في `tmp_path` برّه المشروع بيفضل موجود حتى بـ "نعم".
  - `test_dangerous_command_runs_only_with_yes` — اتعدّل عشان الضحية تبقى في `BASE_DIR` (مش `tmp_path`) مع `chdir` لمجلد مؤقت، فبيثبت إن المسح من مجلد المشروع مش من `cwd`.

### H3 — allow_pickle=True في تحميل النموذج
- **الملف:** `neural_net/model.py:108`
- **اللي كان غلط:** `np.load(..., allow_pickle=True)` بينفذ كود من ملف `model.npz` متلاعَب فيه — والملف هيترفع على GitHub.
- **اللي اتغيّر:** سطر واحد: `allow_pickle=True` ← `allow_pickle=False`.
- **التحقق:** النموذج الحالي لسه بيتحمّل بنجاح (اتأكد قبل التغيير وبعده، والتنبؤات رجعت 97% / 95%).
- **اختبار الانحدار:** `test_load_model_without_pickle` (في `tests/test_neural_net.py`) — بيأكد إن الكود مفيهوش `allow_pickle=True` أبدًا، وإن `load_model()` بيحمّل `model.npz` الحقيقي (vocab ≥ 69، 14 intent).

### H4 — تسميم إعادة التدريب (فئة "command" الوهمية + الرفض بيتسجّل نجاح)
- **الملفات:**
  - `jarvis.py:369-370` (التسجيل بالنية الحقيقية)، `commands.py:41-57` (`LAST_OUTCOME` + `_record_outcome`) وكل فروع `handle_command` بتسجّل نيتها
  - `neural_net/retrain.py:32,54` (الفلترة)، `retrain.py:60-70` (`accuracy_on`)، `retrain.py:72-108` (`main`: backup + مقارنة الدقة)
- **اللي كان غلط:** (1) `jarvis.py` كان بيسجّل كل أمر جهاز بـ intent = `"command"` و`success=yes` على طول — حتى الأمر المرفوض اتسجّل `امسح ملف test-delete-me.txt,command,yes`. (2) `retrain.py` كان بيقبل أي intent ناجح ما عدا `"unknown"`، فـ `"command"` بقت فئة 15 وهمية وبوّظت النموذج ("الساعة كام" بقت `command` 79%). (3) بلا backup ولا مقارنة دقة قبل الكتابة فوق `model.npz`.
- **اللي اتغيّر:**
  - `commands.py`: كل أمر بيسجّل نيته الحقيقية ونجاحه في `LAST_OUTCOME` (آمن = `success=True`؛ خطير مرفوض أو ملف محمي = `success=False`؛ خطير موافق عليه ومنفذ = `True`).
  - `jarvis.py`: بعد `handle_command` بيسجّل `LAST_OUTCOME` (النية الحقيقية + `success` الحقيقي) بدل `("command", True)`.
  - `retrain.py`: `load_log_examples` بيرفض `"command"` و`"unknown"` (`BLOCKED_LOG_INTENTS`)؛ و`main()` بقت تقبل `out` (عشان الاختبارات)، وبتحسب دقة النموذج القديم على الأمثلة الأصلية، وتدرّب الجديد في ملف مؤقت، وبتقارن — لو الجديد أسوأ بتمسح المؤقت وبتحتفظ بالقديم وبترجّع دقته؛ ولو الجديد أحسن (أو مفيش قديم) بتعمل نسخة احتياطية `model.npz.bak.YYYYMMDD-HHMMSS` قبل النقل.
- **اختبارات الانحدار:**
  - `test_retrain_filters_command_and_rejected_rows` — سجل فيه `"command"` + صف مرفوض + `"unknown"`، ولا واحد منهم بيدخل التدريب، والنموذج المحفوظ مفيهوش فئة `"command"`.
  - `test_retrain_backs_up_old_model` — نسخة احتياطية واحدة بطابع زمني بتتعمل، وقابلة للتحميل.
  - `test_retrain_keeps_old_model_when_new_is_worse` — مدرب سيئ متعمد (نموذج عشوائي) — الأوزان القديمة بتفضل زي ما هي، والدقة المرجعة هي دقة القديم.
  - `test_main_loop_wake_arabic_english_safe_dangerous_and_exit` — بيأكد من السجل نفسه إن "الساعة كام" بتتسجل `tell_time/yes` وإن الأمر المرفوض بيتسجل `delete_file/no` وإن مفيش أي صف بـ intent `"command"`.

### H5 — الاختبارات بتلوّث ملفات المشروع الحقيقي
- **الملفات:** `tests/test_jarvis.py` (كامل)، `tests/test_neural_net.py` (كامل)
- **اللي كان غلط:** الاختبارات بتكتب في `sites/mysite/` الحقيقي، وبتعيد كتابة `model.npz` الحقيقي، وبتغيّر `jarvis.LOG_PATH` العام بلا استرجاع، واختبار بيعمل `shutil.rmtree` على مجلد `sites/` نفسه.
- **اللي اتغيّر:**
  - `webdev.BASE` بقى بيتعاد توجيهه بـ `monkeypatch.setattr` لمجلد مؤقت في كل اختبار مواقع؛ `jarvis.LOG_PATH` بقى بيتعاد توجيهه بـ `monkeypatch.setattr` (بيرجع لوضعه تلقائيًا) بدل التعيين المباشر.
  - `retrain.main()` بقت تقبل `out=` فكل اختبارات إعادة التدريب بتكتب نماذجها في `tmp_path`.
  - `test_jarvis_uses_neural_net_for_paraphrase` بيدرّب في `tmp_path` وبيعمل `monkeypatch` لـ `jarvis.predict_intent` على النموذج المؤقت بدل ما يكتب فوق `model.npz` الحقيقي.
  - `test_main_loop...` اتشال منه `rmtree` مجلد `sites/` كاملًا — بيمسح... مفيش مسح خالص، الموقع بيتعمل في `tmp_path` وبيتمسح معاه.
  - `test_dangerous_command_runs_only_with_yes` اتعدّل (شوف H2).
  - `test_webdev_creates_site` بيأكد إن `sites/mysite` الحقيقي متعملش.
- **التحقق:** بعد آخر تشغيل `pytest` كامل: `logs/learning_log.csv` فضل 70 سطر (مازادش)، ومفيش مجلد `sites/`، ومفيش ملفات `model.npz.bak.*`، و`model.npz` متغيرش (نفس الـ md5 قبل التشغيل وبعده).
- **اختبار الانحدار:** كل اختبارات `test_jarvis.py` و`test_neural_net.py` المعدلة — خصوصًا `test_main_loop_wake_arabic_english_safe_dangerous_and_exit` و`test_webdev_creates_site` و`test_jarvis_logs_every_command` و`test_retrain_from_log_works` (كلها بتستخدم `tmp_path` دلوقتي).

### H6 — المهارة المتعلمة مش في tools.json (جارفيس بينساها تاني يوم)
- **الملف:** `skills/learn_skill.py:40-68` (`_load_learned_skill_files`)، `learn_skill.py:71-97` (`register_skill`)، `learn_skill.py:126-131` (الاستدعاء بعد الحفظ)
- **اللي كان غلط:** المهارة بتتحفظ في `skills/<package>.json` بس، والبحث (`find_in_registry`) بيدور في `tools.json` بس اللي مش بيتحدث — فجارفيس بينسى المهارة ويقترح تثبيتها من جديد.
- **اللي اتغيّر:** (1) بعد حفظ ملف المهارة، `register_skill()` بتضيفها في `tools.json` نفسه (name + library + kind safe) لو مش موجودة. (2) `find_in_registry()` بقى بيدور في `tools.json` **و** في `skills/*.json` كمان (دالة `_load_learned_skill_files`) — فحتى المهارات القديمة المحفوظة قبل الإصلاح ده بتتلاقى.
- **اختبارات الانحدار:**
  - `test_learned_skill_is_registered_in_tools_json` — بتعلّم مهارة "صور" (Pillow، مع mock لـ `subprocess.run`) في مجلد مؤقت، وبتأكد إن `pillow.json` اتحفظ **و** إن `tools.json` فيه إدخال بـ `library == "Pillow"`.
  - `test_find_in_registry_searches_learned_skill_files` — ملف مهارة موجود من غير تسجيل في `tools.json`، والبحث بيلاقيه برضه.

### H7 — بيانات الشبكة قليلة + مفيش train/test split (الـ 95% كانت حفظ)
- **الملفات:** `neural_net/data/intents.csv`، `neural_net/train.py:32-66` (`split_examples`)، `train.py:68-96` (`train_from_examples`)
- **اللي كان غلط:** 43 مثالًا بس (~3 لكل intent، و4 فئات بمثالين بس)، ومفيش تقسيم — التدريب والتقييم على نفس الأمثلة، فالـ 95% دقة حفظ مش تعميم. وأمثلة `new_site` ملوثة بـ `mysite` (3 من 4).
- **اللي اتغيّر:**
  - `intents.csv`: 43 ← **59 مثالًا**. كل intent بقى عنده 4 أمثلة على الأقل (open_google 2←5، delete_file 2←5، install_program 2←5، change_settings 2←5). أمثلة `new_site` اتنوعت (4←8: "اعمل موقع جديد"، "اعمل موقع متجر"، "new site blog"، "create site blog"...) فـ `mysite` بقت في مثالين بس من 8.
  - `train.py`: دالة `split_examples()` جديدة (تقسيم عشوائي بذرة 42، مثال واحد على الأقل من كل intent في الاختبار). `train_from_examples()` بقت تقيس دقة التدريب **ودقة الاختبار** على أمثلة مشافهاش التدريب، وبعدين تدرّب النموذج المحفوظ على كل الأمثلة. وبترجّع `(train_acc, test_acc, n)` بدل `(acc, n)`.
  - الإعدادات الافتراضية بقت `epochs=500, lr=0.2` بدل `300, 0.1` — لأن مع البيانات الجديدة كانت ثقة "الساعة كام" 41% بس عند 300/0.1 (أقل من عتبة 0.5 فجارفيس كان هيفوّتها)، وبقت 95% عند 500/0.2. دقة الاختبار على 5 تقسيمات مختلفة: 47–73%، المتوسط ~64%.
  - **ملحوظة 28 نوفمبر 2026 (V2-M16): الرقم 47–73% ده لقطة عند 59 مثالًا
    (وتقسيم واحد بذرة 42 في `train.py` — مفيش مسار كود بيقيس 5 تقسيمات
    تلقائيًا)؛ مش قياس حالي. القياس الحالي على 102 مثال: دقة اختبار
    83% (بذرة 42) — شوف `README.md` و`TESTING.md`.**
  - **الصدق:** `python -m neural_net.train` دلوقتي بيطبع: دقة التدريب 100%، دقة الاختبار 47% (بذرة 42) — والـ 95% القديمة كانت حفظ. `TESTING.md` اتحدث بالأرقام الجديدة.
- **اختبار الانحدار:** `test_training_runs_and_saves_model` — بيأكد إن الأمثلة ≥ 50، وإن أقل intent عنده ≥ 3 أمثلة، وإن `train_acc ≥ 0.9` و`test_acc` في `[0, 1]`.

### H8 — استخراج اسم الموقع بالإنجليزي غلط
- **الملف:** `jarvis.py:267-278` (`_extract_site_name`)، `jarvis.py:117-124` (`try_neural_intent`)، `jarvis.py:280-290` (`handle_webdev`)
- **اللي كان غلط:** `create site mysite` اتنبأت `new_site` 82% وأنشأت مجلد `sites/create/` — الكود كان بيشيل "اعمل موقع" و"new_site" و"new site" بس، فأول كلمة بعد الشيل كانت "create".
- **اللي اتغيّر:** دالة `_extract_site_name()` مشتركة — بتشيل فعل الأمر كله من قايمة بادئات (الأطول الأول: "create a site" قبل "create site"، و"make a site" و"build site" و"new_site" و"new site" و"اعمل موقع") وبترجّع أول كلمة بعدها. `try_neural_intent` و`handle_webdev` بيستخدموها هما الاتنين، و`handle_webdev` بقى بيقبل `input_func` وبيمرره لتأكيد الكتابة فوق موقع موجود.
- **التحقق الحي:** `predict_intent("create site mysite")` → `new_site` 99%، والاستخراج → `mysite`.
- **اختبارات الانحدار:**
  - `test_site_name_extraction_english` — `"create site mysite"` → `"mysite"`، `"create a site blog"` → `"blog"`، `"new_site mysite"` → `"mysite"`.
  - `test_handle_webdev_creates_english_site` — `"create site mysite"` بتعمل `sites/mysite/` فعلًا، و`"create"` مش في قايمة المواقع.

### H9 — find_answer بإيجابيات كاذبة (كلمة واحدة مشتركة تكفي)
- **الملف:** `jarvis.py:215-265` (`find_answer` + `_content_words` + `_STOPWORDS`)
- **اللي كان غلط:** أي كلمة واحدة مشتركة (> 3 أحرف) أو substring كانت كفاية — "ازاي افتح يوتيوب؟" رجّعت إجابة "ازاي اذاكر انجليزي؟" (كلمة "ازاي" مشتركة)، و`"I am"` و`"am"` رجّعوا "أنا أحمد".
- **اللي اتغيّر:** قواعد جديدة: (1) تطابق تام بعد التطبيع بيرجّع الإجابة على طول. (2) غير كده لازم **كلمتين محتوى مشتركتين على الأقل** (كلمات وظيفية زي "I/am/is/ازاي/ايه/ما" مستبعدة بقايمة `_STOPWORDS`) **أو** تشابه نصي ≥ 0.8 (difflib SequenceMatcher). وأحسن مطابقة بتتكسب لو فيه أكتر من مرشح.
- **اختبار الانحدار:** `test_find_answer_no_false_positives` — `"ازاي افتح يوتيوب؟"` → `None`، `"I am"` → `None`، `"am"` → `None`، وفي نفس الوقت `"ازاي اذاكر انجليزي؟"` و`"I am Ahmed"` بيرجعوا إجاباتهم الصح.

---

## Medium (السهلة الآمنة)

### M1 — مفيش ملف LICENSE
- **الملف:** `LICENSE` (جديد)
- **اللي اتغيّر:** ملف MIT License كامل، بحقوق © 2026 Ahmed Hamdy Mehran Ali.
- **اختبار الانحدار:** `test_license_exists_and_is_mit`.

### M7 — مفيش أمر مساعدة + البانر مش بيذكر قف/اخرج
- **الملف:** `jarvis.py:54-78` (`HELP_TEXT_AR`/`HELP_TEXT_EN`)، `jarvis.py:345-349` (فرع المساعدة)، `jarvis.py:330` (سطر البانر)
- **اللي اتغيّر:** أمر `مساعدة` / `help` / `المساعدة` / `الأوامر` بيطبع قايمة الأوامر بالعربي أو الإنجليزي حسب اللغة (آمنة، مواقع، تعلّم مهارة، خطيرة، **قف**، **اخرج**). والبانر عند التشغيل بقى بيقول: "اكتب (مساعدة) عشان تشوف الأوامر — و(قف) عشان أنيّمه، و(اخرج) عشان تقفل."
- **اختبار الانحدار:** `test_help_command_lists_stop_and_exit` — جلسة `جارفيس ← مساعدة ← اخرج`، والمخرجات فيها "قف" و"اخرج" و"اعمل موقع".

### M7 (تابع) — قف أثناء سؤال الموافقة بتنيّم جارفيس
- **الملفات:** `commands.py:69-84` (`_ask_approval` + `STOP_REQUESTED`)، `jarvis.py:80-86` (`_sleep_if_stop_requested`)، `jarvis.py:362,371,376` (الفحص بعد كل فرع)
- **اللي كان غلط:** `قف` أثناء الموافقة كانت بتلغي الأمر بس، وجارفيس بيفضل صاحي — رغم إن `README.md` بيقول إنها بتنيّمه.
- **اللي اتغيّر:** لو الإجابة في سؤال الموافقة كانت `قف`/`stop`، `_ask_approval` بترفّع علم `STOP_REQUESTED` وبترجّع `False`؛ الحلقة الرئيسية بتفحص العلم بعد `handle_command` و`try_neural_intent` و`handle_webdev`، ولو مرفوع بتنيّم جارفيس (`awake = False`).
- **اختبار الانحدار:** `test_stop_during_approval_sleeps_jarvis` — جلسة `جارفيس ← امسح ملف x.txt ← قف ← الساعة كام ← اخرج`: "الساعة كام" بعد الوقف مش بتتجاوب (جارفيس نايم)، و"اخرج" بتقفل عادي.

### M4 — الكتابة فوق موقع موجود + حقن title في HTML
- **الملف:** `webdev.py:18-45` (`create_site`)
- **اللي كان غلط:** `create_site` بيعيد الكتابة فوق موقع موجود بصمت (تعديلات أحمد بتضيع)، و`title` بيتحقن في HTML بلا escape. وتعليمات `python -m http.server 8000` بتتعارض مع الباك-إند على نفس المنفذ 8000.
- **اللي اتغيّر:** `title` بقى `html.escape()` قبل ما يتحط في `<title>` و`<h1>`. ولو `index.html` موجود أصلًا: من غير `confirm_func` بيرفض الكتابة ويرجّع المجلد زي ما هو؛ ولو فيه `confirm_func` بيسأل "الموقع ده موجود أصلًا — أكتب فوقه؟ (نعم/لا)" ومش بيكتب غير بـ "نعم". وتعليمات التشغيل بقت على المنفذ 8080 مع توضيح إن الباك-إند على 8000.
- **اختبار الانحدار:** `test_webdev_escapes_title_and_confirms_overwrite` — عنوان `<script>alert("x")</script>` بيطلع `&lt;script&gt;` في الـ HTML، والكتابة من غير تأكيد بتحافظ على المحتوى القديم، وبتأكيد "نعم" بتكتب فوقه.

---

## ملاحظات جانبية (مش في قايمة الإصلاحات بس اتعملت ضمن الشغل)
- `neural_net/model.npz` اتعاد تدريبه بالأمثلة الجديدة (59 مثالًا) والإعدادات الجديدة — التنبؤات دلوقتي: "شغل يوتيوب" → `open_youtube` 97% (كانت 90%)، "الساعة كام" → `tell_time` 95% (كانت 71%).
- `TESTING.md` اتحدث: 46 اختبار، 59 مثالًا، دقة التدريب 100% ودقة الاختبار 47% (بذرة 42)، وتقسيم الأقسام الجديد.
- `train.py` سطر الترويسة اتحدث عشان يقول إن فيه train/test split.
- ملفات `.bak.*` اللي طلعت من تشغيل وسيط للاختبارات اتمسحت، و`logs/learning_log.csv` رجّع لنسخته الاحتياطية (70 سطر).

## اللي متعملش (خارج نطاق المهمة)
- Mediums التانية من REVIEW (M2 فلتر الباك-إند، M3 auth/rate limiting، M5 اختبارات learn_skill الشاملة + pinning لـ pip، M6 pyautogui/screenshot، M8 توثيق الأوامر الناقصة في README، M9 فجوات .gitignore، M10 شبكة أمان الحلقة الرئيسية لـ Ctrl+C) — متعملتش لأن المهمة طلبت "السهلة الآمنة" بس من الـ Mediums، والباقي محتاج قرار من أحمد.
- Low (تحسين `detect_lang` و`is_wake`، وcache للنموذج، وتنسيق التاريخ) — متعملتش، مؤجلة لـ v1.1 حسب REVIEW.
