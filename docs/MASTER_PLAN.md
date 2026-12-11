# OrderStream | خطة بناء منصة تتبّع الطلبات والمدفوعات لحظيًا

**صاحب المشروع:** عمرو نبيل · **اسم الريبو المقترح:** `orderstream-cdc` · **نوع الملف:** مرجع المعمارية والتنفيذ والتسليم · **الحالة عند البداية:** كل نقاط التسليم مفتوحة.

السؤال اللي المشروع بيجاوب عنه هو «مين دفع ولسه طلبه ما اتشحنش، وبقاله قد إيه؟». هتعمل أوردر تجريبي، تحاول تدفع وتفشل، تدفع بنجاح، وبعدها تشحنه. هتشوف كل تغيير في قاعدة التحليلات وتعرض التاريخ والحالة الحالية في Dashboard. أهم لحظة في العرض إنك توقف جزء من النظام، تكمّل بيع، وترجّعه وتثبت بالأرقام إن كل الطلبات وصلت وإن الفلوس اتحسبت مرة واحدة.

## 1. طريقة الشغل بين الشاتين

- **الشات الرئيسي** للمعمارية، مراجعة النتايج والقرارات اللي بتغيّر التصميم. **شات التنفيذ** للأوامر، كتابة الملفات، قراءة المخرجات وإصلاح الأخطاء.
- نزّل الملف ده. بعد إنشاء الريبو انسخه باسم `docs/MASTER_PLAN.md`. في بداية كل جلسة ارفع الملف لشات التنفيذ أو خليه يقرأه من الريبو لو عنده وصول. ما تفترضش إن شات تاني شايف التيرمنال أو فاكر المخرجات.
- زي طريقة مشروع رواد، هنشتغل بنقاط تسليم (CP). كل مرحلة لها ملفات، أمر فحص، نتيجة منتظرة، وcommit محلي. علّم على المرحلة بعد الفحص، وسجّل النتيجة الفعلية في `docs/PROGRESS.md`. احتفظ بالـpush للنهاية.
- المسار الأساسي **Windows + Docker Desktop + Ubuntu على WSL2**. افتح Windows Terminal واكتب `wsl`، ومن هنا كل بلوكات `bash` تتنفّذ في Ubuntu. الأفضل يكون الريبو تحت `~/projects`. لو بتشتغل أصلًا على Linux استخدم نفس الأوامر. Codespaces يحتاج ريبو موجود على GitHub من الأول، فاختار WSL للمسار المحلي ده.
- أوامر `git` و`docker` الجاهزة تشتغل بعد تجهيز المتطلبات. أي ملف من نوع `scripts/...` وأي خدمة باسم من المشروع هي **جزء مطلوب بناؤه في المرحلة المكتوبة**. الملف ده مواصفة لشات التنفيذ، وترتيبه مقصود عشان ما تناديش سكريبت قبل ما تكتبه.

## 2. حدود أول إصدار وقرارات التصميم

| القرار | هننفّذ إيه وليه؟ |
|---|---|
| مصدر البيانات | متجر وهمي ببيانات مولّدة بـPython، وعمليات الدفع كلها محاكاة. عملة واحدة EGP، محاولة ناجحة واحدة بحد أقصى للطلب، وشحنة واحدة للطلب. ده بيدينا نتيجة متوقعة نقدر نختبرها بدقة. |
| أسلوب النقل | Change Data Capture أو CDC. PostgreSQL بيسجل تغييرات الصفوف في WAL، وDebezium يقرأ التغييرات المؤكدة ويبعتها لـKafka. التطبيق المولّد يكتب في قاعدة المصدر فقط. |
| ترتيب الأحداث | Topic لكل جدول، partition واحدة لكل topic للإصدار الأول، وconsumer واحد. نعتمد على ترتيب كل كيان داخل الـpartition بتاعته. ممكن حدث الدفع يوصل قبل حدث الطلب عبر topic مختلف. |
| التحليلات | PostgreSQL منفصل للـwarehouse. جداول حالية لكل كيان فوق سجل خام، وبعدها SQL views للعرض. التحديث بمجرد وصول الحدث. مفيش احتياج لـAirflow في المسار اللحظي؛ أوامر الدفعات والفحوص تتشغّل من التيرمنال. |
| لوحة العرض | Metabase يقرأ الـmarts بمستخدم قراءة. تحديث الصفحة أو الـauto-refresh بيحدد إمتى التغيير يبان على الشاشة. هنقيس تأخر وصول الداتا للـwarehouse بشكل مستقل. |
| التشغيل | Docker Compose على جهاز واحد، Kafka بنمط KRaft وبـbroker واحد. ده ديمو يُعاد تشغيله من الريبو. تشغيل عدة brokers أو تعافي جهاز كامل خارج نطاق الإصدار الأول. |
| بيانات وتوقيت | مبالغ صحيحة بأصغر وحدة للعملة (قرش)، وعرضها بالجنيه بالقسمة على 100.0. خزّن الأوقات بـUTC ووضّح المنطقة الزمنية على اللوحة. |
| حدود دورة الطلب | إنشاء الطلب، محاولات دفع، شحن بعد الدفع. المرتجعات والدفع الجزئي وتقسيم الشحنة ممكن يبقوا إصدارات لاحقة. |

