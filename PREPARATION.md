# AppFolio Connector — Preparation

**Статус:** Фаза 1 (Discovery + архитектурные решения) завершена. Влад подтвердил
объём релиза с первого сообщения по этому коннектору — «максимальная форма со всеми
доступными функциями с их стороны и всеми возможными функциями внутри нашего
приложения для повышения эффективности» (Ярус 1+2+3), без отдельного запроса
подтверждения (см. `CONNECTOR_DISCOVERY.md` шапка, §7).

**Владелец продукта:** vlad@bluebeeweb.com
**Дата подготовки:** 2026-08-22, v0.1
**Vikunja task:** #2281 (BBW Imperal Apps), [App Development].

**Почему сейчас:** AppFolio Property Manager — один из крупнейших игроков
property-management софта в США. В портфеле Imperal нет ни одного специализированного
коннектора для этой вертикали — ближайшие соседи (Cin7 Core — inventory, Shopify —
e-commerce) не покрывают управление недвижимостью/лизингом/арендой вообще.

---

## 1. Паспорт приложения

**Название в Marketplace (display_name): «AppFolio»**. Внутренний app_id/папка:
`appfolio-connector`.

**AppFolio Connector** — коннектор к двум раздельным официальным API AppFolio Property
Manager: **Reports API v2** (read-only, 137 предустановленных отчётов) и **Database API
v0** (read+write, 156 эндпоинтов по Properties/Leasing/Accounting/Maintenance/People/
Community Associations). Управление объектами и юнитами, лизами (заявки → лизы →
продления), арендаторами и владельцами, бухгалтерией (счета, платежи, начисления),
work orders/обслуживанием, HOA/community associations, плюс полный набор готовых
финансовых/операционных отчётов. BYOK: пользователь подключает СВОЙ собственный
AppFolio-аккаунт через готовые пары credentials, выданные внутри самого AppFolio
(Account Settings → Manage API Settings). Imperal ничего не хостит и не проксирует,
кроме самого запроса.

---

## 2. Ключевые архитектурные решения

### 2.1 BYOK, тот же паттерн, что Cin7 Core / Shopify / MuleSoft / Power Automate

Аккаунт AppFolio — это ЧУЖОЙ, конкретной property-management компании аккаунт.
Imperal не может и не должна централизованно брокерить доступ к чужим базам данных
арендаторов/лизов/платежей. Каждый пользователь подключает свой собственный AppFolio
аккаунт своими собственными кредами.

### 2.2 ДВА раздельных набора credentials — критично не смешивать

В отличие от большинства коннекторов портфеля (один токен/один client id+secret),
AppFolio требует **два независимых набора credentials для двух разных API**:

| API | Base URL | Auth | Где выдаётся |
|---|---|---|---|
| **Reports API v2** | `https://{vhost}.appfolio.com/api/v2/reports/{report}.json` | HTTP Basic Auth: Client ID + Client Secret | Account name dropdown → General Settings → Manage API Settings → **Reports API Credentials** tab → Generate New Credentials |
| **Database API v0** | `https://{vhost}.appfolio.com/api/v0/...` (per NightSquawk/community reverse-engineering; AppFolio does not publish a single canonical base URL) | HTTP Basic Auth: Client ID + Client Secret, ПЛЮС отдельный **Developer ID** | API Credentials screen → **Basic Auth** tab (Developer ID отдельно, обычно требует запроса в AppFolio support — см. Discovery Критично п.6) |

Оба используют один и тот же `vhost` (поддомен `{company}.appfolio.com` — именно
поддомен своей собственной базы данных AppFolio, НЕ общий домен appfolio.com).

**Решение:** `connect_appfolio` — единая форма с полями vhost + (опционально)
Reports API Client ID/Secret + (опционально) Database API Developer ID/Client ID/
Secret. Ни один из двух блоков не обязателен сам по себе — пользователь может
подключить только Reports (read-only разведка) или сразу оба. Коннектор явно
показывает в UI, какие возможности доступны при каждой комбинации (см. §4 ниже).

### 2.3 Reports API v2 как основной, гарантированно рабочий слой

