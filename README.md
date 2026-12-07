# AJEER

A car rental marketplace with camera-based inspection. Renters find a car across several rental offices by
search or by talking to "Ask AJEER" (text or voice) with a budget. They photograph the car at pickup and return,
the system tells new damage from old, the office reviews it in its dashboard, and the return report shows every
amount with the clause it comes from.

> **Sample data.** Every office, number, clause and fixture in this repo is an example. The office names are fictional.
> Violation numbers and SAR fines mentioned in the pitch come from a news report of the regulation amendment, not the
> official text: present them as unverified. "TGA mandates digital technical-condition documentation" is an
> unverified assumption for the pitch. Tajeer and the payment provider are mocked: real Tajeer access needs a
> commercial registration and a TGA licence (roadmap).

<div dir="rtl">

## الفريق: مين يسوي وش في النظام

| العضو | المجال | دوره في النظام | وش يدخل له | وش يطلع منه | مين يستخدم شغله |
|---|---|---|---|---|---|
| **سليمان** | الكاميرا والفحص (Vision) | يحوّل صور السيارة إلى قائمة أضرار، ويقارن صور الاستلام بصور الإرجاع ويحدد وش الجديد. يبني صفحتي التصوير الموجَّه للعميل. | 8 صور عند الاستلام و8 عند الإرجاع، بنفس الزوايا | لكل ضرر: مكانه ونوعه وشدته، وهل هو جديد أو سابق، ونسبة الثقة | نوف: تقرير الإرجاع وشاشة مراجعة المكتب. الإيجنت: صورة الخدش أثناء الإيجار |
| **رغد** | العقد والبوليصة (Policy) | تقرأ بوليصة كل مكتب وتستخرج بنودها، وتجاوب على أي سؤال من البوليصة مع رقم البند. | ملف البوليصة من المكتب (PDF) | البنود: نوع التأمين، ونسبة التحمّل، والرسوم، والاستثناءات. وإجابة على كل سؤال مع البند | حسن: القواعد والرسوم والبحث. الإيجنت. صفحة السيارة |
| **حسن** | القرار والبحث (Decision) | مسؤول عن أي شي فيه رقم أو قرار: مين يتحمّل الضرر وحدّه الأقصى من العقد، والرسوم، والبحث عن السيارات بالميزانية. يبني صفحة البحث وصفحة تقرير الإرجاع. | الضرر وبنود المكتب وتكلفة الإصلاح اللي دخّلها المكتب. السيارات والحجوزات وفلاتر البحث | قرار لكل ضرر مع البند، والرسوم، وعروض مرتبة من الأرخص | نوف: تقرير الإرجاع والبحث والإيجنت |
| **نوف** | المنصة والإيجنت (Platform + Agent) | تربط أجزاء النظام ببعض: الحسابات (عميل ومكتب)، والحجوزات وحالاتها، والدفع وتأجير (وهميين)، وداشبورد المكتب، و"اسأل أجير" بالصوت والكتابة. | طلبات الواجهات | كل الـ API اللي تستخدمه الصفحات | الكل |

**قواعد ثابتة:**
- أجير **ما يقدّر تكلفة الإصلاح**. المكتب يدخلها من فاتورة الورشة، والعقد يحدد أقصى مبلغ يدفعه العميل.
- الذكاء الاصطناعي **ما يقرر الفلوس**. القواعد هي اللي تحسب (حسن)، وكل رقم معه البند حقه.
- الإيجنت **ما يحجز بنفسه**. يقترح سيارة ويجهّز الحجز، والعميل هو اللي يضغط تأكيد.
- **حذفنا** نجم وتقدير والحوادث من نطاق المشروع.

## تقسيم المهام

الأولوية **عالية** تعني إن المهمة لازم تكون جاهزة قبل زيارات المكاتب. كل الصفحات تشتغل الحين على بيانات وهمية، فما أحد ينتظر أحد.

