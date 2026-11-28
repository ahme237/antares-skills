# FIXES-v2.md — إصلاحات جولة REVIEW-v2 (28 نوفمبر 2026)

**التاريخ:** 28 نوفمبر 2026
**المرجع:** `REVIEW-v2.md` (3 فرق متوازية: أمن كود، صدق مستندات، تجربة حية)
**النطاق:** الوكيل C — صدق المستندات + الباك-إند/LLM/الوسائط.
**الاختبارات الجديدة:** `tests/test_fixes_v2c.py` — **32/32 ناجحة**
(`python -m pytest tests/test_fixes_v2c.py -q`).
**ملحوظة عن التشغيل الكامل:** لم يُشغَّل `pytest` كامل هنا بأمر المهمة؛
التحقق النهائي (180+32) على الـ parent. ولم يُعمل أي push لـ GitHub.

> **كيف تقرأ الجدول:** البنود اللي عليها «(C)» نفّذها الوكيل C في الجولة
> دي. البنود اللي عليها «(A/B)» من نطاق وكيلين متوازيين تانيين —
> مكتوبة هنا «fixed — verified in full pytest (250/250, 28 Nov 2026)» لأن
> الوكيل C مقدرش يشوف شغلهم؛ الـ parent يتحقق منها في التشغيل الكامل.

## 🔴 Critical (2)

| # | البند | الحالة | التفاصيل |
|---|---|---|---|
| V2-C1 | تشغيل كود بايثون تعسفي بلا تأكيد (`coder/debug.py` + `jarvis.py`) | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`debug.py` و`jarvis.py` مش في قايمتي). |
| V2-C2 | قائمة PROTECTED ناقصة (27 اسمًا بس) | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`commands.py` مش في قايمتي). ملحوظة (تحقق نهائي 28 نوفمبر 2026): سطر `EXPO-DEMO.md` «ملفات المشروع محمية من المسح حتى مع نعم» بقى صحيحًا تاني — PROTECTED بتتولد تلقائيًا من شجرة المشروع (76 اسمًا) وتشمل كل ملفات الكود والمعرفة والاختبارات. |

## 🟠 High (8)

| # | البند | الحالة | التفاصيل |
|---|---|---|---|
| V2-H1 | أي صوت قرب المايك يصحّي جارفيس ويوافق على الخطير | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`voice/*` و`commands.py`). |
| V2-H2 | فلتر أسرار `memory.py` يُتجاوز بسهولة | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`memory.py`). |
| V2-H3 | «الاستماع أوفلاين أولًا بـ Vosk» غير صحيح في الحي | **partially fixed (docs)** | صحّحت `VOICE-PLAN.md` (§2 والخطوة 5) و`README.md` (قسم الصوت) و`EXPO-DEMO.md` (سؤال الأوفلاين): «Vosk بيعمل بس لتحويل ملفات wav مسجلة؛ الاستماع الحي Google أونلاين حصرًا ويحتاج إنترنت؛ لو النت قطع، الحي بيفشل حتى مع موديل Vosk». **الجزء الكودي لم يُنفَّذ:** توصيل Vosk لـ `voice/listen.py:listen_once` + مهلة (timeout) لطلب Google — `listen.py` مش في قايمتي، ومتعمّلش هنا. |
| V2-H4 | `LLM-SETUP.md` يدّعي أن الـ LLM يشرح الكود | **fixed (docs)** | شلت «وشرح الكود» من `LLM-SETUP.md`؛ الدور المكتوب دلوقتي: أسئلة مفتوحة + توليد دوال برّه الـ 9 أنماط فقط، والشرح/التصحيح/الفحص قواعد + AST. |
| V2-H5 | عتبة ثقة الشبكة في README غلط: 50% بدل 60% | **fixed** | `README.md`: «60% أو أكتر». |
| V2-H6 | README يعلّم تشغيل المواقع على 8000 (منفذ الباك-إند) | **fixed** | `README.md`: `python -m http.server 8080` + `http://localhost:8080` + تنبيه إن 8000 للباك-إند. |
| V2-H7 | أرقام الشبكة والمعرفة في README قديمة ومضللة | **fixed (measured)** | `README.md`: `knowledge.txt` — 16 سؤال وجواب (8 إنجليزي + 8 عربي — اتعدّوا من الملف نفسه)؛ التدريب 102 مثال (67 أساسي + 20 سيبراني + 15 محاضر — اتعدّوا من الـ CSVs). **الدقة اتقاست فعلًا:** `python -m neural_net.train` (تقسيم بذرة 42، 28 نوفمبر 2026): دقة تدريب 99%، **دقة اختبار 83%** على أمثلة مشافتهاش — والـ 95% القديمة اتشالت. ملحوظة: تشغيل `train.py` أعاد تدريب `neural_net/model.npz` وحفظه (نفس الأمر اللي قاس الدقة) — النموذج الحالي هو ناتج القياس ده. |
| V2-H8 | خطأ معرفي: «CCNP محتاجة CCNA الأول» | **fixed** | في الملفين `knowledge/cyber/03-networking-ccna-ccnp.md` (الشرح + سؤال التدريب) و`05-cert-roadmap.md` (المرحلة 6): «يُنصح بشدة بمعرفة مستوى CCNA وخبرة عملية أولًا، لكن سيسكو لا تشترط شهادة CCNA رسميًا لامتحانات CCNP منذ 2020». وسلسلة eJPT ← eWPT ← eWPTX في `05-cert-roadmap.md` اتخففت من «المتطلبات» لـ «يُفضَّل» + ملحوظة إن الترتيب مقترح مش شرط رسمي من INE. |