## 3. المعمارية ومسار حدث واحد

```mermaid
flowchart TD
    G["Python simulator"] --> S["PostgreSQL • Store"]
    S -->|"WAL / pgoutput"| D["Debezium on Kafka Connect"]
    D --> K["Kafka • 3 data topics"]
    K --> C["Python consumer"]
    C -->|"One SQL transaction"| R["Warehouse • raw events"]
    C -->|"Same transaction"| T["Warehouse • current tables"]
    T --> M["SQL marts"]
    M --> B["Metabase"]
    S --> Q["Reconciliation script"]
    M --> Q
```

**مثال:** الطلب 101 قيمته 500 جنيه. تسجّل محاولة دفع فاشلة ثم محاولة تانية ناجحة. الـconsumer يحفظ الحدثين، وجدول المدفوعات الحالي يبقى فيه محاولتين. الـmart يجمّع المحاولات على مستوى الطلب ويحسب الناجح فقط. النتيجة طلب واحد، محاولتين، إيراد 500 جنيه. لما الشحنة تتسجّل ينتقل الطلب من «مدفوع ومستني الشحن» إلى «اتشحن».

| اسم الخدمة في Compose | مسؤوليتها | نقطة الاتصال |
|---|---|---|
| `source-db` | قاعدة `store`، الجداول المصدرية، replication slot وpublication | داخليًا `source-db:5432` |
| `kafka` | broker/controller، يخزن الرسائل ومواضع القراءة | داخليًا `kafka:9092` |
| `connect` | Kafka Connect وعليه PostgreSQL connector | REST من جهازك `127.0.0.1:8083` |
| `warehouse-db` | قاعدة `analytics`، وبجانبها قاعدة `metabase_app` لإعدادات اللوحة | داخليًا `warehouse-db:5432` |
| `consumer` | Python + confluent-kafka + psycopg؛ من Kafka إلى analytics | خدمة طويلة التشغيل |
| `toolbox` | نفس صورة Python؛ أوامر المولّد والمطابقة والقياسات حسب الطلب | `docker compose run --rm toolbox …` |
| `metabase` | واجهة العرض؛ إعدادات التطبيق في `metabase_app` | من المتصفح `http://localhost:3000` |

خلّي الداتابيز وKafka على شبكة Compose الداخلية. انشر منافذ الواجهات على loopback. استخدم named volumes للمصدر والوجهة وKafka. داخل أي container اسم الخدمة هو عنوان الجهاز المقصود.

## 4. عقد البيانات قبل كتابة الكود

| جدول المصدر | كل صف بيمثّل إيه؟ | أعمدة أساسية وقواعد |
|---|---|---|
| `public.orders` | طلب واحد | `order_id` PK، `order_total_minor > 0`، `currency='EGP'`، `created_at`، `updated_at` من نوع timestamptz |
| `public.payments` | محاولة دفع واحدة | `payment_id` PK، `order_id` FK، `amount_minor`، `status` من pending/failed/succeeded، `created_at`، `updated_at`، `paid_at` عند النجاح. اعمل unique partial index على order_id للصف الناجح. |
| `public.shipments` | شحنة طلب | `shipment_id` PK، `order_id` FK وUNIQUE، `shipped_at`، `updated_at`. وجود الصف معناه إن الطلب اتشحن. |

المولّد يتأكد إن الدفعة الناجحة بكامل قيمة الطلب وإن الشحن بعد نجاح الدفع. أضف فحوص جودة مستقلة للقواعد دي. مفاتيح الكيانات ثابتة. حذف صفّ للاختبار مسموح داخل fixture معزول، والتشغيل العادي بيستخدم insert/update. عدد أحداث CDC مختلف عن عدد الطلبات أو المدفوعات.

| طبقة الوجهة | المفتاح / مستوى الصف | الاستخدام |
|---|---|---|
| `raw.cdc_events` | UNIQUE(topic, partition_id, kafka_offset) | سجل غير قابل للتعديل في التشغيل العادي. خزّن المفتاح وpayload كـJSONB، op، توقيت المصدر، وقت الاستقبال، ومعلومة tombstone لو value=null. |
| `stg.orders_current`، `stg.payments_current`، `stg.shipments_current` | نفس PK بتاع الكيان | آخر نسخة، ومعاها partition وlast_offset وis_deleted. صف الحذف المنطقي بيحتفظ بآخر offset. اترك الجداول مستقلة عشان اختلاف ترتيب الـtopics. |
| `mart.order_status` | صف واحد لكل طلب نشط | جمّع المدفوعات لكل order_id الأول، وبعدها LEFT JOIN على الطلبات والشحنات النشطة. احسب payment_attempts، paid_minor، paid_at، shipped_at والحالة. |
| `mart.daily_payments` | يوم نجاح الدفع بتوقيت UTC | إجمالي المقبوض فعلًا وعدد الطلبات المدفوعة باستخدام paid_at. |
| `mart.fulfillment_backlog` | طلب مدفوع غير مشحون | order_id والمبلغ ومدة الانتظار من paid_at. أقدم طلب يظهر الأول. |