| # | المهمة | المسؤول | المكان | الأولوية |
|---|---|---|---|---|
| 1 | كشف الأضرار من الصورة | سليمان | `backend/vision/app/core/detect.py` | عالية |
| 2 | مقارنة الاستلام بالإرجاع لكل زاوية (جديد أو سابق) | سليمان | `backend/vision/app/core/compare.py` | عالية |
| 3 | تصوير الاستلام الموجَّه (إطار لكل زاوية من الـ 8) وتقرير الاستلام وموافقة العميل | سليمان | `frontend/src/inspection/PickupCapture.jsx` | عالية |
| 4 | تصوير الإرجاع بنفس الزوايا، وصورة العداد والوقود | سليمان | `frontend/src/inspection/ReturnCompare.jsx` | عالية |
| 5 | الاتفاق على حد الثقة لـ "يحتاج تأكيد" | سليمان + نوف | `backend/gateway/app/lifecycle.py` | متوسطة |
| 6 | طلب إعادة التصوير إذا الصورة مو واضحة | سليمان | `inspection/` و`vision/` | لاحقاً |
| 7 | قراءة البوليصة واستخراج البنود | رغد | `backend/policy/app/core/ocr.py`, `extract.py` | ✅ جاهز |
| 8 | الإجابة من البوليصة مع رقم البند | رغد | `backend/policy/app/core/rag.py` | ✅ جاهز |
| 9 | بوليصة وهمية لكل مكتب (3 مكاتب) | رغد | `contracts/fixtures/policy/terms/` | ✅ جاهز |
| 10 | صفحة رفع البوليصة من حساب المكتب، وصفحة عرض البنود | رغد | `frontend/src/policy/` | الواجهة جاهزة بوضع العرض، الربط بالخدمة باقي |
| 10أ | المستندات الناقصة وتحسين البحث (القسم تحت) | رغد + الفريق | `backend/policy/` و`data/raw/policy/` | عالية |
| 11 | أرشيف مستندات كل حجز (العقد، الاستلام، الإرجاع، الإيصال) | رغد + نوف | اقتراح في الـ contracts | لاحقاً |
| 12 | القواعد الخمس: مين يتحمّل، والحد الأقصى من العقد | حسن | `backend/decision/app/core/rules.py` | عالية |
| 13 | الرسوم: التمديد، والتأخير، والإرجاع المبكر، والوقود، والكيلومترات | حسن | `backend/decision/app/core/fees.py` | متوسطة |
| 14 | البحث: التوفر حسب التواريخ، والميزانية، والبدائل | حسن | `backend/decision/app/core/search.py` | عالية |
| 15 | صفحة البحث والمقارنة بين المكاتب، وصفحة تفاصيل السيارة | حسن | `frontend/src/search/` | عالية |
| 16 | صفحة تقرير الإرجاع: دفع أو اعتراض | حسن | `frontend/src/settlement/Settlement.jsx` | متوسطة |
| 17 | التسجيل والدخول بدورين (عميل ومكتب) | نوف | `backend/gateway/app/auth.py`, `frontend/src/app/Login.jsx`, `Signup.jsx` | عالية |
| 18 | داشبورد المكتب والأسطول والحجوزات (قبول ورفض) | نوف | `frontend/src/app/office/` | عالية |
| 19 | شاشة مراجعة الأضرار: تأكيد أو رفض، وتكلفة الإصلاح، والاعتماد | نوف | `frontend/src/app/office/DamageReview.jsx` | عالية |
| 20 | اسأل أجير: البحث بالميزانية، والحجز بالكلام، والصوت | نوف | `backend/gateway/app/agent/`, `frontend/src/chat/` | أسئلة السياسة جاهزة (GPT + البوليصة). البحث والحجز ينتظرون قاعدة البيانات |
| 21 | قاعدة البيانات، والصور المقفلة، وبناء تقرير الإرجاع | نوف | `backend/gateway/app/db.py`, `storage.py`, `reports.py` | عالية |
| 22 | الحجز والدفع (وهمي)، وعقد تأجير (وهمي)، وحجوزاتي | نوف | `payments.py`, `integrations/`, `frontend/src/app/renter/` | متوسطة |
| 23 | تذكير قبل نهاية العقد، وطلب التمديد | نوف + حسن | gateway و decision | لاحقاً |