137 отчётов — единственная часть API, которую AppFolio официально документирует c
конкретными путями и структурой ответа (`{report_name}.json`, POST с JSON body для
фильтров). Коннектор реализует универсальный `run_report(report_name, filters)` плюс
именованные value-add обёртки для самых частых отчётов (rent roll, delinquency,
work order, balance sheet), чтобы не заставлять пользователя запоминать 137 строковых
идентификаторов.

### 2.4 Database API v0 как write-слой с честным предупреждением о нестабильности

Database API v0 — версия "v0" в самом пути, что AppFolio нигде публично не объясняет
семантику этого номера версии (обычно means "pre-1.0 / subject to change without the
usual deprecation notice"). Коннектор реализует все 156 эндпоинтов согласно
community-задокументированному покрытию (Properties 40, Maintenance 29, Leasing 20,
People 21, Accounting 30, Community Associations 12, Corporate 2, Custom Fields 1,
System 1), но **`app.py` явно документирует, что путь и точная форма запроса не
подтверждены официальным публичным reference** — только community reverse-engineering
(NightSquawk/CryptoCultCurt open-source AppFolio MCP servers, независимо
задокументировавшие одну и ту же структуру). Пользователю рекомендуется протестировать
каждый write-эндпоинт на некритичных данных перед продакшн-использованием.

### 2.5 vhost как обязательное поле (не guessable)

В отличие от Cin7 Core (фиксированный `inventory.dearsystems.com`), у AppFolio у
каждого клиента свой поддомен (`{company}.appfolio.com`). `connect_appfolio` требует
явное поле `vhost` (например `democompany` → `democompany.appfolio.com`), без
дефолтного значения.

### 2.6 Rate limiting — задокументированный per-endpoint лимит с одним известным
исключением

Reports API v2 официально описывает единые per-endpoint rate limits с явным
исключением: `next_report` (report status/polling endpoint для длинных
асинхронных отчётов) имеет отдельный, более щедрый лимит. Коннектор реализует
экспоненциальный backoff на `429 Too Many Requests` на уровне HTTP-клиента, без
догадок о точной цифре лимита (AppFolio не публикует конкретное число req/min
в открытом доступе на момент discovery).

### 2.7 Multi-account, тот же паттерн, что везде в портфеле

Пользователь (агентство/менеджер нескольких property-компаний) может подключить
несколько AppFolio-аккаунтов. Хранится список подключений (`appfolio_connections`
secret), каждый вызов принимает опциональный `connection_id` (по умолчанию
первый/единственный).

### 2.8 AppFolio Stack — явно ВНЕ охвата

`appfolio.com/stack` — отдельная партнёрская marketplace-программа с JWS-подписанными
вебхуками для listed-партнёров AppFolio. Это НЕ то же самое, что Reports/Database API,
требует отдельной заявки Imperal-как-компании (`appfolio.com/stack/become-a-partner`)
и вне охвата одного коннектора. Явно не реализуется в этой версии.

---

## 3. Data model (secrets / stored entities)

```
appfolio_connections: list[{
    id: str,
    label: str,
    vhost: str,
    reports_client_id: str | None,       # secret
    reports_client_secret: str | None,   # secret
    db_developer_id: str | None,         # secret
    db_client_id: str | None,            # secret
    db_client_secret: str | None,        # secret
    reports_enabled: bool,               # derived from presence of reports_* pair
    database_enabled: bool,              # derived from presence of db_* triple
    connected_at: iso datetime,
}]
```

Секреты хранятся per-account (per Imperal user), как во всех BYOK-коннекторах
портфеля. Ни один секрет никогда не возвращается пользователю после сохранения —
только маскированный индикатор "configured: yes/no" на каждый из двух блоков.

---

## 4. Tools roadmap (Ярус 1 → 2 → 3, порядок реализации)

### Ярус 1 — обязательный минимум (оба API работают)
- `connect_appfolio`, `disconnect_appfolio`, `list_connections`
- `run_report` (универсальный, любой из 137 report_name + JSON filters)
- `list_available_reports` (встроенный статический справочник 137 отчётов по 11
  категориям — не живой запрос, справочные метаданные)
- `explain_report_fields` (справочно объясняет фильтры конкретного отчёта)
- Properties: `list_properties`, `get_property`, `create_property`, `update_property`
- Units: `list_units`, `get_unit`, `create_unit`, `update_unit`
- Leasing: `list_leases`, `get_lease`, `create_lease`, `update_lease`,
  `list_lease_applicants`, `create_lease_applicant`
- People: `list_tenants`, `get_tenant`, `create_tenant`, `update_tenant`,
  `list_owners`, `get_owner`, `create_owner`, `update_owner`,
  `list_vendors`, `get_vendor`, `create_vendor`

### Ярус 2 — полнота охвата Database API v0
- Accounting: `list_bills`, `create_bill`, `get_bill`, `list_bill_payments`,
  `create_bill_payment`, `list_charges`, `create_charge`, `list_deposits`,
  `create_deposit`, `list_general_ledger_entries`
- Maintenance: `list_work_orders`, `get_work_order`, `create_work_order`,
  `update_work_order`, `close_work_order`, `list_work_order_notes`,
  `add_work_order_note`, `assign_work_order_vendor`
- Community Associations: `list_associations`, `get_association`,
  `list_association_units`, `list_violations`, `create_violation`,
  `list_architectural_requests`, `update_architectural_request_status`
- Custom Fields: `list_custom_fields`, `set_custom_field_value`
- Named report wrappers (Tier 1 most-used): `get_rent_roll`, `get_delinquency_report`,
  `get_balance_sheet`, `get_income_statement`, `get_work_order_report`,
  `get_owner_statement`

### Ярус 3 — value-add reports (эффективность на стороне Imperal)
- `audit_portfolio_health` — агрегированный отчёт: вакансии, просроченные work
  orders, лизы с истекающим сроком (30/60/90 дней), delinquency-снапшот одним вызовом
- `get_lease_expiration_report` — сортированный список истекающих лизов с контактами
- `get_vacancy_snapshot` — % вакансии по портфелю/объекту
- `bulk_update_work_orders` — explicit батч 1-100 id, тот же паттерн что
  `apply_bulk_*` у WordPress Hub / `bulk_update_products` у Cin7 Core
- rate-limit aware retry на уровне HTTP-клиента (экспоненциальный backoff на 429)

---

## 5. UI (панели), сверено с `UI_INTERFACE_STANDARD.md`

- Сайдбар (`panels.py`): список подключений (без карточек, `ui.Stack`+`ui.Divider`),
  форма подключения (vhost + два необязательных блока credentials, каждое поле со
  своим лейблом и контекстным placeholder'ом, контейнер формы растянут на всю ширину
  сайдбара — `align="stretch"` на всех оборачивающих Stack), снапшот последнего
  запущенного отчёта. Ровно одна вторичная кнопка "App settings" — последний элемент
  внизу сайдбара. Никаких инструкций, дублирующих модалку помощи.
- Центр-слот настроек (`panels_settings.py`): управление подключениями (disconnect
  по каждому аккаунту), индикатор какие из двух API включены на каждом подключении.
- Модалка помощи (`ui.Modal` по кнопке "?"): пошагово — как получить Reports API
  Client ID/Secret, как получить Database API Developer ID + Basic Auth пару, что
  такое vhost.

---

## 6. Следующие шаги

1. Скаффолдинг: `app.py`, `main.py`, `schemas.py`, `appfolio_client.py`,
   `handlers_connection.py`, `handlers_reports.py`, `handlers_properties_leasing.py`,
   `handlers_accounting.py`, `handlers_maintenance.py`, `handlers_people.py`,
   `handlers_associations.py`, `handlers_value_add.py`, `panels.py`,
   `panels_settings.py`, `icon.svg`, `requirements.txt`, `.gitignore`.
2. `imperal validate` до чистого прохождения (docstrings, data_model на все write
   tools, module-level params models).
3. `deploy_app` + verification.
4. PST (Scenario Testing, Part D regression grep) + `POST_AUDIT_LOG.md`.
5. `update_pricing` по `PRICING_POLICY.md` (шкала 0/8/16/20/40/60) — ДО
   `submit_for_review`.
6. `submit_for_review`, подтвердить через `get_app_details`.
7. Запись в `Docs/DEV_RETROSPECTIVE_LOG.md`.