**منطق الحالة:** لو فيه شحنة ودفعة ناجحة يبقى `shipped`. لو فيه دفعة ناجحة فقط يبقى `paid_awaiting_shipment`. الباقي `awaiting_payment` حتى لو حصلت محاولة فاشلة. شحنة من غير دفعة تُسجّل كمخالفة جودة بعد ما الـconsumer يلحق كل الأحداث. متوسط وقت الشحن يتحسب للطلبات اللي اتشحنت من `shipped_at - paid_at`.

## 5. شكل الريبو عند التسليم

| المسار | المحتوى المطلوب |
|---|---|
| `README.md` | شرح إنجليزي مختصر، الرسم، التشغيل من clone جديد، صور الديمو، النتايج المقاسة وحدود الجهاز الواحد |
| `docs/MASTER_PLAN.md`، `docs/PROGRESS.md` | المرجع ده وسجل كل جلسة |
| `compose.yaml`، `.env.example`، `.gitignore` | الخدمات والمتغيرات والأسرار المحلية المستبعدة |
| `docker/python.Dockerfile`، `requirements.txt` | بيئة الـconsumer والـtoolbox بإصدارات مثبّتة |
| `sql/source/`، `sql/warehouse/` | SQL مرقّم لإنشاء الأدوار والجداول والفهارس والـviews |
| `connect/store.template.json` | إعداد الـconnector بمتغيرات مكان الأسرار |
| `src/simulator/`، `src/consumer/`، `src/checks/` | توليد الأحداث، استهلاكها، فحوص المطابقة والقياس |
| `scripts/` | أوامر التشغيل المتكررة المذكورة في المراحل |
| `tests/`، `.github/workflows/ci.yml` | unit tests وديمو صغير قابل للتشغيل آليًا |
| `docs/dashboard/`، `docs/evidence/` | استعلامات كروت اللوحة، تعليمات إعادة بنائها، صور وملخصات اختبارات منقّحة |

## CP-00 · إنشاء الريبو محليًا

جهّز Git وDocker Desktop مع WSL integration وGitHub CLI وcurl. افتح Ubuntu واختبر إن Docker Engine متاح وإن Git عليه اسمك وإيميل الـcommits. لو `docker info` فشل ارجع لـDocker Desktop وشغّله قبل ما تكمّل.

```bash
git --version
git config --get user.name
git config --get user.email
docker info --format '{{.ServerVersion}}'
docker compose version
gh --version
curl --version
mkdir -p ~/projects/orderstream-cdc
cd ~/projects/orderstream-cdc
git init -b main
mkdir -p docs/dashboard docs/evidence docker sql/source sql/warehouse connect scripts src/simulator src/consumer src/checks tests .github/workflows
printf '# OrderStream CDC\n' > README.md
printf '# Progress\n' > docs/PROGRESS.md
cat > .gitignore <<'IGNORE'
.env
.env.*
!.env.example
.venv/
__pycache__/
.pytest_cache/
*.pyc
*.log
.runtime/
IGNORE
```

انسخ الملف الحالي إلى `docs/MASTER_PLAN.md`، ثم نفّذ التالي. لو اخترت اسم الريبو المقترح قبل كده استخدم فولدر جديد للمشروع.

```bash
git add .gitignore README.md docs/
git diff --cached --stat
git commit -m "docs: define order tracking architecture and milestones"
git status --short --branch
```

**دليل النجاح:** أنت على main، فيه أول commit والخطة محفوظة. لحد هنا مفيش أي رفع على GitHub. افتح الشغل على فرع محلي بالاسم ده:

```bash
git switch -c build/orderstream-v1
```

## CP-01 · تجهيز الـstack واتفاق الإصدارات

اكتب `compose.yaml` وملفات Python image و`.env.example`. حط متغيرات DB names/users/passwords وbroker address وgroup ID وimage tags في المثال بقيم تطوير واضحة. أنشئ `.env` محليًا. اعتمد صورة Kafka فيها KRaft وصورة Connect فيها Debezium Postgres plugin. ثبّت أرقام الإصدارات المتوافقة اللي اختبرتها، وسجّلها في README مع نسخة Docker Compose. متغيّرات KRaft وأماكن أدوات Kafka بتختلف حسب الصورة؛ شات التنفيذ يطابقها مع docs الخاصة بالـtag المختار. خلي كل أوامر Kafka CLI مستخدمة من wrapper واحد في scripts.

- PostgreSQL المصدر يبدأ بـ`wal_level=logical`، مع replication slots وwal senders كفاية لـconnector واحد. الـwarehouse يشتغل بإعدادات PostgreSQL العادية.
- Kafka على جهاز واحد يحتاج replication factor يساوي 1 للـoffsets وConnect internal topics (config, offsets, status). خزن بيانات KRaft بـcluster ID ثابت مع الـvolume.
- استخدم `pg_isready` للقاعدتين، طلب metadata لـKafka، وطلب HTTP لـConnect. الخدمات اللي محتاجة dependency جاهزة تعتمد على healthcheck فعلي، ومعاها retry محدود ورسالة فشل واضحة.
- الـtoolbox والـconsumer يقرأوا نفس الإعدادات. اجعل أوامر `python -m src.…` تشتغل من مسار المشروع داخل الصورة. خدمات Python تتبني لما الملفات المطلوبة تبقى موجودة.

