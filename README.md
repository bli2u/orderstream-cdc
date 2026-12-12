# OrderStream CDC | تتبّع الطلبات والمدفوعات والشحن

[![CI](https://github.com/bli2u/orderstream-cdc/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/bli2u/orderstream-cdc/actions/workflows/ci.yml)

**OrderStream CDC** مشروع هندسة بيانات يتابع دورة الطلب من إنشائه حتى الدفع والشحن. ينقل تغييرات قاعدة بيانات المتجر إلى مستودع تحليلي عبر Debezium وKafka، ثم يعرض المقبوضات والطلبات المنتظرة للشحن في Metabase.

![لوحة OrderStream تعرض المقبوضات والشحن وتتبع الطلب F01-A](docs/evidence/dashboard-overview.webp)

## فكرة المشروع

توجد الطلبات ومحاولات الدفع والشحنات في جداول منفصلة. يحتاج فريق العمليات إلى معرفة إجمالي المبالغ المحصّلة، والطلبات المدفوعة التي لم تُشحن، وحالة طلب محدد بعد كل تغيير. يلتقط المشروع تغييرات المصدر باستمرار ويحدث الحالة التحليلية ولوحة المتابعة.

## المعمارية

```mermaid
flowchart LR
    A["PostgreSQL · store"] --> B["Debezium Connect"]
    B --> C["Kafka · 3 topics"]
    C --> D["Python consumer"]
    D --> E["PostgreSQL · analytics"]
    E --> F["Metabase"]
```

1. يسجل المتجر الطلبات ومحاولات الدفع والشحنات في PostgreSQL 16، مع تفعيل `wal_level=logical`.
2. يأخذ Debezium لقطة أولية ثم يرسل تغييرات الجداول إلى `store.public.orders` و`store.public.payments` و`store.public.shipments`.
3. يكتب مستهلك Python الحدث الخام وأحدث حالة للصف داخل معاملة SQL واحدة، ثم يثبّت موضع القراءة في Kafka.
4. تستخرج عروض `mart` المؤشرات التي تقرؤها لوحة Metabase.

| الطبقة | البيانات | الاستخدام |
|---|---|---|
| `store.public` | `orders` و`payments` و`shipments` | معاملات المتجر وعلاقاتها |
| `raw.cdc_events` | حمولة الحدث وموضوع Kafka وموضعه وتوقيت استقباله | تتبع الأحداث وإعادة القراءة |
| `stg.*_current` | أحدث حالة لكل سجل مع علامة الحذف وآخر offset | الحالة الحالية للجداول |
| `mart.order_status` | محاولات الدفع والمبلغ المدفوع وحالة الشحن لكل طلب | تتبع الطلبات |
| `mart.daily_payments` | المقبوضات حسب يوم الدفع بتوقيت UTC | الإيراد اليومي |
| `mart.fulfillment_backlog` | طلبات دُفعت ولم تُشحن | متابعة الطلبات المتأخرة |

يوضح [مخطط العلاقات ERD](docs/ERD.md) المصدر والمستودع. تستخدم جداول المصدر مفاتيح خارجية، وتعتمد طبقة `stg` على الربط بـ`order_id` لأن أحداث موضوعات Kafka المختلفة قد تصل بترتيب مختلف. تُخزّن المبالغ بالقروش وتُقسم على 100 لعرضها بالجنيه المصري.

## التشغيل من نسخة جديدة

المتطلبات هي Docker مع Compose، وBash، وPython 3، و`curl`. شُغّل المشروع واختُبر على GitHub Codespaces. نفّذ الأوامر التالية من Terminal بنظام Bash.

```bash
git clone https://github.com/bli2u/orderstream-cdc.git
cd orderstream-cdc
bash scripts/bootstrap.sh
bash scripts/test.sh
bash scripts/smoke.sh
```

ينشئ `bootstrap.sh` ملف `.env` المحلي من `.env.example` عند الحاجة. يبدأ قواعد البيانات وKafka وConnect، ويطبق SQL، ويسجل موصل CDC، وينتظر وصوله إلى `RUNNING`، ثم يبدأ المستهلك وMetabase. لتشغيل الـpipeline من غير Metabase استخدم `bash scripts/bootstrap.sh --no-metabase`.

افتح المنفذ `3000` من تبويب **Ports** في Codespaces. في إعداد Metabase الأول اختر PostgreSQL، ثم استخدم قاعدة `analytics` على `warehouse-db:5432`، والمستخدم `warehouse_reader` وكلمة المرور `READER_PASSWORD` من `.env` المحلي، ومخطط `mart`. تُنشأ أسئلة Metabase واللوحة يدويًا باتباع [دليل اللوحة](docs/dashboard/README.md) و[استعلامات الكروت الستة](docs/dashboard/cards.sql).

## مثال عملي

تنشئ الأوامر طلبًا بقيمة **300 جنيه**، وتسجل دفعه، ثم تشحنه. استخدم معرّف طلب جديدًا عند تكرار المثال.

```bash
docker compose --profile tools run --rm toolbox python -m src.simulator create-order --order-id DEMO01 --amount-minor 30000
docker compose --profile tools run --rm toolbox python -m src.simulator pay --order-id DEMO01 --payment-id DEMO01-P1 --status succeeded
docker compose --profile tools run --rm toolbox python -m src.checks reconcile --timeout 120
docker compose --profile tools run --rm toolbox python -m src.simulator ship --order-id DEMO01
docker compose --profile tools run --rm toolbox python -m src.checks reconcile --timeout 120
```

بعد الدفع يظهر الطلب في `mart.fulfillment_backlog`، وبعد الشحن يختفي منها مع بقاء المبلغ في المقبوضات.

## لوحة المدفوعات والشحن

تجمع لوحة **OrderStream | Payments & Fulfillment** إجمالي المقبوضات، والمقبوضات اليومية، وعدد الطلبات المدفوعة المنتظرة للشحن، وأقدمها، ومتوسط الزمن من الدفع إلى الشحن، وجدول تتبع الطلبات. فلتر `Order ID` مرتبط بجدول التتبع فقط. في بيانات الاختبار يعرض الطلب `F01-A` مبلغ **500 جنيه** ومحاولتي دفع وحالة `shipped`.

في تجربة `LIVE02` زاد المقبوض من **11,152** إلى **11,452 جنيه** بعد دفع **300 جنيه**، وزاد عدد الطلبات المنتظرة من **3** إلى **4**. بعد الشحن عاد العدد إلى **3** وبقي المقبوض **11,452 جنيه**.

| بعد الدفع وقبل الشحن | بعد الشحن |
|---|---|
| ![لوحة OrderStream بعد دفع LIVE02 وقبل الشحن](docs/evidence/live02-before.webp) | ![لوحة OrderStream بعد شحن LIVE02](docs/evidence/live02-after.webp) |

## الاعتمادية والاختبارات

يمنع القيد الفريد `(topic, partition_id, kafka_offset)` تكرار الحدث في `raw.cdc_events`. تُحفظ نسخة الحدث وتحديث الحالة معًا في SQL، ويليهما تثبيت موضع القراءة في Kafka. اختبرنا التعطل بين العمليتين وإعادة معالجة الحدث.

| الاختبار | النتيجة المرصودة |
|---|---|
| `smoke.sh` بعد تشغيل F01 مرتين | 3 طلبات و4 محاولات دفع ودفعتان ناجحتان بإجمالي 70,000 قرش وشحنة واحدة، مع `differences=0` |
| توقف المستهلك | تراكمت **233 رسالة** أثناء توليد 100 طلب، ثم وصل التأخر إلى الصفر بعد إعادة التشغيل وظهرت الطلبات المئة في المستودع |
| إعادة القراءة بعد اختبار الحمل | ظل عدد أحداث `raw` **2,597** والمبلغ المدفوع **385,336,900 قرش** بلا تغيير |
| التعطل بعد SQL commit وقبل Kafka commit | خرج مستهلك الاختبار بكود `77`، ثم قرأ الحدث مرة أخرى مع `inserted=False` وثبات المبالغ والأعداد |
| المطابقة النهائية للبيئة الأصلية | `PASS orders=1111 paid_minor=385336900 backlog=371 differences=0` |

شغّل الاختبارات والفحوص عند الحاجة.

```bash
bash scripts/test.sh
bash scripts/smoke.sh
bash scripts/lag.sh
bash scripts/replay.sh
docker compose --profile tools run --rm toolbox python -m src.checks reconcile --timeout 120
```

يشغّل [GitHub Actions](.github/workflows/ci.yml) الإقلاع من نسخة نظيفة واختبارات الوحدة وحالة F01 على `main` وطلبات الدمج. يتضمن [سجل CP-07](docs/evidence/CP07_results.md) خطوات اختبارات التعطل والأداء ونتائجها.

## نتائج الأداء

| المقياس | تجربة `load01` |
|---|---:|
| عدد الطلبات | 1,000 |
| أحداث التغيير | 2,333 |
| المدة من بدء التوليد حتى وصول آخر حدث إلى `raw` | 24.410 ثانية |
| معدل الأحداث | 95.58 حدثًا/ثانية |
| وسيط زمن الوصول من المصدر إلى `raw` | 10,739.2 مللي ثانية |
| زمن الوصول عند النسبة المئوية 95 | 19,607.2 مللي ثانية |

حُسب زمن الوصول من الفرق بين `raw.received_at` وتوقيت المصدر `source.ts_ms` على Codespace واحد، مع استبعاد اللقطة الأولية ورسائل tombstone وتجربة التوقف. يكتب المحاكي دفعة `load01` داخل معاملة واحدة، فتظهر أحداثها للموصل بعد تثبيتها. جرت التجربة على **معالجين وحوالي 8 GiB RAM**، وتمثل هذه الأرقام تشغيلًا محليًا محددًا.

## الملفات وحدود الإصدار

| المسار | المحتوى |
|---|---|
| [`compose.yaml`](compose.yaml) | خدمات Docker والـvolumes وفحوص الصحة |
| [`sql/source`](sql/source) و[`sql/warehouse`](sql/warehouse) | جداول المصدر والمستودع وعروض التحليلات |
| [`src/consumer`](src/consumer) و[`src/simulator`](src/simulator) | مستهلك CDC ومحاكي الطلبات |
| [`scripts`](scripts) | الإقلاع والاختبارات وفحص التأخر وإعادة القراءة |
| [`docs/ERD.md`](docs/ERD.md) | مخطط المصدر والمستودع |
| [`docs/PROGRESS.md`](docs/PROGRESS.md) | مراحل التنفيذ وأدلة قبولها |
| [`docs/MASTER_PLAN.md`](docs/MASTER_PLAN.md) | خطة العمل الكاملة |

يستخدم الإصدار عقدة Kafka واحدة وpartition واحدًا لكل موضوع. تتطلب بيئة Metabase الجديدة إنشاء الأسئلة واللوحة من دليل الإعداد. يحتوي `.env.example` على بيانات اعتماد تطوير محلية، ويجب تخصيصها عند تشغيل المشروع خارج بيئة التجربة.

الإصدار المرجعي للبورتفوليو هو [`v1.0.0`](https://github.com/bli2u/orderstream-cdc/tree/v1.0.0). أُضيفت الصور المقصوصة بعد إنشاء الـtag، ويمكن رؤيتها على فرع `main`.
