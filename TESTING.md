# تقرير الاختبارات — جارفيس v1

## إزاي تشغّلها
من مجلد `jarvis-v1`:
```
pip install pytest numpy
python -m pytest tests/ -v
```

## النتيجة (آخر تشغيل: 28 نوفمبر 2026، على بيئة الاختبار هنا — Linux + Python 3.12)
**19 اختبار — 19 ناجح، 0 فاشل.**

### tests/test_jarvis.py — 11 اختبار، كلهم ناجحين
| الاختبار | بيأكد إيه |
|---|---|
| test_knowledge_has_15_pairs | ملف المعرفة فيه 15 سؤال وجواب بالظبط |
| test_find_answer_arabic_and_english | الإجابة شغالة بالعربي والإنجليزي، والغريب بيرجع "مش عارف" |
| test_bilingual_detection | كشف اللغة + كلمة الصحيان جارفيس/jarvis |
| test_safe_command_time_runs_immediately | الأمر الآمن (الساعة) بيتنفذ من غير أي سؤال موافقة |
| test_dangerous_command_refused_without_yes | أمر المسح مع "لا" — الملف بيفضل موجود |
| test_dangerous_command_runs_only_with_yes | نفس الأمر مع "نعم" — بس ساعتها بيتمسح |
| test_dangerous_command_never_deletes_protected_files | حتى مع "نعم"، ملف jarvis.py مرفوض مسحه |
| test_webdev_creates_site | موقع جديد فيه index.html + style.css + script.js، والاسم الغلط بيترفض |
| test_main_loop_wake_arabic_english_safe_dangerous_and_exit | جلسة كاملة: صحيان، عربي، إنجليزي، أمر آمن، أمر خطير مرفوض، موقع، خروج |
| test_backend_health_and_ask | الباك-إند: /health بيرجع ok، و/ask بيجاوب من knowledge.txt |
| test_backend_rejects_dangerous_commands | الباك-إند بيرفض أمر المسح بـ 403، و/sites شغال |

### tests/test_neural_net.py — 8 اختبارات، كلهم ناجحين
| الاختبار | بيأكد إيه |
|---|---|
| test_training_runs_and_saves_model | التدريب بيشتغل وبيحفظ model.npz، دقة التدريب 95% (على 43 مثال) |
| test_prediction_works_on_paraphrases | "شغل يوتيوب" → open_youtube، والكلام الغريب → مفيش تخمين |
| test_prediction_without_model_returns_none | من غير نموذج مدرّب، التنبؤ بيرجع None مش بيخمن |
| test_vocab_and_vector | القاموس والمتجهات مظبوطين |
| test_retrain_from_log_works | إعادة التدريب من سجل فيه تصحيح بتشتغل، والتصحيح بيتاخد |
| test_retrain_with_empty_log_still_trains | السجل الفاضي مش بيوقّع إعادة التدريب — بيدرّب من الأمثلة الأصلية |
| test_jarvis_logs_every_command | كل أمر بيتسجل في learning_log.csv بنجاحه |
| test_jarvis_uses_neural_net_for_paraphrase | جارفيس بيفهم "شغل يوتيوب" عن طريق الشبكة وبيطبع "الشبكة فهمت قصدك" |

## اللي اتجرّب يدويًا كمان (من غير pytest)
- `python -m neural_net.train` — درّب على 43 مثال، دقة 95%، وحفظ `neural_net/model.npz`.
- تنبؤات يدوية: "شغل يوتيوب" → open_youtube (90%)، "الساعة كام" → tell_time (71%)، "كلام غريب تماما ززز" → مفيش تخمين.
- جلسة `jarvis.py` بإدخال جاهز (piped): صحيان، عربي، إنجليزي، أمر آمن، أمر خطير مع "لا" (الملف فضل موجود)، موقع جديد، خروج — كلها اشتغلت.

## اللي لسه محتاج جهاز أحمد نفسه (متجرّبش هنا ومش مدّعي إنه شغال)
- **الصوت والتسقيف (clap):** محتاجين المايك على جهاز أحمد (سماعة HP H100) — النسخة دي بالكتابة.
- **فتح كروم/يوتيوب فعليًا على ويندوز:** الكود بيطلب الفتح وبيبلّغ، بس التأكيد البصري لازم على جهازه.
- **Run as administrator:** لازم أحمد يشغّل التيرمينال كأدمن بنفسه لما يحتاج مهمة أدمن.
- **تثبيت مكتبات على ويندوز:** `pip install numpy pytest pyautogui` على جهازه لسه متعملش.
