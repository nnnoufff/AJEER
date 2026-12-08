# نشر AJEER من الماك (خطوة بخطوة) + التأكد من سيناريو الديمو

نفس خطوات `DEPLOY.md` لكن بأوامر الماك (bash)، مع تحميل بياناتك (الشركات، الصور، الخصائص الثلاث) والتحقق في الآخر.
الشكل: الواجهة على Vercel ← الـ gateway على Hugging Face Space ← قاعدة Neon.

## قبل ما تبدين: وش لازم يكون عندك

| الشيء | من وين |
|---|---|
| حساب Hugging Face + حساب Neon + حساب Vercel | تسوينهم أنتِ (مجاني) |
| `damage-seg.pt` (موديل الأضرار) | عند صاحبة الـ vision، في `data/models/` |
| مجلد `policy_index` (فيه `chroma/` و`clauses/` و`terms/`) | عند صاحبة الـ policy |
| صور السيارات | `data/local/catalog_src/frontend/src/assets/cars` أو المجلد اللي حملتي منه قبل |

> الموديل والفهرس يعتمدون على زميلاتك. ما تأثر على خصائصك الثلاث، لكن بدونهم فحص الأضرار وأسئلة اللوائح ما تشتغل في النسخة المنشورة.

## ١. جهزي الكود

```bash
cd ~/Desktop/AJEER
git checkout jana && git pull origin jana
git add backend/gateway/scripts/stage_features.py backend/gateway/scripts/demo_check.py deploy/hf/DEPLOY_MAC.md
git commit -m "Demo data script, demo check script, Mac deploy guide"
git push origin jana
```

## ٢. Neon (القاعدة)

1. في neon.tech أنشئي Project، وانسخي الـ connection string (يبدأ بـ `postgresql://` وينتهي بـ `?sslmode=require`).
2. احفظيه في متغير (في نفس نافذة التيرمنل لين تخلصين):

```bash
export NEON='postgresql://...انسخيه هنا...?sslmode=require'
```

## ٣. Hugging Face

```bash
python3 -m pip install -U huggingface_hub
hf auth login          # ألصقي token بصلاحية write من Settings → Access Tokens
```

جهزي مجلدين خارج المشروع:

```bash
python3 deploy/hf/make_space.py ../ajeer-space --assets ../ajeer-assets --model data/models/damage-seg.pt --index PATH/TO/policy_index
```

(غيري `PATH/TO/policy_index` لمكان الفهرس عندك.)

ارفعي الأصول لمستودع **خاص**، ثم الكود للـ Space:

```bash
hf repo create ajeer-assets --private
hf upload USER/ajeer-assets ../ajeer-assets . --private
hf repo create ajeer-api --repo-type space --space_sdk docker
hf upload USER/ajeer-api ../ajeer-space . --repo-type space
```

(`USER` = اسم مستخدمك في Hugging Face.)

في صفحة الـ Space → Settings → Variables and secrets أضيفي **Secrets**:

| الاسم | القيمة |
|---|---|
| `DATABASE_URL` | نص Neon |
| `JWT_SECRET` | نص عشوائي طويل (`openssl rand -hex 32`) |
| `SEED_OFFICE_PASSWORD` | كلمة سر دخول المكاتب الأربعة (اختاريها وتذكريها) |
| `HF_TOKEN` | token بصلاحية read |
| `AJEER_ASSETS_REPO` | `USER/ajeer-assets` |
| `LLM_API_KEY` | مفتاح OpenAI (اختياري، لـ Ask AJEER) |

البناء أول مرة ١٠–٢٠ دقيقة. تأكدي أن هذا يرجع `{"service":"gateway","mock":false}`:

```bash
curl https://USER-ajeer-api.hf.space/health
```

## ٤. حمّلي بياناتك في Neon (مرة وحدة)

الـ Space يزرع الشركات الأربع والـ ٣٥ سيارة تلقائيًا لكن بدون صور وبدون بيانات الخصائص الثلاث.
**الترتيب مهم:** الأول الصور (يمسح كل شيء ويعيد الزرع)، بعدها بيانات الخصائص.