### البوليصة (رغد): وش خلص ووش باقي

**خلص:** خدمة البوليصة تشتغل كاملة:
- تقرأ الوثيقة: PDF ونص وصور ممسوحة، بالعربي والإنجليزي.
- تستخرج الشروط، وتقسّم البنود، وتبحث بحث هجين (كلمات ومعنى).
- تجاوب مع رقم البند والصفحة، وإذا ما لقت بند واضح تحوّل للموظف.

"اسأل أجير" مربوط فيها عن طريق الـ gateway.

تقييم رغد على المستندات الحقيقية (50 سؤال، `backend/policy/docs/REAL_DOCUMENTS.md`):
- البند الصح ضمن أول 5 نتائج: 90٪.
- تحويل الأسئلة اللي ما لها جواب: 94٪.
- أول بند يُستشهد فيه صحيح: 58٪ بس، وهذا اللي لازم يتحسن.

**باقي: المستندات.** أغلب اللي ناقص مستندات، مو كود. كلها تنحط في `data/raw/policy/`، وما تنرفع على GitHub.

| # | المستند | ليش نحتاجه | الحالة |
|---|---|---|---|
| 1 | سياسات المكاتب الشريكة الحقيقية مع موافقتها المكتوبة | أغلب أسئلة المستأجر عن مكتب معيّن | ناقص: الحين وثيقة تجريبية بس |
| 2 | نموذج عقد تجير الموحّد | العقد اللي يوقّعه المستأجر فعلاً | ناقص |
| 3 | المصدر الرسمي لجداول مخالفات هيئة النقل | الغرامات الحالية غير موثّقة | ناقص |
| 4 | وثيقة التأمين الفعلية لكل مكتب (من شركة التأمين) | الاستثناءات والتحمّل بالتفصيل | ناقص |
| 5 | قائمة رسوم كل مكتب (بنزين، كيلومترات، سائق إضافي، كرسي أطفال، توصيل) | من أكثر الأسئلة، وغالباً مو في الشروط العامة | ناقص |
| 6 | الأسئلة الشائعة من زيارات المكاتب | أسئلة تقييم حقيقية | ناقص |
| 7 | اللائحتان التنفيذيتان (هيئة النقل) وقواعد ساما للتأمين | أسئلة النظام | موجودة عند رغد، تحتاج تحويل لنص وربط بالإيجنت كنطاقات |
| 8 | مستندات كل إيجار (العقد، الاستلام، الإرجاع، المخالصة) | "وش قال عقدي؟" | اقتراح رغد: `backend/policy/docs/RENTAL_DOCUMENTS_PROPOSAL.md` |

**باقي في البحث:**
- أسئلة اللهجة غير المباشرة. أمثلة: "وأنا الغلطان كم بدفع"، و"برا المملكة"، و"عقد إلكتروني".
- رقم البند الفرعي في الوثائق الممسوحة.
- معايرة حدود الثقة على المستندات الحقيقية.

</div>

Guides per member: [Sulaiman](docs/team/MEMBER_1_VISION.md) · [Raghad](docs/team/MEMBER_2_POLICY.md) · [Hassan](docs/team/MEMBER_3_DECISION.md) · [Nouf](docs/team/MEMBER_4_PLATFORM.md) · Rules for everyone: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)

---