```bash
cp .env.example .env
docker compose config --quiet
docker compose up -d source-db warehouse-db kafka connect
docker compose ps
curl -fsS http://127.0.0.1:8083/connector-plugins
docker compose exec -T source-db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SHOW wal_level"'
```

**دليل النجاح:** الأربع خدمات شغالة، قائمة الـplugins فيها `io.debezium.connector.postgresql.PostgresConnector` وآخر أمر بيرجّع `logical`. احفظ ملخص النتيجة. commit مقترح: `infra: start local postgres kafka and connect stack`.

## CP-02 · الـSQL والمولّد

اكتب الـDDL حسب قسم 4 وملفات إنشاء الأدوار. اعمل `scripts/apply-sql.sh` ينفذ SQL مرتب بـ`psql -v ON_ERROR_STOP=1`، ويتعامل مع إعادة التشغيل. جهّز قاعدة Metabase التطبيقية مستقلة والـwarehouse reader له SELECT على الـmarts فقط. أنشئ publication في المصدر باسم `store_publication` على الجداول التلاتة. ادّي مستخدم Debezium صلاحية replication وقراءة الجداول والاتصال. أنشئ schema الـraw والـstg في الوجهة.

ابنِ CLI اسمه `src.simulator` ليه وضع `fixture` بياخد `--case-id` ووضع `batch` بياخد `--orders` و`--seed` و`--run-id`. استخدم IDs مستقرة داخل كل case/run وامنع تكرار الداتا لو نفس الأمر اتعاد. خلي فيه أوامر `create-order` و`pay` و`ship` تقبل نفس معرّف الطلب عشان الديمو خطوة بخطوة. أي عملية أعمال تتم في transaction، ووقت كل تغيير يتسجّل من المصدر.

**الـfixture المرجعي F01** يولّد 3 طلبات. A بقيمة 500 يدفع بعد محاولة فاشلة ويتشحن. B بقيمة 200 يدفع وينتظر الشحن. C بقيمة 100 تفشل محاولته. كل محاولة ليها payment_id منفصل. سجّل الارتباط بالـcase في IDs أو جدول مساعد عشان الاستعلامات تختبر الـfixture وحده.

```bash
bash scripts/apply-sql.sh
docker compose build toolbox consumer
docker compose run --rm toolbox python -m src.simulator fixture --case-id F01
docker compose exec -T source-db sh -c 'psql -U "$POSTGRES_USER" -d store -c "TABLE public.payments"'
```

**دليل النجاح:** على مصدر نظيف هتلاقي 3 طلبات، 4 محاولات دفع، دفعتين ناجحتين مجموعهم 70000 قرش، وشحنة واحدة. نفّذ نفس الـfixture تاني وتأكد إن الأرقام ثابتة. commit: `feat: model store transactions and deterministic fixtures`.

## CP-03 · تشغيل CDC والتأكد من الـsnapshot والـstream

اعمل `scripts/register-connector.sh` يركّب الـJSON الفعلي وقت التشغيل ويفعّل الإعدادات بطلب `PUT /connectors/store-cdc/config`. جسم PUT هو كائن config مباشرة. ما تطبعش config فيها بيانات دخول. اسم الـconnector والـslot والـtopic prefix لازم يفضلوا ثابتين بعد أول تشغيل.

| الإعداد | القيمة المتفق عليها |
|---|---|
| Plugin / logical decoding | `io.debezium.connector.postgresql.PostgresConnector` / `pgoutput` |
| Database / host | `store` / `source-db` |
| Publication / slot | `store_publication` / `store_cdc_slot`؛ publication متجهزة، عطّل الإنشاء التلقائي |
| Topic prefix / tables | `store`؛ التقط public.orders وpublic.payments وpublic.shipments فقط |
| Snapshot | initial لالتقاط F01 الموجود قبل تسجيل الـconnector، وبعده يكمل من WAL |
| Serialization | JSON للمفتاح والقيمة، schemas disabled في الـconverters، واحتفظ بالـDebezium envelope |
| Topics | `store.public.orders`، `store.public.payments`، `store.public.shipments`؛ partition واحدة لكل واحد |

اكتب `scripts/topic-sample.sh TOPIC` يقرأ مثال من بداية الـtopic بمهلة زمنية. ثبّت عدد partitions صراحة عند إنشاء الـtopics. افحص الـkey و`op` و`after` وتنسيق timestamps الفعلي اللي الـconnector أصدره قبل كتابة parser. سجّل مثال منقّح.

```bash
bash scripts/register-connector.sh
curl -fsS http://127.0.0.1:8083/connectors/store-cdc/status
bash scripts/topic-sample.sh store.public.orders
docker compose run --rm toolbox python -m src.simulator create-order --order-id LIVE01 --amount-minor 50000
```

**دليل النجاح:** الـconnector والـtask حالتهم RUNNING. تحقّق بعينة أو قارئ تشخيصي من حدث `r` لطلب قديم وحدث `c` لـLIVE01 بعد التسجيل. قراءة عينة من البداية وحدها ممكن ترجع الحدث القديم كل مرة. commit: `feat: stream store changes through debezium`.

