# 02. Выданные решения и события

[Карта PostgreSQL](../postgresql.md) · [Следующий блок →](analytics-and-guardrails.md)

## Решение, участие и каталог событий

```mermaid
erDiagram
    direction LR
    feature_flags ||--o{ flag_decisions : "решение по флагу"
    experiment_variants |o--o{ flag_decisions : "выданный вариант"
    subject_participation ||--o{ subject_assignments : "участие в экспериментах"
    experiment_variants ||--o{ subject_assignments : "закреплённый вариант"
    event_types ||--|{ event_type_versions : "схемы приёма"
    event_types |o--o{ event_type_versions : "тип нужного показа"
    flag_decisions {
        uuid id PK
        text subject_id
        uuid flag_id FK
        uuid experiment_id FK
        integer version_no FK
        text variant_key FK
        timestamptz issued_at
    }
    subject_participation {
        text subject_id PK
        timestamptz cooldown_until
    }
    subject_assignments {
        text subject_id PK, FK
        uuid experiment_id PK, FK
        integer version_no FK
        text variant_key FK
    }
    event_types {
        uuid id PK
        text event_key UK
        integer current_version_no FK
    }
    event_type_versions {
        uuid event_type_id PK, FK
        integer version_no PK
        uuid required_exposure_type_id FK
    }
    style flag_decisions,event_types,event_type_versions fill:#e0efff,stroke:#3c669e,color:#142d4c
    style feature_flags,experiment_variants fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `decisions.flag_decisions` | `id uuid`, `subject_id text`, `flag_id uuid`, `value jsonb`, `experiment_id uuid?`, `version_no integer?`, `variant_key text?`, `issued_at timestamptz` | PK `id` выдаётся как `decision_id`. FK на флаг. FK `(experiment_id, version_no, variant_key)` на вариант с `MATCH FULL`. При выдаче дефолта все три поля пусты. При выборе варианта приложение проверяет его принадлежность флагу. |
| `decisions.participation_policies` | `id smallint`, `max_active_experiments integer`, `cooldown_seconds integer`, `priority_rules jsonb`, `updated_at timestamptz` | PK `id`, CHECK `id = 1` для предлагаемой общей политики. Предел и длительность неотрицательны. |
| `decisions.subject_participation` | `subject_id text`, `cooldown_until timestamptz?`, `updated_at timestamptz` | PK `subject_id`. Предлагаемая точка синхронизации изменений состояния одного субъекта. |
| `decisions.subject_assignments` | `subject_id text`, `experiment_id uuid`, `version_no integer`, `variant_key text`, `assigned_at timestamptz` | PK `(subject_id, experiment_id)`, FK на состояние субъекта и составной FK на вариант. Это таблица-кандидат для реализации закрепления и подсчёта участия. Точный состав состояния зависит от выбранной политики. |
| `events.event_types` | `id uuid`, `event_key text`, `current_version_no integer`, `archived_at timestamptz?`, `created_at timestamptz` | PK `id`, UK `event_key`. Отложенный FK `(id, current_version_no) → event_type_versions(event_type_id, version_no)`. |
| `events.event_type_versions` | `event_type_id uuid`, `version_no integer`, `name text`, `description text?`, `payload_schema jsonb`, `normalization jsonb`, `is_exposure boolean`, `required_exposure_type_id uuid?`, `created_at timestamptz` | PK `(event_type_id, version_no)`. FK `event_type_id` и `required_exposure_type_id` на `event_types`. `NULL` в поле требуемого показа означает, что тип может учитываться без него. Операция настройки проверяет допустимость ссылки на тип экспозиции. |

Решение и закрепление различаются по назначению. Решение — исторический ответ на один флаг. Закрепление, если выберем эту таблицу, — текущее состояние субъекта в конкретном эксперименте. `subject_id` приходит от продукта и используется независимо от учётных записей `access.users`. [ТЗ, §§ 3–4](../../task/task.md) · [Составные FK в PostgreSQL](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK)

## Приём событий и выгрузка

```mermaid
erDiagram
    direction LR
    flag_decisions ||--o{ product_events : "ссылка decision_id"
    event_type_versions ||--o{ product_events : "правила приёма"
    product_events |o--o{ event_receipts : "распознанный факт"
    product_events ||--o| event_export_tasks : "работа на выгрузку"
    product_events {
        text event_id PK
        uuid decision_id FK
        uuid event_type_id FK
        integer event_type_version_no FK
        timestamptz occurred_at
        timestamptz received_at
    }
    event_receipts {
        bigint id PK
        uuid batch_id UK
        integer item_no UK
        text event_id FK
        text result
    }
    event_export_tasks {
        text event_id PK, FK
        timestamptz next_attempt_at
        timestamptz lease_until
        timestamptz delivered_at
    }
    style product_events,event_export_tasks fill:#e0efff,stroke:#3c669e,color:#142d4c
    style flag_decisions,event_type_versions fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `events.product_events` | `event_id text`, `decision_id uuid`, `event_type_id uuid`, `event_type_version_no integer`, `occurred_at timestamptz`, `received_at timestamptz`, `attributes jsonb` | PK `event_id`, FK `decision_id → decisions.flag_decisions.id`. Составной FK на версию типа. Принятое событие хранится один раз независимо от количества доставок. |
| `events.event_receipts` | `id bigint` identity, `batch_id uuid`, `item_no integer`, `reported_event_id text?`, `event_id text?`, `decision_id uuid?`, `result text`, `reject_reason text?`, `received_at timestamptz` | PK `id`, составной UK `(batch_id, item_no)`. FK на принятое событие и разрешённое решение, если их удалось определить. Для `accepted` и `duplicate` есть ссылка на факт, для `rejected` нужна причина. `decision_id` в квитанции при ссылке на факт сверяется с событием. |
| `events.event_export_tasks` | `event_id text`, `attempt_count integer`, `next_attempt_at timestamptz`, `lease_until timestamptz?`, `claim_token uuid?`, `delivered_at timestamptz?`, `last_error text?` | PK и FK `event_id → product_events.event_id`. Срок аренды и токен захвата задаются вместе. Первичное сохранение события и задачи — одна транзакция. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `subject_assignments_experiment_idx` · `(experiment_id, subject_id)` | Найти назначения эксперимента при проверке состояния участия. Добавляется вместе с выбранной моделью назначений. |
| `product_events_decision_type_time_idx` · `(decision_id, event_type_id, occurred_at)` | Найти экспозиции и другие события заданного типа для одного решения при проверке связей или восстановлении выгрузки. |
| `event_receipts_received_idx` · `(received_at DESC)` | Считать результаты приёма за окно и смотреть причины отклонения. |
| `event_receipts_decision_time_idx` · `(decision_id, received_at DESC)` · `WHERE decision_id IS NOT NULL` | Получать показатели приёма по привязанным к эксперименту решениям. Квитанции с нераспознанным решением входят в общую статистику. |
| `event_export_tasks_pending_idx` · `(next_attempt_at, event_id)` · `WHERE delivered_at IS NULL` | Получать готовые к повтору задачи без просмотра уже выгруженных. Воркер также учитывает срок захвата. |

`occurred_at` используется для окна продуктового отчёта, `received_at` — для статистики приёма и задержки. Условие атрибуции использует подтверждённый показ по тому же `decision_id`. Проекция событий и расчёт атрибуции описаны в [схеме ClickHouse](../clickhouse.md).