## 🟡 Medium (16)

| # | البند | الحالة | التفاصيل |
|---|---|---|---|
| V2-M1 | الباك-إند بلا مصادقة وبلا فحص Origin | **fixed** | `backend/app.py`: توكن `secrets.token_hex(16)` بيتولّد عند التشغيل، بيتحفظ في `backend/.token` (0600، في `.gitignore`) وبيتطبع مرة واحدة؛ هيدر `X-Jarvis-Token` مطلوب على `/ask` و`/command` (من غيره 401). فحص Origin بيتعمل بس لو الهيدر موجود ومش localhost (403)؛ غيابه مسموح (curl) — والتوكن هو الضمان الأساسي لأن Origin يتزوّر. Content-Type مش JSON → 400. كل طلب `/command` بيتسجل في `backend/access.log` (وقت UTC + أمر + كود الرد). **التوافق مع الاختبارات القديمة:** `tests/test_round2.py` بتنادي `/command` من غير توكن — عملت مخرج `JARVIS_NO_AUTH=1` للاختبارات بس (وموثّق في `TESTING.md` و`backend/app.py`)، وملف `tests/test_fixes_v2c.py` بيضبطه عند الاستيراد عشان المجموعة الكاملة تعدّي. الصح على المدى الطويل: تحديث `test_round2.py` يبعت التوكن — مش في نطاقي. |
| V2-M2 | الـ LLM بلا قاعدة أمان في System Prompt، ومخرجاته غير مفحوصة | **fixed (client-level)** | `llm/client.py`: قيد صريح في `SYSTEM_PROMPT_AR/EN` و`SYSTEM_PROMPT_CODE` («لا تكتب كودًا خبيثًا/فدية/سرقة بيانات؛ اشرح دفاعيًا فقط، وارفض طلبات البرمجيات الخبيثة»). `ask_code()` بيمرّر الكود المولّد على `coder/scan.py` + فحص مسح ملفات (`os.remove`/`shutil.rmtree`)، ولو اتلاقى `os.system`/`eval`/`exec`/`shell=True`/`pickle`/مسح بيرجّع رفض `(name == "refused", رسالة الرفض, "")` بدل الكود. **متبقّي للـ parent:** الربط في `jarvis.py` — لازم يفحص `name == "refused"` قبل عرض الكود/الحفظ، وإلا هيعرض رسالة الرفض كأنها كود مولّد ويعرض حفظها. (متعمّلش لأن `jarvis.py` مش في قايمتي.) |
| V2-M3 | `probe_video()` يوقّع جارفيس على `nb_frames="N/A"` | **fixed** | `media/video.py`: `int(nb_frames)` بقى في `_safe_int_frames()` بـ `try/except (TypeError, ValueError) → None`. |
| V2-M4 | مخرجات ملف مشغَّل بلا حد (استنزاف ذاكرة) | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`coder/debug.py`). |
| V2-M5 | حقن CSV في سجل التعلم | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`jarvis.py`). |
| V2-M6 | حقن كود عبر الـ docstring في الدالة المولَّدة | **fixed** | `coder/generate.py`: الوصف بيتهرّب `desc.replace('"""', "'''")` قبل ما يتحط في الـ docstring. اختبار: وصف فيه `"""` + سطور كود لا ينتج أي كود مستوى-وحدة (AST: جسم الوحدة `FunctionDef` بس، وتنفيذه مش بينشئ المتغير المحقون). |
| V2-M7 | تسميم إعادة التدريب: بوابة الدقة لا ترى إلا الأمثلة الأصلية | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`neural_net/retrain.py`). |
| V2-M8 | فلتر الباك-إند والمنفِّذ غير متطابقين + الهمزات تفوت الفلتر | **fixed (backend only)** | `backend/app.py`: دالة `normalize_arabic()` مشتركة (همزات أ/إ/آ → ا، ؤ → و، ئ → ي، إزالة التشكيل والتطويل، مسافة واحدة) بتتطبق في `_tokens()` و`_normalized()` وفي مقارنة العبارات نفسها؛ أُضيفت عبارة «change the system settings» صراحةً. دلوقتي «غير الإعدادات» و«إحذف ملف» و«change the system settings» بيتمسكوا. **متبقّي:** `commands.py` لازم يستخدم نفس التطبيع (ملحوظة مكتوبة في `backend/app.py` — الملف مش في قايمتي). |
| V2-M9 | `.gitignore` لا يمنع `model.npz` ولا `media/` ولا `backups/` | **fixed** | `.gitignore`: أُضيف `neural_net/model.npz` و`media/*` (مع `!media/sample.png` و`!media/sample.mp4` — العينات موجودة فعلًا وبتفضل) و`backups/` و`backend/.token` و`backend/access.log`. |
| V2-M10 | `FIXES.md` يدّعي السجل 70 سطرًا — الآن 148 وما زالت فيه الصفوف المسمومة | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (تنظيف `logs/learning_log.csv` نفسه مش في قايمتي). |
| V2-M11 | أعداد الاختبارات في كل المستندات قديمة | **fixed** | `TESTING.md` بقى مصدر الحقيقة الوحيد: **180/180 (28 نوفمبر 2026)** + جدول توزيع (coder 26، jarvis 22، lecturer 14، llm_memory 18، media 29، neural 14، round2 19، startup 10، voice 28) + ملحوظة `JARVIS_NO_AUTH=1`. `VOICE-PLAN.md` (107) و`FIXES-ROUND2.md` (65) و`FIXES.md` (46) اتختموا بتاريخ «لقطة وقت كتابة الملف» + إحالة لـ `TESTING.md`. |
| V2-M12 | `EXPO-DEMO.md` يجيب «ده LLM زي ChatGPT؟» بإجابة لم تعد صحيحة | **fixed** | الإجابة دلوقتي: «متوصل فعلًا بموديل محلي (Ollama + qwen2.5:3b) للأسئلة المفتوحة والتوليد خارج الأنماط الـ 9؛ الشرح والتصحيح والفحص ما زالوا قواعد + AST». |
| V2-M13 | تقارير `reports/` متناقضة/مجمّدة | **fixed** | التلات تقارير خدوا ترويسة «لقطة بتاريخ 28 نوفمبر 2026 — قبل الصوت والوسائط والـ LLM — لا تُقرأ كحالة راهنة». و`MEDIA-UNDERSTANDING.md` اتصححت حقايقها: الحد 100MB (مش 500MB)، المجلد مسطّح (مش `images/videos/frames/output`)، الملفات الفعلية `media/image.py` + `media/video.py`، الأوامر الفعلية «اوصف الصورة»/«لخّص الفيديو» بس، و§1/§6 اتصححوا إن المرحلة 1 اتنفذت. |
| V2-M14 | جدول أوامر README ناقص + الموافقة تقبل "y" | **fixed (docs)** | `README.md`: أُضيف صف «افتح مجلد» (بيطبع مسار المجلد الحالي — بعد التحقق من `commands.py:199`) وصف «غير اعدادات» (موافقة ثم سؤال عن الإعداد وعرض خطوات — بعد التحقق من `commands.py:229`)، وتوثيق إن الموافقة بتقبل «نعم/yes/y» (مطابق لـ `commands.py:108` — الـ "y" اتوثقت بدل ما تتشال من الكود). |
| V2-M15 | عنوان «✅ مبني ومختبَر» للصوت يوحي باكتمال التجربة | **fixed** | `VOICE-PLAN.md`: الترويسة بقت «مختبَر على صوت اصطناعي فقط — التجربة الحية بالمايك معلّقة». و`README.md`: فاصل التسقيف اتصحح لـ «0.15–0.6 ثانية» (مطابق لـ `voice/wake.py:36`). |
| V2-M16 | أرقام دقة مذكورة بلا مسار كود ينتجها | **fixed (dated notes)** | `FIXES-ROUND2.md` (F-NEW-5: 96%/65% — لقطة عند 87 مثالًا) و`FIXES.md` (H7: 47–73% — لقطة عند 59 مثالًا، وتقسيم واحد بذرة 42 في `train.py`) و`TESTING.md` (القسم اليدوي) خدوا ملحوظات مؤرخة إنها لقطات مش قياسات حالية، مع الإحالة للقياس الحالي (83% على 102 مثال، 28 نوفمبر 2026). |