## CP-04 · الـconsumer وضمان سلامة إعادة القراءة

اكتب consumer group اسمه `orderstream-warehouse-v1`، يقرأ التلات topics من earliest عند أول تشغيل. اقفل auto commit وauto offset store. اعمل الآتي لكل رسالة وبالترتيب:

1. اقرأ topic وpartition وoffset وkey وvalue. لو القيمة null دي tombstone. خزّنها raw من غير تعديل إضافي للحالة.
2. افتح SQL transaction. اعمل INSERT في raw مع ON CONFLICT DO NOTHING RETURNING. لو نفس الرسالة محفوظة، اعتبرها متطبقة بالفعل.
3. للحدث الجديد، `r/c/u` يعملوا upsert من after. `d` يعلّم الكيان المحذوف من الـkey. اكتب staging بس لو offset أحدث لنفس الكيان داخل نفس الـtopic والـpartition. ما تقارنش offsets لجدولين مختلفين.
4. اعمل COMMIT للـSQL أولًا، وبعده اعمل synchronous Kafka commit للرسالة دي بالذات (next offset). لو البرنامج وقف بين الاتنين، الرسالة هتيجي تاني ووجودها في raw يمنع التطبيق المكرر. المعالجة at-least-once، والأثر المالي لازم يفضل ثابت.
5. لو SQL أو parsing فشل اعمل rollback، سجّل موقع الرسالة والسبب، وانهِ الاستهلاك بحالة فشل قبل commit لأي offset لاحق على نفس الـpartition. عالج الخطأ وشغّل تاني. الـlogs تعرض IDs وتوقيتات من غير كلمات سر.

```bash
docker compose up -d --build consumer
docker compose logs --tail 50 consumer
docker compose exec -T warehouse-db sh -c 'psql -U "$POSTGRES_USER" -d analytics -c "SELECT topic, count(*) FROM raw.cdc_events GROUP BY topic"'
```

**دليل النجاح:** F01 وLIVE01 ظاهرين في الوجهة، المحاولات الأربعة محفوظة، والـconsumer يكمّل من مكانه بعد restart. اعمل unit tests لـsnapshot/insert/update/delete/tombstone، وtransaction rollback، والرسالة المعادة. commit: `feat: persist replay-safe CDC events and current state`.

## CP-05 · بناء الـmarts وفحوص المطابقة

اكتب SQL الـviews حسب قسم 4. ابنِ `src.checks reconcile` يقارن بيانات المصدر والوجهة بعد سكون الكتابة ولحاق الـconsumer. اعمل `--timeout 60` ينتظر bounded polling ثم يخرج بكود غير صفر لو الفرق مستمر. قارِن الـIDs، عدد كل كيان، حالة كل طلب، إجمالي المدفوع، وعدد الطلبات غير المشحونة. استخرج expected من المصدر باستعلام مستقل عشان الغلط في منطق الـmart يظهر. أضف فحص المراجع المفقودة، والدفعة الناجحة المخالفة لقيمة الطلب، وترتيب أوقات الدفع والشحن.

```bash
bash scripts/apply-sql.sh
docker compose run --rm toolbox python -m src.checks reconcile --case-id F01 --timeout 60
docker compose run --rm toolbox python -m src.checks reconcile --timeout 60
```

| فحص F01 فقط | نتيجة القبول |
|---|---|
| عدد صفوف mart.order_status | 3 صفوف، 3 order IDs مختلفة |
| awaiting_payment / paid_awaiting_shipment / shipped | 1 / 1 / 1 |
| paid_minor | 70000 إجمالي، و50000 للطلب A رغم وجود محاولتين |
| fulfillment_backlog | B وحده، بقيمة 20000 قرش |
| فروقات المصدر والوجهة ومخالفات الجودة | صفر بعد اللحاق |

**دليل النجاح:** نتائج F01 مطابقة للجدول، والفحص الشامل ناجح حتى مع وجود LIVE01. commit: `feat: add order marts and source-to-warehouse reconciliation`.

## CP-06 · Dashboard قابلة لإعادة البناء

شغّل Metabase مع إعداداته في `metabase_app`. افتح localhost:3000، أنشئ حساب الديمو المحلي، ثم ضيف اتصال PostgreSQL بقاعدة `analytics` على host اسمه `warehouse-db` بمستخدم القراءة. من هنا إعداد الكروت من المتصفح؛ تشغيل الخدمات والاختبارات يفضل من التيرمنال. خزّن SQL كل كارت واسم الحقول وخطوات إنشاء اللوحة في docs/dashboard عشان أي شخص يقدر يبنيها من clone جديد.

| الكارت | المصدر وطريقة الحساب |
|---|---|
| إجمالي المقبوض بالجنيه | مجموع paid_minor / 100.0 من order_status |
| طلبات مدفوعة مستنية الشحن | count من fulfillment_backlog |
| المقبوض يوميًا | خط زمني من daily_payments حسب يوم paid_at |
| متوسط وقت الدفع للشحن | متوسط الفترة للطلبات المشحونة، بالدقائق |
| أقدم الطلبات المنتظرة | جدول backlog مرتب بـpaid_at تصاعدي، ويعرض قيمة كل طلب |
| تتبّع طلب | فلتر order_id على كارت تفاصيل الطلب وحالته |

