
# AppFolio Connector — Connector Discovery

**Дата discovery:** 2026-08-22
**Статус:** Ярусы 1-3 пройдены (веб-исследование официальной документации AppFolio
Reports API v2, реверс-инжиниринг Database API v0 через открытые source — AppFolio не
публикует единый публичный dev-портал, оба API документируются только внутри уже
существующего аккаунта AppFolio Property Manager). §6 (решение по объёму) НЕ требует
отдельного вопроса Владу — Влад заявил объём с первого сообщения по этому коннектору
("разработай это приложение в максимальной форме со всеми доступными функциями с их
стороны и всеми возможными функциями внутри нашего приложения для повышения
эффективности"), что по `CONNECTOR_DISCOVERY_STANDARD.md` Шаг 5 действует как уже
данный ответ. Берём Ярус 1 + Ярус 2 + Ярус 3.

---

## 1. Целевой сервис и источники

**AppFolio Property Manager** — облачная SaaS-платформа управления недвижимостью
(property management) для управляющих компаний: жилая недвижимость, коммерческая,
студенческое жильё, HOA/community associations. Покрывает полный операционный цикл:
объекты и юниты, лизинг (заявки → лизы → продления), бухгалтерия (GL, счета, платежи,
депозиты), обслуживание (work orders, vendor dispatch), владельцы (owner statements,
distributions), жители/арендаторы (порталы, обращения). В портфеле Imperal нет ни
одного специализированного property-management коннектора — ближайшие по духу
(Cin7 Core — inventory backend, Shopify — e-commerce) не покрывают этот вертикальный
домен вообще.

Ключевая особенность AppFolio, отличающая её от большинства других коннекторов
портфеля: **у AppFolio НЕТ единого публичного developer-портала с self-serve
регистрацией приложения**, в отличие от Shopify Partners/HubSpot Developer/CircleCI. Оба
API AppFolio запрашиваются и включаются ВНУТРИ уже существующего аккаунта AppFolio
Property Manager самим клиентом (владельцем аккаунта), а не через отдельную
dev-регистрацию. Это прямое следствие для UX подключения (см. §2.1 ниже).

Источники (собраны 2026-08-22, т.к. официальный dev-портал недоступен для
анонимного/непривилегированного доступа):
- `gist.github.com/omnimaxxing/2b016c518b4063fd536549b12694b7b7` — зеркало официальной
  OpenAPI-документации Reports API v2 (полный список из 137 report resources,
  request/response схемы, аутентификация, rate limits, пагинация, коды ошибок) —
  скопировано из реального Redoc-рендера AppFolio, максимально надёжный источник для
  Reports API.
- `github.com/NightSquawk/appfolio-mcp-server` (README) — открытый MCP-сервер,
  сторонний, но с точным разбиением категорий и количества эндпоинтов обоих API
  (Reports API 137 + Database API 156), явно называет обе пары credentials по именам
  переменных окружения.
- `github.com/jeremylongshore/claude-code-plugins-plus-skills` (AppFolio Stack skill) —
  подтверждает модель Basic Auth для Stack API и структуру `/properties` эндпоинта.
- `www.appfolio.com/stack/partners/api`, `appfolio.com/stack/become-a-partner` —
  официальные страницы AppFolio Stack (см. Критично п.2 — ОТДЕЛЬНЫЙ продукт).
- `rexautomaton.com/blog/appfolio-api-integration-guide-and-limits` — независимый обзор
  подтверждает: нет публичного base URL/auth spec без входа в аккаунт, оба API
  плано-зависимы (plan-gated).
- `help.expirationreminder.com/appfolio`, `support.meetelise.com` — сторонние
  интеграторы, независимо подтверждающие путь получения credentials (Account Settings
  → API Settings) и терминологию "Developer ID" для Database API.

---

## 2. Критично по этому приложению

1. **ДВА РАЗНЫХ API С РАЗНЫМИ КРЕДАМИ — легко перепутать, коннектор должен явно
   развести их в UI и в схемах.**
   - **Reports API v2** — `https://{vhost}.appfolio.com/api/v2/reports/{report_name}.json`,
     HTTP Basic Auth (**Client ID** + **Client Secret**), получаются в
     AppFolio Property Manager: account name dropdown → General Settings → Manage API
     Settings → **Reports API Credentials** tab → Generate New Credentials.
     READ-ONLY. Возвращает данные преднастроенных отчётов (список записей), метод POST
     с телом-фильтром (даты, свойства, статусы и т.п.).
   - **Database API v0** — отдельный базовый хост, отдельная пара credentials:
     **Developer ID** + Basic Auth **Client ID/Secret** (API Credentials → Basic Auth
     tab). READ И WRITE — 156 эндпоинтов, прямой CRUD по объектам (properties, units,
     leases, tenants, owners, vendors, work orders, bills, etc.), а не преднастроенные
     отчёты.
   - Коннектор должен хранить ОБЕ пары кредов раздельно на одно соединение (пользователь
     может иметь доступ только к одному из двух API, в зависимости от того, что включено
     на его аккаунте) — форма подключения с явными раздельными секциями/полями, а не
     единым "API key".
2. **НАЗВАНИЕ-ЛОВУШКА: "AppFolio Stack"** (`appfolio.com/stack`) — это СОВЕРШЕННО ОТДЕЛЬНЫЙ
   партнёрский продукт: публичный marketplace приложений внутри AppFolio + программа
   для listed-партнёров (JWS-подписанные вебхуки, см.
   `github.com/appfolio/stack-webhook-jws-examples`), требующая отдельной заявки
   (`appfolio/stack/become-a-partner`) и ревью AppFolio, чтобы попасть в маркетплейс их
   клиентов. Наш коннектор строится ИСКЛЮЧИТЕЛЬНО на Reports API v2 + Database API v0
   (BYOK — пользователь подключает свой собственный аккаунт), а НЕ на Stack partner
   integration — это отдельная программа с отдельным one-off заявочным процессом
   Imperal-как-компании к AppFolio, вне охвата одного коннектора. Явно зафиксировать
   этот вырез, чтобы не создавать путаницу с "AppFolio Stack Usage" (это существующий
   report resource в Reports API v2, просто отчёт по использованию Stack-приложений —
   не сама интеграция).
3. **НЕТ self-serve публичного dev-портала.** Оба вида credentials генерируются ВНУТРИ
   уже существующего аккаунта AppFolio (клиент должен САМ быть подписчиком AppFolio
   Property Manager и иметь права администратора счёта, чтобы увидеть вкладки Manage API
   Settings). Это отличается от типичного OAuth-провайдера (Google/Slack/HubSpot Public
   App) — коннектор ближе по модели к Cin7 Core/MuleSoft (готовые пары кредов,
   вставляемые пользователем), но с ДВУМЯ независимыми парами вместо одной.
4. **Оба API — HTTP Basic Auth, не OAuth.** Ни один из двух API не имеет
   authorization_code/redirect-флоу. Простой BYOK-паттерн: пользователь вставляет
   готовые строки, коннектор шлёт их как Basic Auth заголовок на каждый запрос. Нет
   refresh token, нет expiry, нет redirect-callback — упрощает архитектуру относительно
   Clio/DocuSign (см. рабочую память — там нужен был hand-rolled OAuth).
5. **Reports API v2 — 137 report resources**, сгруппированных по 11 категориям:
   Financial (34), Property & Unit (19), Tenant (13), Leasing (16), Maintenance &
   Workflow (12), Association/HOA (16), Registers & Transactions (9), Owner (6), Vendor
   (5), Rent Roll (5), Other (2). Каждый отчёт — свой JSON resource path (например
   `purchase_order.json`, `rent_roll.json`, `work_order_report.json`,
   `delinquency_as_of.json`, `balance_sheet.json`) и опциональное тело-фильтр (даты,
   свойства). Мигрировано с V1 на V2 — V2 единственная поддерживаемая версия для новых
   интеграций (есть отдельная официальная статья "Migrating from V1 to V2", разницы не
   в скоупе, а в формате пагинации/фильтров — использовать только V2).
6. **Database API v0 — 156 эндпоинтов** по 8 категориям: Properties (40), Maintenance
   (29), Leasing (20), People (21), Accounting (30), Community Associations (12),
   Corporate Accounting (2), Custom Fields (1), System (1). Разбивка по HTTP-методам
   (по независимому источнику): 58 GET (read), 98 write (55 POST / 33 PATCH / 4 PUT /
   6 DELETE) — то есть Database API реально поддерживает полный CRUD-цикл по основным
   объектам (properties, units, leases, tenants, owners, vendors, work orders, bills,
   GL entries), а не только справочное чтение.
7. **Rate limiting — задокументирован на уровне Reports API v2 (429 Too Many
   Requests), но конкретная числовая цифра лимита НЕ раскрыта публично** (в отличие от
   Cin7 Core, где официально "60/мин"). Официальная рекомендация — "regulate or stagger
   the rate of your requests"; отдельно упомянут `next_...` эндпоинт с иным лимитом
   (вероятно эндпоинт продолжения пагинации). Коннектор должен реализовать
   консервативный экспоненциальный backoff на 429 без предположения о точном числе
   (нельзя закладывать "60/мин" как для Cin7 Core — это НЕ подтверждённая для AppFolio
   цифра).
8. **Reports API v2 — пагинация через параметр в теле запроса + признак `next_page`
   (по аналогии), точный формат уточняется на этапе Дизайна прямым обращением к схеме
   ответа каждого отчёта** (в отличие от Cin7 Core, где формат `Page`/`Limit` одинаков
   для всех списков — у AppFolio на уровне Reports API это может отличаться по отчётам,
   т.к. каждый отчёт — отдельный OpenAPI-путь со своей схемой).
9. **Development/Test окружение отсутствует.** Ни один найденный источник не упоминает
   sandbox/test-аккаунт AppFolio — все запросы идут против ЖИВОГО прод-аккаунта клиента.
   Это повышает риск для write-операций Database API v0 (создание/изменение реальных
   properties/leases/bills) — коннектор должен явно предупреждать о необратимости
   write-действий в docstring/UI, аналогично паттерну "cannot be undone" у других
   BYOK-коннекторов, работающих без sandbox (Shopify, HubSpot).
10. **Plan-gating — доступ к каждому из двух API зависит от тарифного плана клиента
    AppFolio**, независимо друг от друга. Коннектор должен корректно обрабатывать
    ситуацию "у пользователя есть Reports API, но нет Database API" (или наоборот) —
    не считать оба доступными по умолчанию, проверять оба набора кредов отдельно на
    этапе `connect_appfolio`, явно репортить, какой из двух активен.

---

## 3. Карта возможностей (направление на каждую)

| Домен | Возможность | Ingress/Egress/Both | Комментарий |
|---|---|---|---|
| Reports — Financial | balance_sheet, income_statement, aged_payables/receivables, budget vs actual, bill_detail | Ingress | 34 отчёта, ядро бухгалтерской отчётности |
| Reports — Property & Unit | property_directory, unit_directory, amenities_by_property, vacancy | Ingress | 19 отчётов, справочный слой объектов |
| Reports — Tenant | tenant_directory, tenant_ledger, security_deposit | Ingress | 13 отчётов |
| Reports — Leasing | lease_expiration, applicant_screening_summary, move_in/move_out | Ingress | 16 отчётов |
| Reports — Maintenance & Workflow | work_order_report, vendor_performance | Ingress | 12 отчётов |
| Reports — Association/HOA | board_of_directors, dues_roll, homeowner_delinquency, fund_balance_sheet | Ingress | 16 отчётов — HOA/community associations вертикаль |
| Reports — Registers & Transactions | bank register, transaction detail | Ingress | 9 отчётов |
| Reports — Owner | owner_statement, owner_directory | Ingress | 6 отчётов |
| Reports — Vendor | vendor_directory, 1099 preparation | Ingress | 5 отчётов |
| Reports — Rent Roll | rent_roll, rent_roll_summary | Ingress | 5 отчётов — один из самых востребованных отчётов индустрии |
| Reports — Other | appfolio_stack_usage, misc | Ingress | 2 отчёта |
| Database — Properties | list/get/create/update properties, units | Both | 40 эндпоинтов, ядро каталога объектов |
| Database — Leasing | list/get/create/update leases, lease charges, renewals | Both | 20 эндпоинтов |
| Database — People | tenants, owners, vendors, contacts CRUD | Both | 21 эндпоинт |
| Database — Maintenance | work orders (create/update/dispatch/close), vendor assignment | Both | 29 эндпоинтов, операционное ядро для тех.обслуживания |
| Database — Accounting | GL entries, bills, payments, deposits | Both | 30 эндпоинтов |
| Database — Community Associations | HOA-специфичные сущности (assessments, violations) | Both | 12 эндпоинтов |
| Database — Corporate Accounting | межкорпоративные проводки | Both | 2 эндпоинта |
| Database — Custom Fields | чтение/запись пользовательских полей | Both | 1 эндпоинт |
| Database — System | статус/health системный эндпоинт | Ingress | 1 эндпоинт |
| AppFolio Stack (партнёрская программа) | listing в маркетплейсе AppFolio, JWS webhooks | not applicable | Отдельный продукт, вне охвата — см. Критично п.2 |

## 4. Ярус 1 — Ключевые функции (P0)

1. `connect_appfolio` / `disconnect_appfolio` / `list_connections` — раздельные поля для
   Reports API (vhost + client_id + client_secret) и Database API (developer_id +
   client_id + client_secret), оба опциональны на входе, но хотя бы один обязателен;
   проверка каждой заполненной пары лёгким запросом (`/api/v2/reports/property_directory.json`
   для Reports, `GET /properties?limit=1` для Database)
2. `run_report` — универсальный вызов любого из 137 отчётов Reports API по
   `report_name` + опциональные фильтры (даты, property_ids)
3. `list_available_reports` — статический справочник всех 137 report resource names по
   категориям (значение прямо из этого discovery), чтобы пользователь/LLM мог выбрать
   отчёт по-имени без похода во внешнюю документацию
4. `list_properties` / `get_property` / `create_property` / `update_property`
5. `list_units` / `get_unit` / `update_unit`
6. `list_leases` / `get_lease` / `create_lease` / `update_lease`
7. `list_tenants` / `get_tenant` / `create_tenant` / `update_tenant`
8. `list_owners` / `get_owner`
9. `list_vendors` / `get_vendor` / `create_vendor`
10. `list_work_orders` / `get_work_order` / `create_work_order` / `update_work_order`
11. `get_rent_roll` (прямой шорткат к самому востребованному отчёту без похода через
    generic `run_report`)

## 5. Ярус 2 — Полное покрытие

| Возможность | Статус | Причина/триггер |
|---|---|---|
| Все 137 report resources доступны через `run_report` + `list_available_reports` | included | Универсальный вызов покрывает 100% Reports API без явного tool на каждый отчёт |
| Прямые шорткаты для топ-5 самых используемых отчётов (rent_roll, balance_sheet, aged_receivables, work_order_report, owner_statement) | included | Убирает необходимость помнить точное имя report_name для самых частых кейсов |
| Properties/Units полный CRUD (Database API, 40 эндпоинтов) | included | Ядро операционного домена |
| Leasing полный цикл: заявки → лизы → charges → renewals → move-out (20 эндпоинтов) | included | Основной операционный workflow property management |
| People: tenants/owners/vendors/contacts полный CRUD (21 эндпоинт) | included | CRM-слой |
| Maintenance: work orders создание/диспетчеризация/закрытие, vendor assignment (29 эндпоинтов) | included | Явно заявленный максимум — тех.обслуживание один из крупнейших операционных доменов |
| Accounting: bills, payments, deposits, GL entries чтение/запись (30 эндпоинтов) | included | Полная бухгалтерская интеграция |
| Community Associations (HOA): assessments, violations (12 эндпоинтов) | included | Отдельная вертикаль AppFolio, явно заявлен максимум |
| Custom Fields чтение/запись | included | Расширяемость данных клиента |
| Corporate Accounting (2 эндпоинта) | included | Полнота охвата Database API |
| System health эндпоинт | included | Диагностика подключения |
| AppFolio Stack partner listing/marketplace | not applicable | Отдельная программа, вне охвата коннектора — см. Критично п.2 |
| Sandbox/test-режим | not applicable | AppFolio не предоставляет sandbox — работа только с прод-данными клиента |

## 6. Ярус 3 — Функции на нашей стороне (value-add)

- **`audit_portfolio_health`** — агрегирующий отчёт: вакантные юниты, просроченные
  work orders, лизы с истекающим сроком в ближайшие 30/60/90 дней, delinquency
  снапшот — одним вызовом вместо ручного прохода по нескольким отдельным отчётам
  (по аналогии с `audit_inventory_health` у Cin7 Core / `audit_store_health` у
  Shopify/WordPress Hub)
- **`get_lease_expiration_report`** — value-add обёртка над Database API leasing
  эндпоинтами: сортированный список лизов, истекающих в заданном окне, с контактами
  арендаторов — быстрее, чем поход через generic `run_report` + фильтрация вручную
- **`get_vacancy_snapshot`** — агрегирует Properties + Units, чтобы вернуть текущий
  % вакансии по портфелю/по объекту одним вызовом
- **`bulk_update_work_orders`** — explicit батч по id-списку (1-100) поверх
  Database API, которое принимает один work order за вызов — тот же паттерн, что
  `apply_bulk_*` у WordPress Hub / `bulk_update_products` у Cin7 Core
- **rate-limit aware retry** на уровне HTTP-клиента коннектора с консервативным
  экспоненциальным backoff на 429 (без предположения конкретной цифры лимита — см.
  Критично п.7) — чтобы многошаговые операции (создание лиза + charges + документов)
  не падали при первом же троттлинге
- **`explain_report_fields`** — читает описание конкретного report_name из встроенного
  справочника (не делает живой запрос) и объясняет пользователю/LLM, какие фильтры
  этот отчёт принимает, прежде чем тратить реальный вызов на угадывание параметров

## 7. Решение по объёму этого захода

Влад заявил объём явно первым же сообщением по этому коннектору: "разработай это
приложение в максимальной форме со всеми доступными функциями с их стороны и всеми
возможными функциями внутри нашего приложения для повышения эффективности". По
`CONNECTOR_DISCOVERY_STANDARD.md` Шаг 5 (исключение) это действует как уже данный
ответ — берём **Ярус 1 + Ярус 2 + Ярус 3** без дополнительного вопроса. Переходим сразу
к Фазе 3 (Дизайн) и Фазе 4 (Разработка).