## Contents
1. [System design](#system-design)
2. [Journey and who calls what](#journey-and-who-calls-what)
3. [Statuses](#statuses)
4. [Scope](#scope)
5. [Services and endpoints](#services-and-endpoints)
6. [Frontend](#frontend)
7. [Structure](#structure)
8. [Run locally](#run-locally)
9. [Rules](#rules)

---

## System design

### Architecture

Two portals share one frontend: **renter** and **office**. The gateway is the only backend the pages need.
It calls the three AI services and owns the external integrations (Tajeer, payment provider), both **mocked**.

```mermaid
flowchart LR
    subgraph Client["Frontend · React + Vite (MSW mocks)"]
        R["Renter portal<br/>search · book · pay · pickup · return · report · Ask AJEER (text/voice)"]
        O["Office portal<br/>dashboard · fleet · bookings · damage review · policy"]
    end

    subgraph GW["Gateway · Nouf · :8000"]
        API["REST API<br/>accounts · cars · rentals · photos · reports · payments · chat"]
        AG["Ask AJEER agent<br/>LLM + tools"]
        LC["lifecycle.py<br/>status rules"]
        ST["storage.py<br/>sha256 · write-once · audit"]
        INT["integrations/<br/>tajeer · payment (mocked)"]
    end

    V["Vision · Sulaiman · :8001<br/>/inspect · /compare"]
    P["Policy · Raghad · :8002<br/>/policies · /terms · /search"]
    D["Decision · Hassan · :8003<br/>/decide · /fees · /search"]
    DB[("PostgreSQL<br/>companies · users · cars · rentals<br/>photos · reports · payments · audit_log")]
    FS[("/data volume<br/>photos")]

    R --> API
    O --> API
    O -->|"upload policy"| P
    API --> AG
    API --> LC
    API --> ST
    API --> INT
    AG --> V
    AG --> P
    AG --> D
    API --> V
    API --> P
    API --> D
    ST --> FS
    V --> FS
    API --> DB
```

### From search to closed rental

```mermaid
sequenceDiagram
    autonumber
    actor Renter
    actor Office
    participant GW as Gateway
    participant D as Decision
    participant PAY as Payment (mock)
    participant TJ as Tajeer (mock)
    participant V as Vision

    Renter->>GW: search (form or Ask AJEER, budget + dates)
    GW->>D: /search (cars, bookings, each office's terms)
    D-->>GW: offers, cheapest first (or alternatives)
    Renter->>GW: POST /rentals (confirm)
    Note over GW: rental = requested
    Renter->>GW: POST /payments (booking)
    GW->>PAY: charge
    Office->>GW: accept (or reject = refund)
    GW->>TJ: create_contract
    Note over GW: rental = contracted
    Renter->>GW: 8 guided pickup photos
    GW->>V: /inspect (pre-existing damage)
    Renter->>GW: acknowledge pickup report
    Note over GW: rental = active
    Renter->>GW: 8 return photos + odometer + fuel
    Office->>GW: POST /receive ("استلمت السيارة")
    GW->>V: /compare (pickup vs return)
    GW->>D: /fees (late, fuel, km)
    Note over GW: rental = returned · report = awaiting_office_review
    Office->>GW: review each damage + repair cost from invoice
    GW->>D: /decide (who pays, capped by the contract)
    Office->>GW: approve
    Note over GW: report = awaiting_renter (closed if total is 0)
    Renter->>GW: pay (or dispute)
    GW->>PAY: charge
    GW->>TJ: close_contract
    Note over GW: report = closed · rental = closed · car = available or maintenance
```

### Return and the return report

```mermaid
flowchart TD
    A["Renter: 8 return photos<br/>same views as pickup"] --> B["Renter: odometer + fuel photo and readings"]
    B --> C["Office: استلمت السيارة<br/>received_at recorded"]
    C --> D["Vision /compare per view"]
    D --> E{"damage"}
    E -- "seen at pickup" --> F["pre_existing · never charged"]
    E -- "new, confidence ≥ threshold" --> G["new"]
    E -- "new, low confidence" --> H["needs_confirmation · never charged until confirmed"]
    G --> R["Office review: confirm or reject<br/>enters repair cost from invoice"]
    H --> R
    R --> I["Decision /decide<br/>renter pays min(cost, contract cap)"]
    C --> J["Decision /fees<br/>late return · fuel · extra km"]
    I --> K["Return report: every amount + clause"]
    J --> K
    K --> L{"Renter"}
    L -- pays --> M["closed · Tajeer closed"]
    L -- disputes --> N["disputed · office handles it"]
```

Tampered photos (hash mismatch) are logged and never charged.

### Ask AJEER

```mermaid
flowchart TD
    Q["Text, or voice turned into text in the browser"] --> C{"context"}
    C -- "no rental" --> M["Marketplace: all offices"]
    C -- "rental_id" --> RC["The rental + its office's policy"]
    M --> T1["search_cars → Decision /search"]
    M --> T2["search_policy → Policy /search"]
    RC --> T2
    RC --> T3["inspect_damage → Vision /inspect<br/>(scratch photo, information only)"]
    RC --> T4["decide_liability / calc_fees → Decision"]
    T1 --> BD["offers + booking draft"]
    BD --> CF["Renter presses confirm → checkout<br/>(the agent never books)"]
    T2 & T3 & T4 --> A["Answer + cited clause"]
    A --> N{"clause found?"}
    N -- no --> H["needs_staff = true"]
```

Agent rules (`backend/gateway/app/agent/agent.py`): every policy answer cites a clause or sets `needs_staff`;
the LLM never computes money or decides liability; the agent never books and never opens a report;
AJEER never estimates repair costs (a scratch photo gets the contract cap and the clause).

**Built today:** the policy tools (`search_policy`, `get_policy_terms`, `search_regulations`, `handoff_to_staff`)
run on the OpenAI API (`LLM_API_KEY`, `LLM_MODEL` in `.env`; the policy service itself uses no LLM).
- **The model never picks the office.** The `company_id` comes from the page the user is on.
- **Code-side checks on every answer:**
  - Numbers must come from the tools or from the question, so no computed totals.
  - A stated policy value needs a clause.
  - Every real office question is checked against a policy search.
  - TGA answers show the table text as written, marked unverified.
- **No key, or the API fails:** the agent quotes the clause or hands over to staff.
- **Try it in the UI:** set `VITE_AGENT_LIVE=true` and `VITE_GATEWAY_URL=/gw` in `frontend/.env.local`.
- **Waits for the database:** `search_cars`, `prepare_booking`, the rental context, and the office assistant's
  operational questions.

---

## Journey and who calls what

| # | Step | Page (owner) | Calls | Status after |
|---|---|---|---|---|
| 0 | Sign up / log in | `app/Signup`, `app/Login` (Nouf) | `POST /auth/signup`, `POST /auth/login` (role renter or office) | — |
| 1 | Search | `search/CarSearch` (Hassan), `chat/AskAjeer` (Nouf) | `GET /cars/search` → decision `/search` · `POST /chat` | — |
| 2 | Car details | `search/CarDetails` (Hassan) | `GET /terms/{company_id}` (policy) | — |
| 3 | Book and pay | `app/renter/Checkout` (Nouf) | `POST /rentals` · `POST /payments` (booking) | rental `requested` |
| 4 | Office accepts | `app/office/Bookings` (Nouf) | `POST /rentals/{id}/accept` → Tajeer `create_contract` (or `/reject` → refund) | `contracted` (or `rejected`) |
| 5 | Pickup | `inspection/PickupCapture` (Sulaiman) | `POST /rentals/{id}/photos` (stage `pickup`) · vision `/inspect` · `POST /rentals/{id}/pickup/acknowledge` | `active` |
| 6 | During the rental | `chat/AskAjeer` (Nouf) | `POST /chat` (+ photo stage `incident`) | no change |
| 7 | Return | `inspection/ReturnCompare` (Sulaiman) | `POST /rentals/{id}/photos` (stage `return`) · `POST /rentals/{id}/return` (odometer, fuel) | still `active` |
| 8 | Office receives | `app/office/Dashboard` (Nouf) | `POST /rentals/{id}/receive` → vision `/compare`, decision `/fees` | `returned`, report `awaiting_office_review` |
| 9 | Damage review | `app/office/DamageReview` (Nouf) | `POST /reports/{id}/damages/{d}/review` → decision `/decide` · `POST /reports/{id}/approve` | report `awaiting_renter` (or `closed` if 0) |
| 10 | Return report | `settlement/Settlement` (Hassan) | `GET /rentals/{id}/report` · `POST /payments` (return_report) or `POST /reports/{id}/dispute` | `closed` (Tajeer closed) / `disputed` |
| — | Office setup | `policy/PolicyUpload` (Raghad), `app/office/Fleet` (Nouf) | policy `POST /policies` · `POST /companies/{id}/cars` | — |

Photos are stored by the gateway under the shared `/data` volume (`/data/photos/<rental_id>/<stage>/<view>.jpg`); other services read them from there.

---

## Statuses

All enums live in `contracts/ajeer_contracts/` (`gateway.py`, `common.py`). Allowed moves are enforced in
`backend/gateway/app/lifecycle.py` and tested in `backend/gateway/tests/test_core.py`.

### Rental
```mermaid
stateDiagram-v2
    [*] --> requested: renter booked and paid
    requested --> contracted: office accepted, Tajeer contract (mock)
    requested --> rejected: office rejected, payment refunded
    contracted --> active: renter acknowledged the pickup report
    active --> returned: office received the car
    returned --> closed: report closed, Tajeer contract closed
    rejected --> [*]
    closed --> [*]
```

### Return report
```mermaid
stateDiagram-v2
    [*] --> awaiting_office_review: office received the car
    awaiting_office_review --> awaiting_renter: office approved
    awaiting_office_review --> closed: nothing to charge
    awaiting_renter --> closed: renter paid
    awaiting_renter --> disputed: renter disputed
    disputed --> closed: office settled it
    closed --> [*]
```

### Damage, photo, car, payment

| Model | Values | Charged? |
|---|---|---|
| Damage | `new` (found at return, confidence ≥ threshold) → office `confirmed` or `rejected` | yes, once the office enters the repair cost |
| | `pre_existing` (already at pickup) | never |
| | `needs_confirmation` (low confidence) → office `confirmed` or `rejected` | only after `confirmed` |
| Photo | `verified` (hash matches) · `tampered` (hash mismatch, logged in `audit_log`) | tampered: never |
| Car | `available`, `rented`, `awaiting_review`, `maintenance` | — |
| Payment | `pending`, `paid`, `failed`, `refunded` | — |

Car availability **for given dates** is not a status: it is computed from bookings.

**Who pays a confirmed damage** (decision rules): pre-existing or normal wear → office · contract breach → renter, full cost ·
comprehensive → renter pays `min(repair cost, deductible)` · third party only → renter, full cost.

---

## Scope

| In scope | Out of scope (or later) |
|---|---|
| Marketplace: several offices, each with its own cars and policy | Najm, Taqdeer, traffic accidents |
| Renter and office accounts; office dashboard, fleet, bookings | Estimating repair costs (the office enters them) |
| Search by dates, category and budget; alternatives | Real Tajeer and payment APIs (both mocked) |
| Ask AJEER: search and booking by text or voice, policy answers with clauses | A deposit held on the card (roadmap) |
| Guided 8-view pickup and return photos, tamper-proof | Asking for a retake when a photo is not clear (later) |
| New vs pre-existing damage, office review | Handling a dispute inside the app (the office handles it) |
| Return report with fees and clauses; pay or dispute | Extension approval flow (fees exist; flow later), reminders |

---

## Services and endpoints

Every service runs with `MOCK=true` and returns its fixture from `contracts/fixtures/<area>/`.

| Service | Port | Endpoints | Contract |
|---|---|---|---|
| Gateway (Nouf) | 8000 | **Accounts:** `POST /auth/signup` · `POST /auth/login`<br/>**Offices and cars:** `GET /companies` · `GET/POST /companies/{id}/cars` · `POST /cars/{id}/status` · `GET /cars/search`<br/>**Rentals:** `POST /rentals` · `GET /rentals/{id}` · `GET /me/rentals` · `GET /companies/{id}/rentals` · `GET /companies/{id}/dashboard` · `POST /rentals/{id}/accept` · `/reject` · `/pickup/acknowledge` · `/photos` · `/return` · `/receive`<br/>**Reports:** `GET /rentals/{id}/report` · `POST /reports/{id}/damages/{d}/review` · `/approve` · `/dispute`<br/>**Payments:** `POST /payments` · `POST /payments/{id}/refund`<br/>**Chat:** `POST /chat` | `gateway.py` |
| Vision (Sulaiman) | 8001 | `POST /inspect` · `POST /compare` | `vision.py` |
| Policy (Raghad) | 8002 | `POST /policies` · `GET /terms/{company_id}` · `POST /search` | `policy.py` |
| Decision (Hassan) | 8003 | `POST /decide` · `POST /fees` · `POST /search` | `decision.py` |

Shared models (`Car`, `Company`, `View`, `Clause`, ...) are in `common.py`. The policy is per office (`company_id`: `CO-01`, `CO-02`, `CO-03` in the fixtures).
Each service has `/docs` (Swagger) and `/health`.

---

## Frontend

React 18 + Vite, Arabic, full RTL, IBM Plex Sans Arabic. Look: warm off-white, white cards, deep brown and gold from the logo (a road mark beside أجير, `ui/Shell.jsx`). WCAG AA contrast, 44px touch targets, `prefers-reduced-motion` respected.

| Route | Page | Owner |
|---|---|---|
| `/` | Home: 3D car, search, journey | Nouf |
| `/ask` · `/chat/:rentalId` | Ask AJEER: marketplace search / during a rental | Nouf |
| `/login` · `/signup` | Renter or office account | Nouf |
| `/search` · `/cars/:carId` | Search and compare offices · car details | Hassan |
| `/checkout/:carId` · `/my/bookings` | Booking and payment · my bookings | Nouf |
| `/office` · `/office/fleet` · `/office/bookings` · `/office/review/:rentalId` | Office portal (own sidebar layout) | Nouf |
| `/pickup/:rentalId` · `/return/:rentalId` | Guided photo capture | Sulaiman |
| `/report/:rentalId` | Return report | Hassan |
| `/office/policy` · `/policy/:companyId` | Office terms and policy upload · an office's public terms | Raghad |
| `/reset` | Demo: reset the demo data | Nouf |

**Demo mode (for office visits).** Every page is built and runs in the browser on demo data, with no backend:
`src/demo/` (Nouf) holds the offices, cars and bookings (`data.js`), the rules mirrored from decision (`logic.js`: search, liability R1–R5, fees)
and one shared store (`store.jsx`, saved in localStorage) so the renter and office views see the same bookings.
Each store action names the gateway route it stands for. To connect a page to the backend, its owner replaces the
`useDemo()` calls with the functions in `src/api/` — the screens stay the same. Ask AJEER runs a local demo brain (`chat/brain.js`) until the gateway agent is ready.

Ask AJEER is a floating button on every page (renter and office) and knows the page it is on (`chat/AgentDock.jsx`, `chat/context.js`).
Shared UI in `frontend/src/ui/` (import from `src/ui/index.js`): theme tokens (`theme.css`), components (`ui.css`, `kit.css`), `Logo`, `Nav`, `Footer`, `PageHead`, `Pill`, `Stat`, `Modal`, `Field`, `Progress`, `Empty`, `FuelPicker`, `Rating`, `Placeholder`, `Icon`, `useReveal`, `useInView`, `useCountUp`, `CarOutline`. The 3D car (`ui/CarModel.jsx`) is lazy-loaded.

**Voice:** the browser turns speech into text (`chat/useVoice.js`, Web Speech API, `ar-SA`), so the gateway always gets text.
Not available in Firefox (typing stays). In Chrome the audio goes to Google for recognition: say so next to the mic.

**3D car model:** `frontend/public/models/lx700h.glb` is a third-party asset (the Lexus model and brand belong to Toyota), used for the demo only. It is git-ignored: get it from the team drive. Do not use TGA, Najm or Tajeer logos or colors.

---

## Structure

```
AJEER/
├── contracts/                      # Shared contracts — rules in CONTRIBUTING.md §3
│   ├── ajeer_contracts/            # Pydantic models: common, vision, policy, decision, gateway
│   ├── fixtures/                   # Sample responses used in mock mode (backend + frontend)
│   │   └── policy/terms/           # one sample policy per office: CO-01, CO-02, CO-03
│   └── tests/                      # Every fixture must match its model
├── backend/
│   ├── vision/                     # Sulaiman — app/core/: detect.py, compare.py
│   ├── policy/                     # Raghad — app/core/: ocr.py, extract.py, rag.py
│   ├── decision/                   # Hassan — app/core/: rules.py, fees.py, search.py
│   └── gateway/                    # Nouf
│       └── app/
│           ├── main.py             # routes
│           ├── clients.py          # calls to vision, policy, decision
│           ├── integrations/       # tajeer.py, payment.py (mocked)
│           ├── lifecycle.py        # status rules (rental, report, damage)
│           ├── reports.py          # return report builder
│           ├── payments.py         # booking and report payments
│           ├── agent/              # Ask AJEER: agent.py, tools.py
│           ├── storage.py          # tamper-proof photos + audit log
│           ├── db.py · auth.py
│   # each service: app/main.py (routes), app/config.py, tests/, Dockerfile, requirements.txt
├── frontend/                       # React + Vite
│   └── src/
│       ├── api/                    # One file per service: the functions pages call
│       ├── mocks/                  # MSW handlers (Nouf)
│       ├── ui/                     # Nouf — shared theme and components
│       ├── app/                    # Nouf — shell, routes, home, login, signup, office/, renter/
│       ├── demo/                   # Nouf — demo data, rules and shared store (no backend)
│       ├── chat/                   # Nouf — Ask AJEER: floating dock, panel, voice, demo brain
│       ├── search/                 # Hassan — search and car details
│       ├── settlement/             # Hassan — return report
│       ├── inspection/             # Sulaiman — pickup and return capture
│       └── policy/                 # Raghad — office terms, policy upload and view
├── docs/team/                      # Member guides + CONTRIBUTING.md
├── data/                           # Not committed
├── CLAUDE.md                       # Project rules for AI assistants
├── docker-compose.yml              # Nouf
├── .env.example
└── .github/workflows/ci.yml        # Nouf
```

---

## Run locally

```bash
# Everything (mock mode)
cp .env.example .env
docker compose up --build
# frontend http://localhost:5173 · gateway :8000 · vision :8001 · policy :8002 · decision :8003

# One service without Docker (Python 3.11+)
pip install -e contracts -r backend/<service>/requirements.txt
cd backend/<service> && MOCK=true uvicorn app.main:app --reload
MOCK=true pytest -q

# Contracts
cd contracts && pytest -q

# Frontend only (MSW mocks, no backend needed)
cd frontend && npm install && npm run dev
```

CI (`.github/workflows/ci.yml`) runs the contracts tests, every service's tests in mock mode, and the frontend build on every PR.

---

## Rules

- `main` changes only through a PR with one approval; CI must pass.
- Work only in your own folders. UI-only edits to another member's page: separate PR, tag the owner.
- `contracts/ajeer_contracts/` changes need all four members. Update the fixture in the same PR.
- Never commit data, weights, photos, the 3D model, `.env` or keys.

Full rules: [CONTRIBUTING.md](docs/team/CONTRIBUTING.md)