```bash
docker compose up -d metabase
docker compose run --rm toolbox python -m src.simulator pay --order-id LIVE01 --payment-id LIVE01-P1 --status succeeded
```

حدّث اللوحة وسجّل ظهور LIVE01 في قائمة الانتظار. بعد كده نفّذ:

```bash
docker compose run --rm toolbox python -m src.simulator ship --order-id LIVE01
docker compose run --rm toolbox python -m src.checks reconcile --timeout 60
```

**دليل النجاح:** LIVE01 خرج من قائمة الانتظار وبقى shipped، وإجمالي المقبوض فضل زي ما كان بعد الدفع. احفظ لقطة قبل الشحن وبعده. commit: `feat: document live fulfillment dashboard`.

## CP-07 · تجربة توقف وReplay وقياس الأداء

اكتب `scripts/lag.sh GROUP` يعرض lag للـpartitions التلاتة باستخدام consumer-group CLI. واكتب `scripts/replay.sh` يشغّل consumer قصير العمر بـgroup تجريبي جديد يبدأ من earliest ويكتب لنفس الـwarehouse. خُد end offsets قبل البدء، وقف عندها بمهلة، وخلّي الكتابة على المصدر واقفة وقت اختبار الـreplay. خليك داخل فترة احتفاظ Kafka بالأحداث. الاسترجاع هنا بيختبر التكرار؛ مش مطلوب تغيّر offsets بتوع الـconsumer الأساسي.

```bash
docker compose stop consumer
docker compose run --rm toolbox python -m src.simulator batch --orders 100 --seed 42 --run-id outage01
bash scripts/lag.sh orderstream-warehouse-v1
docker compose start consumer
docker compose run --rm toolbox python -m src.checks reconcile --timeout 120
bash scripts/lag.sh orderstream-warehouse-v1
bash scripts/replay.sh
docker compose run --rm toolbox python -m src.checks reconcile --timeout 120
```

| التجربة | إيه الدليل اللي هتحفظه في docs/evidence؟ |
|---|---|
| توقف الـconsumer | lag يزيد أثناء الوقف ثم يرجع صفر بعد الاستئناف، و100 طلب من run outage01 يظهروا في المصدر والوجهة |
| إعادة القراءة | عدد raw events وإجمالي paid_minor قبل وبعد إعادة قراءة نفس الـoffsets متساويين؛ قارِن كمان عدد الصفوف وحالات الطلبات |
| توقف بعد SQL commit | في integration test استخدم نقطة تعطيل تجريبية بعد SQL commit وقبل Kafka commit. شغّل تاني بنفس الـgroup. أثبت إن الرسالة اتقرت تاني ونفس الأثر اتطبق مرة واحدة |
| تعديل وحذف | في fixture مستقل حوّل محاولة pending إلى failed، واحذف محاولة فاشلة. اتحقق إن التعديل والحذف ظهروا في raw وإن الـmart عدّ المحاولات النشطة بس |
| وصول بترتيب مختلف | اختبر معالجة دفعة قبل وصول طلبها في staging، ثم وصول الطلب واختفاء فرق المطابقة |
| اختبار حمل | نفّذ batch جديد بعدد معروف، زي 1000 طلب. سجّل عدد **أحداث CDC الفعلية**، مدة التجربة، ومدة تصفير lag والـp50/p95 للتأخر |

**تعريف القياس:** أثناء تشغيل مستقر وبعد الـsnapshot، استخدم `raw.received_at - source.ts_ms` بعد تحويل الاثنين إلى UTC، واستبعد snapshot وtombstones واختبار التوقف. ده تقدير لزمن وصول تغيير المصدر للـconsumer عند إدخاله في raw. سجّل القيم بالمللي ثانية على نفس الجهاز واذكر حدود دقة الساعة. احسب throughput بقسمة عدد أحداث التشغيل المختار على المدة من بدء التوليد لحد وصول آخر حدث للوجهة. اعزل التشغيل بـrun_id مرتبط بالمفاتيح أو سجل أول وآخر offsets لكل topic. سجّل مواصفات الجهاز والإصدارات وأمر إعادة القياس. احتفظ بالأرقام الفعلية حتى لو متواضعة.

**دليل النجاح:** ملف نتائج فيه القيم قبل وبعد، ونتيجة المطابقة، وطريقة إعادة القياس. commit: `test: verify outage recovery replay and streaming latency`.

## CP-08 · تجربة المراجع من clone جديد وتجهيز البورتفوليو