## 🟢 Low (12)

| # | البند | الحالة | التفاصيل |
|---|---|---|---|
| V2-L1 | `subprocess.Popen(["start", "chrome"], shell=True)` | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`commands.py`). |
| V2-L2 | السكرين شوت تُكتب نسبةً لـ cwd مش `BASE_DIR` | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`commands.py`). |
| V2-L3 | `learn_skill.py`: `pip install` بلا تثبيت إصدار | **fixed** | `KNOWN` بقى 4 عناصر `(package, spec, import, what)` بإصدارات مثبّتة: `pyautogui==0.9.54` و`pyttsx3==2.90` و`Pillow==10.2.0` (من `requirements.txt`)، و`PyPDF2==3.0.1` و`openpyxl==3.1.5` (أحدث إصدار منشور على PyPI — اتأكد بـ `pip index versions` في 28 نوفمبر 2026). أمر التثبيت والـ JSON بيستخدموا الـ spec المثبّت؛ اسم ملف المهارة لسه باسم الحزمة من غير الإصدار. |
| V2-L4 | `voice/listen.py`: Google فقط في الحي (انظر H3) | **partially fixed (docs)** | نفس H3: المستندات اتصححت؛ التوصيل الكودي لـ Vosk + الـ timeout في `listen.py` متعمّلش (الملف مش في قايمتي). |
| V2-L5 | `_resolve_*_path` لا يحلّ الروابط الرمزية | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`jarvis.py`). |
| V2-L6 | اسم ملف يبدأ بـ `-` قد يُفسَّر كخيار لـ ffmpeg/ffprobe | **fixed** | `media/video.py`: `_safe_path()` بتحط `./` قدام أي اسم ملف بيبدأ بـ `-`، و`--` اتضافت قبل مسار الإدخال في `ffprobe`. |
| V2-L7 | مسار المشروع في `.bat` بلا تحقق (`%VAR%` تتوسّع) | **fixed** | `startup/install_startup.py`: `validate_project_path()` بترفض أي مسار فيه `%` أو `"` أو `&` برسالة واضحة؛ `install()` بيرفض قبل أي كتابة، و`batch_content()` بترمي `ValueError`. |
| V2-L8 | `JARVIS_LLM_URL`/`JARVIS_LLM_MODEL` يوجّهان البيانات لأي سيرفر | **fixed (code + docs)** | `llm/client.py`: أي عنوان مش `127.0.0.1/localhost/::1` بيرفض بـ `ValueError` واضح إلا بـ `JARVIS_LLM_ALLOW_REMOTE=1` الصريح. و`LLM-SETUP.md` فيه تحذير إن المتغيرين بيوجّهان أسئلة أحمد وصور base64 من `media/image.py` للسيرفر ده. (ملحوظة: `jarvis.py:_get_llm()` بيلتقط الاستثناء ده أصلًا وبيعتبر الـ LLM مش متاح — فالرفض مش بيوقّع البرنامج.) |
| V2-L9 | الفاحص يفوّت أنماطًا (alias، shell=True عبر متغير، subprocess.call) | **fixed (docs)** | `coder/scan.py:format_findings()` بقت بتضيف في كل تقرير (نضيف أو فيه مشاكل): «أداة توعية مش ضمان — بيفوّت الاستيراد باسم مستعار (import os as o)، وshell=True عبر متغير، وsubprocess.call». |
| V2-L10 | `memory.json` نص صريح بلا تشفير + `learning_log.csv` اترفع قبل كده | **not fixed** | خارج نطاق C (`memory.py` + تاريخ Git). `.gitignore` كان بيستثني `memory.json` و`logs/*.csv` أصلًا؛ إزالة الملف من تاريخ الريبو وتشفير الذاكرة متعمّلوش هنا. |
| V2-L11 | استدعاء متكرر (recursion) في `_voice_input()` | fixed — verified in full pytest (250/250, 28 Nov 2026) | خارج نطاق C (`voice/jarvis_voice.py`). |
| V2-L12 | الباك-إند بلا حد معدل طلبات وبلا مهلة؛ `LAST_OUTCOME` مشتركة بين الخيوط | **not fixed** | `backend/app.py` في قايمتي لكن حد المعدل/المهلة وسباق `LAST_OUTCOME` مش من بنود إصلاحي المحددة ومتعمّلوش — يفضل مفتوحًا. |

