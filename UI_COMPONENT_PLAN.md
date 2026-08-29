# AppFolio Connector — UI component plan

Источники: `Docs/session-notes/UI_COMPONENT_VOCABULARY.md`, `UI_INTERFACE_STANDARD.md`,
`concepts/panels.md`. Основано на функционале `appfolio-connector`.

## 1. Компоненты

| Экран | Примитивы | Почему именно эти |
|---|---|---|
| Sidebar (left) | `ui.Column`(align="start") + `ui.Text`(company) + `ui.Divider` + navigation `ui.ListItem`(Properties/Units/Leases/Maintenance/Payments) + `ui.Button`("App settings") | Без карточек по стандарту. |
| Property List (center, `center_overlay=True`) | `ui.Stats`(Properties/Occupied units/Vacancy rate) + `ui.DataTable`(name, address, unit count, occupancy %; sortable) | Табличный обзор портфеля объектов. |
| Unit List (property detail) | Back-button + `ui.DataTable`(unit#, status Badge occupied/vacant, rent, tenant; sortable) | Табличный обзор юнитов конкретного объекта. |
| Lease Detail | Back-button + `ui.KeyValue`(tenant/rent/term/deposit) + `ui.Timeline`(lease events: signed→move-in→renewal→move-out) + `ui.List`(documents) | `Timeline` — прямое отражение жизненного цикла аренды. |
| Maintenance Request Queue | `ui.Stats`(Open/In progress/Completed) + `ui.DataTable`(unit, issue, priority Badge, status Badge, reported date; sortable) | Табличный поток заявок на обслуживание. |
| Maintenance Request Detail | Back-button + `ui.KeyValue`(unit/tenant/vendor assigned) + `ui.Timeline`(reported→assigned→in progress→resolved) + `ui.TextArea`(param_name="note", placeholder="Добавить заметку по заявке...") + `ui.Row`(Button "Assign Vendor", "Mark Resolved") | `Timeline` отражает стадии обработки заявки на ремонт. |
| Payment/Ledger Viewer | `ui.DataTable`(date, type charge/payment, amount, balance; sortable) | Табличная выписка по счёту аренды. |
| Owner Statement | `ui.KeyValue`(income/expenses/net for period) + `ui.DataTable`(line items) | Финансовая сводка для владельца объекта. |
| Vacancy/Marketing List | `ui.DataTable`(unit, listed date, applications count; sortable) | Обзор вакантных юнитов в маркетинге. |
| App Settings | `ui.Accordion`([Connections+Disconnect, Default Property, Webhooks CRUD]) | Централизованные настройки по стандарту. |

## 2. User flow (валидно по panel lifecycle)

1. **SESSION INIT** → `__panel__appfolio_sidebar` рендерит company + разделы,
   `auto_action` открывает Property List.
2. Property List → клик по объекту → `ui.Call(property_id=...)` → Unit List
   на том же center handler.
3. Unit List → клик по юниту → `ui.Call(unit_id=...)` → Lease Detail.
4. Maintenance Request Queue → клик по заявке → Maintenance Request Detail;
   "Assign Vendor" открывает `ui.Dialog`(Select vendor) → подтверждение →
   `ui.Call` → `refresh_panels`.
5. Payment/Ledger Viewer доступен из Lease Detail (кнопка) или напрямую из
   sidebar с выбором lease через `Select`.
6. Owner Statement — read-only, период выбирается `Select`(month/quarter).
7. App Settings: доступен из sidebar в любой момент.

## 3. Экраны/карточки (конкретно для этого приложения)

- **Screen: Sidebar** — ListItem секции: Properties, Units, Leases,
  Maintenance (Badge open count), Payments.
- **Screen: Property List** — Stats(3) + DataTable(4 колонки).
- **Screen: Unit List** — DataTable(4 колонки).
- **Screen: Lease Detail** — KeyValue + Timeline + List(documents).
- **Screen: Maintenance Queue** — Stats(3) + DataTable(5 колонок).
- **Screen: Maintenance Detail** — KeyValue + Timeline + TextArea + Row(2 Button).
- **Screen: Payment/Ledger Viewer** — DataTable(4 колонки).
- **Screen: Owner Statement** — KeyValue + DataTable.
- **Screen: Vacancy/Marketing List** — DataTable(3 колонки).
- **Screen: App Settings** — Accordion(3 секции).

Ограничение SDK, учтённое в плане: нет отдельного примитива для floor
plan/визуальной карты объекта — юниты показываются табличным списком, не
интерактивной схемой здания.