```bash
cd ~/Desktop/AJEER/backend/gateway
export MOCK=false PHOTO_DB_COPY=true DATABASE_URL="$NEON" PHOTO_DIR=/tmp/ajeer-photos SEED_OFFICE_PASSWORD='نفس كلمة الـ Space'
python3 -m pip install -e ../../contracts -r requirements.txt
python3 scripts/load_catalog.py --photos ../../data/local/catalog_src/frontend/src/assets/cars          # يطبع فقط ما بيسويه
python3 scripts/load_catalog.py --apply --photos ../../data/local/catalog_src/frontend/src/assets/cars  # ينفذ (يمسح القاعدة أولًا)
python3 scripts/stage_features.py                                                                        # بيانات السمعة والتأمين والصيانة
```

> `--apply` يمسح القاعدة كلها. لا تشغلينه على Neon بعدما يتسجل فيه عملاء حقيقيين.

## ٥. Vercel (الواجهة)

استوردي المستودع، **Root Directory = `frontend`**، وفي Environment Variables:

```
VITE_DEMO=false
VITE_MOCK=false
VITE_AGENT_LIVE=true
VITE_GATEWAY_URL=https://USER-ajeer-api.hf.space
```

ثم Deploy. الفرع اللي ينشر منه Vercel هو `jana` (أو ادمجيه في `main` أولًا).

## ٦. تحققي من السيناريو

افتحي الـ Space أول (ينام لو ما أحد زاره؛ أول طلب ينتظر دقائق)، بعدين:

```bash
cd ~/Desktop/AJEER/backend/gateway
python3 scripts/demo_check.py --url https://USER-ajeer-api.hf.space --office-password 'كلمة سر المكاتب'
```

لازم يطلع `ALL STEPS PASSED`. السكربت للقراءة فقط، ما يغير شيء.

## سيناريو الديمو (٥ دقائق)

الدخول كمكتب **شركة 76**: جوال `0500011000` + كلمة سر المكاتب. عميل: `0559876543` / `ajeer123`.

1. **الحجوزات.** ثلاث طلبات: فهد (كولينان)، ريم (G63)، خالد. تحت كل اسم شارة سمعة، وبجانب المبلغ التأمين المقترح.
   - فهد **موثوق** (١٠ إيجارات بدون مشاكل): تأمين مقترح ٢٬١٠٠ (خصم ٣٠٪).
   - ريم **عميل جديد**: ٣٬٠٠٠ (المبلغ القياسي، ما عندها تاريخ).
   - خالد **يحتاج انتباه** (تأخر في ٣ من ٥): ٢٬٢٥٠ (زيادة ٥٠٪).
   - المكتب هو اللي يقرر المبلغ؛ النظام يقترح فقط.
2. **الصيانة.** الكولينان **حرجة**: باقي ~٦٠٠ كم (~٤ أيام) على الزيت، وعليها **تعارض** مع حجز فهد. هنا القرار: يغيرون الزيت قبل التسليم، أو يقترحون سيارة بديلة. Wraith وG63 "قريبًا". السيارات بدون سجل صيانة تظهر "غير معروف" بدل تخمين.
3. **العميل.** دخول فهد، يشوف طلبه، ويبحث عن سيارة بتواريخ.
4. **سؤال التحقق (الفحص الذاتي).** الجواب الجاهز: العميل يصور بنفسه عند الاستلام والتسليم بكاميرا التطبيق فقط (بدون رفع من المعرض) ومعه مؤقت؛ الصور تنقارن بنموذج الأضرار. نقطة الضعف: الفحص يعتمد على العميل. الحل المستقبلي: ستاند/نقطة فحص ثابتة.

## ما اختبرته بنفسي وما لا

- ✅ الاختبارات: gateway ٢١٧، decision ٣٤، contracts ٣٢ نجحت على `jana`.
- ✅ بناء الواجهة بوضعين (ديمو، وAPI مع `VITE_DEMO=false`) نجح.
- ✅ `make_space.py` يطلع ١٠٩ ملفات بدون `.env` ولا بيانات.
- ✅ `demo_check.py` على gateway حقيقي مع decision وpolicy: كل الخطوات نجحت ما عدا الصور (لأن الصور على جهازك مو عندي).
- ❌ **بناء صورة Docker نفسها وتشغيل Postgres/Neon ما قدرت أجربهم**. أول بناء على Hugging Face هو الاختبار الحقيقي؛ لو فشل ارسلي السجل (Build logs).