1. اكتب `scripts/bootstrap.sh` يبدأ قواعد البيانات وKafka وConnect، ينتظر الصحة، يطبق SQL، يسجّل الـconnector، ينتظر RUNNING، ثم يشغّل الـconsumer وMetabase. حط timeout لكل انتظار. يخرج برسالة تشخيص لو خطوة فشلت، وتكراره على stack شغال يحافظ على البيانات.
2. اكتب `scripts/smoke.sh` يشغّل F01 ويتأكد إن المطابقة والأرقام المرجعية اتحققت. اكتب `scripts/test.sh` يشغّل unit tests داخل صورة المشروع. اجعل GitHub Actions يعمل checkout وbuild وunit وsmoke على runner نظيف مع `.env` تجريبي من `.env.example`. الـCI يقدر يسيب واجهة Metabase مقفولة لو الاختبار بيتحقق بـSQL. أظهر logs عند الفشل.
3. اكتب الـREADME بالإنجليزي. أول شاشة فيها السؤال، GIF قصير، وطريقة التشغيل. بعدها المعمارية، عقود البيانات، اختبارات الفشل، جدول الأداء، حدود الإصدار، وتعريف المقاييس. أضف ملفات SQL للوحة، واذكر خطوات الـUI المطلوبة بعد التشغيل.
4. اعمل commit لتغييراتك، واقفل تشغيل النسخة الأصلية بـ`docker compose stop` عشان منافذ 3000 و8083 تبقى متاحة. اختبر النسخة الجديدة محليًا بالأوامر تحت. اتأكد إن اسم مشروع Compose متغيّر وإن volumes مش متسمّية بأسماء global ثابتة؛ كده تجربة البداية النظيفة تشتغل ببيانات مستقلة.
5. من نسخة التجربة اتبع Quickstart حرفيًا، افتح اللوحة وابنِ الكروت من التوثيق. سجّل أي خطوة ناقصة وأصلحها في الريبو الأصلي. لو الـQuickstart اتغيّر عيد اختباره من نسخة نظيفة. استخدم `docker compose stop` في نسخة التجربة لما تخلص.

```bash
# من جذر المشروع الأصلي بعد commit
docker compose stop
review_dir=$(mktemp -d)
git clone --local --branch build/orderstream-v1 . "$review_dir/orderstream-review"
cd "$review_dir/orderstream-review"
export COMPOSE_PROJECT_NAME=orderstream_review_$(date +%s)
cp .env.example .env
bash scripts/bootstrap.sh
bash scripts/test.sh
bash scripts/smoke.sh
docker compose ps
```

**ديمو مقترح في 90 ثانية:** افتح فلتر order_id جديد. أنشئ طلب وادفعه؛ اعرض وصوله للـbacklog. اشحنه وحدّث اللوحة. افتح نتيجة الـreplay واعرض نفس الإجمالي قبل وبعد. اختم بـcommit SHA اللي يقدر المراجع يعيد التجربة عنده.

**صياغة CV بعد القياس:** “Built an end-to-end PostgreSQL CDC pipeline with Debezium, Kafka, Python, and SQL to track order payments and fulfillment. Processed [N] change events at [X] events/s with [Y] ms p95 ingestion latency in a local benchmark. Verified recovery and replay with zero reconciliation differences in the tested workload.” استبدل كل قوس بالنتيجة اللي سجلتها واحذف أي ادعاء لسه ما اتقاسش.

**دليل النجاح:** clone جديد ينجح من أول مرة باتباع الـREADME، وكل صورة ورقم ليهم مصدر من تجربتك. commit: `docs: publish reproducible quickstart and demo evidence`.

## CP-09 · دمج الشغل ورفعه على GitHub

ارجع للتيرمنال أو الفولدر الأصلي. راجع إن كل مرحلة اتوثقت، وإن مفيش credentials أو ملفات تشغيل أو بيانات شخصية ضمن تاريخ الـcommits. الأمر `git ls-files -- .env` المفروض يرجع فاضي. عند المراجعة، لو فيه secret اتسجل قبل كده عالجه محليًا وغيّره قبل النشر. نفّذ أوامر النشر وقت ما تبقى جاهز إن الريبو يبقى Public للبورتفوليو.

```bash
cd ~/projects/orderstream-cdc
git status --short --branch
git ls-files -- .env
git log --oneline --decorate -12
git diff --stat main...build/orderstream-v1
git switch main
git merge --ff-only build/orderstream-v1
gh auth status
```

لو GitHub CLI محتاج تسجيل دخول شغّل `gh auth login` واختار حسابك. راجع إن الاسم متاح وإن `git remote -v` فاضي في مسار الـlocal-first. الأمر التالي بينشئ الريبو البعيد ويرفع main مرة واحدة:

```bash
gh repo create orderstream-cdc --public --source=. --remote=origin --push --description "Real-time order and payment tracking with PostgreSQL CDC, Kafka, and Python"
git remote -v
git ls-remote origin refs/heads/main
git rev-parse HEAD
gh run list --branch main --limit 3
```

لو أنت بالفعل أنشأت **ريبو فاضي** على حسابك بنفسك، استخدم `git remote add origin https://github.com/YOUR_USERNAME/orderstream-cdc.git` ثم `git push -u origin main` بدل أمر الإنشاء. استبدل YOUR_USERNAME بحسابك. لو البعيد فيه commits، افحص التاريخين الأول.

قارن SHA المحلي بالبعيد، ثم استخدم `gh run watch RUN_ID --exit-status` بعد استبدال RUN_ID بالرقم من القائمة. لو الـCI وقع، اعرض `gh run view RUN_ID --log-failed` وأصلح الخطوة واعمل commit وpush وراجع التشغيل الجديد. بعد النجاح:

```bash
git tag -a v1.0.0 -m "OrderStream portfolio release"
git push origin v1.0.0
gh repo view --json url --jq .url
```

افتح الرابط، راجع عرض الـREADME والصور، واعمل Pin للريبو في بروفايلك. استخدم نفس الرابط في الـCV والبورتفوليو. **دليل النجاح النهائي:** رابط عام، main عند نفس commit اللي اختبرته، CI أخضر، tag منشور، وديمو يشتغل باتباع التعليمات.

## لو حاجة وقفت

| العرض | أول حاجة تفحصها | الخطوة بعدها |
|---|---|---|
| Connector في FAILED | status endpoint وحقل trace و`docker compose logs --tail 80 connect` | راجع اسم الخدمة، صلاحيات publication/slot، وwal_level. بعد الإصلاح أعد تشغيل الـtask وتأكد من RUNNING. |
| فيه topics بس مفيش بيانات | هل الجدول ضمن publication وtable.include.list؟ وهل الـtransaction عملت commit؟ | جرّب طلب جديد بـID مميز واقرأ sample مع offset مناسب. |
| الـconsumer شغّال والـdashboard ثابتة | افحص lag ثم آخر raw row ثم mart.order_status لنفس الـID | لو الـmart صحيح راجع فلتر اللوحة والـrefresh واتصال قاعدة analytics. |
| المقبوض أعلى من المتوقع | راجع عدد الصفوف لكل order_id وعدد محاولاته | جمّع المدفوعات قبل الربط، استبعد الفاشلة والمحذوفة، وأعد فحص F01. |
| بعد restart الداتا اختفت | اسم Compose project وvolumes والاتصال المقروء | رجّع نفس اسم المشروع والـvolumes المستخدمة. أمر الإيقاف المعتاد هو docker compose stop. |
| الاختبار بيقارن بدري | راجع هل المولّد خلص، وحالة الـconnector والـconsumer والـlag | انتظر التطابق بمهلة. lag صفر وحده مش كفاية لو آخر تغييرات المصدر لسه موصلتش Kafka. |

## سجل المتابعة — انسخه إلى docs/PROGRESS.md

| المرحلة | الحالة | دليل القبول اللي هيتسجّل |
|---|---|---|
| CP-00 · Repo | ☐ | اسم الفرع + أول commit |
| CP-01 · Infra | ☐ | الخدمات + plugin + logical |
| CP-02 · Source | ☐ | أرقام F01 بعد تشغيلين |
| CP-03 · CDC | ☐ | حالة task + مثال r وc |
| CP-04 · Consumer | ☐ | raw/current + restart |
| CP-05 · Marts | ☐ | أرقام F01 + reconciliation |
| CP-06 · Dashboard | ☐ | صورتان لتغيّر الحالة |
| CP-07 · Reliability | ☐ | lag + replay + قياس فعلي |
| CP-08 · Portfolio | ☐ | clone مستقل + smoke + README |
| CP-09 · GitHub | ☐ | URL + SHA + CI + tag |

**بعد كل جلسة** سجّل التاريخ، الفرع، آخر commit ناجح (تقدر تكتبه في تسليم الجلسة بعد الـcommit)، أوامر الفحص ونتيجتها، أي عطل لسه مفتوح، وأول خطوة جاية. لو رجعت بعد فترة ابدأ بـ`git status --short --branch` و`git log -1 --oneline` ومراجعة PROGRESS. استخدم `git add` بمسارات المرحلة وراجع `git diff --cached --stat` قبل كل commit.

## أول رسالة تبعتها في شات التنفيذ

> أنا عمرو. ده ملف الـMaster Plan لمشروع OrderStream CDC. هنشتغل زي مشروع رواد من التيرمنال على Windows باستخدام WSL2 وDocker Desktop. اقرأ الخطة وحدد إحنا فين من docs/PROGRESS.md لو موجود. لو بداية جديدة ابدأ بـCP-00 بس. اديني الأوامر بالترتيب، وقولّي أفتح أنهي terminal وأكون في أنهي فولدر. وقت كتابة ملفات اديني محتواها الكامل وأوامر إنشائها. بعد كل مجموعة أوامر قولّي إيه المخرجات المهمة اللي أبعتها. شخّص أي خطأ من المخرجات قبل ما نكمّل. ما تعلّمش على مرحلة غير لما دليلها ينجح. في نهاية المرحلة اديني commit وتسليم صغير أرجع بيه للشات الرئيسي. هنرفع على GitHub في CP-09 بعد ما الديمو والاختبارات يخلصوا.

## مراجع التنفيذ الرسمية

- إعداد logical decoding والـsnapshot والـpublication وحقول الأحداث. [Debezium PostgreSQL Connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- ترتيب الإقلاع وانتظار صحة الخدمات. [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- سلوك commit وإدارة offsets في عميل Python. [Confluent Kafka Python API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html)
- إنشاء الريبو البعيد من مشروع موجود. [GitHub CLI – gh repo create](https://cli.github.com/manual/gh_repo_create)