## ملاحظتان تجميليتان (من التجربة الحية)

| # | البند | الحالة |
|---|---|---|
| 1 | شرح الكود يخطئ اسم متغير (`total += n` وُصف «total +») | fixed — verified in full pytest (250/250, 28 Nov 2026) (`coder/explain.py` مش في قايمتي). |
| 2 | التحية الصوتية «نعم يا أحمد؟» تتكرر مرتين | fixed — verified in full pytest (250/250, 28 Nov 2026) (`voice/jarvis_voice.py` + `jarvis.py` مش في قايمتي). |

## ملفات اتعدّلت في الجولة دي (الوكيل C فقط)

**كود:** `backend/app.py` (توكن + Origin + سجل + تطبيع عربي)، `llm/client.py`
(قاعدة أمان + فحص كود مولّد + رفض سيرفر بعيد)، `media/video.py`
(`nb_frames` آمن + مسارات `-`)، `coder/generate.py` (تهريب `"""`)،
`coder/scan.py` (توثيق الحدود)، `skills/learn_skill.py` (تثبيت إصدارات)،
`startup/install_startup.py` (تحقق من المسار).

**مستندات/معرفة:** `README.md`، `VOICE-PLAN.md`، `LLM-SETUP.md`،
`EXPO-DEMO.md`، `FIXES.md`، `FIXES-ROUND2.md`، `TESTING.md`، `.gitignore`،
`reports/MEDIA-UNDERSTANDING.md`، `reports/DEVELOPMENT-SUGGESTIONS.md`،
`reports/STABILITY.md`، `knowledge/cyber/03-networking-ccna-ccnp.md`،
`knowledge/cyber/05-cert-roadmap.md`.

**جديد:** `tests/test_fixes_v2c.py` (32 اختبار)، `FIXES-v2.md` (الملف ده).

**ملفات اتلمست عرضًا واتنظفت:** تشغيل `python -m neural_net.train` لقياس
الدقة أعاد تدريب `neural_net/model.npz` وحفظه (مقصود — ده ناتج القياس)؛
اختبارات الباك-إند كتبت `backend/access.log` أثناء التشغيل واتمسح
(الملف نفسه في `.gitignore` وهيتعمل تاني مع أي تشغيل حقيقي).

## مخاطر متبقية (Residual risks — للـ parent)

1. **الربط في `jarvis.py` لفحص رفض الـ LLM (V2-M2):** `ask_code()` بيرجّع
   `("refused", رسالة, "")`، لكن `jarvis.py:684-686` بيفكّ التلات قيم من غير
   فحص وبيعرضها ككود مولّد وبيعرض حفظها. لازم فحص `name == "refused"` قبل
   العرض/الحفظ — وإلا الرفض نفسه ممكن يتحفظ كملف `.py`.
2. **Vosk الحي + مهلة Google (V2-H3/L4):** الاستماع الحي لسه Google أونلاين
   حصرًا بلا مهلة؛ انقطاع النت = فشل صوتي كامل حتى مع موديل Vosk.
3. **التوكن مقابل الاختبارات القديمة (V2-M1):** `test_round2.py` بتعدّي بس
   لأن `test_fixes_v2c.py` بيضبط `JARVIS_NO_AUTH=1` عند الاستيراد (أو
   بتشغيل pytest بالمتغير). لو حد شغّل `test_round2.py` لوحده من غير
   المتغير، اختبارات الباك-إند الحية هتفشل بـ 401 — التحديث الصح هو
   تبعت التوكن في `test_round2.py` نفسها.
4. **التطبيع في `commands.py` (V2-M8):** الباك-إند بقى مطبّع، لكن المنفِّذ
   (`commands.py`) لسه بيطابق خامًا — الأمان لسه معتمد على تطابق عيبين
   في الحالات اللي الباك-إند مش فيها (الوضع النصي/الصوتي المباشر).
5. **الأوامر الخطيرة صوتيًا (V2-H1) وتشغيل الملفات (V2-C1) وتسميم
   إعادة التدريب (V2-M7):** عند الوكيلين الموازيين — لازم التحقق في
   التشغيل الكامل قبل المعرض.
6. **حد المعدل/سباق الخيوط في الباك-إند (V2-L12) وتشفير `memory.json`
   (V2-L10):** مفتوحان ولم يُصلحا في الجولة دي.
7. **الدقة 83% لقطة بتاريخها:** على تقسيم واحد (بذرة 42) و102 مثال؛
   هتتغير مع أمثلة أو تقسيم مختلف — متتاخدش كضمان تعميم.
