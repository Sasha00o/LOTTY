# 04. Уведомления и Insights

[Карта PostgreSQL](../postgresql.md) · [Следующий блок →](learnings.md)

## Уведомления

```mermaid
erDiagram
    direction LR
    notification_rules ||--o{ rule_destinations : "куда отправлять"
    notification_destinations ||--o{ rule_destinations : "адрес правила"
    notification_rules ||--o{ notifications : "сообщения"
    notifications ||--o{ notification_sources : "сигналы в группе"
    notification_signals ||--o{ notification_sources : "состав сообщения"
    notifications ||--o{ notification_deliveries : "отправки"
    notification_destinations ||--o{ notification_deliveries : "получатель"
    notification_rules {
        uuid id PK
        text trigger_kind
        integer min_interval_seconds
        boolean enabled
    }
    notification_destinations {
        uuid id PK
        text channel_kind
        text address
    }
    notifications {
        uuid id PK
        uuid rule_id FK
        text dedup_key
        timestamptz scheduled_at
    }
    notification_deliveries {
        uuid notification_id PK, FK
        uuid destination_id PK, FK
        text status
        timestamptz next_attempt_at
    }
    style notification_rules,notifications,notification_deliveries fill:#e0efff,stroke:#3c669e,color:#142d4c
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `notifications.notification_rules` | `id uuid`, `name text`, `scope_kind text`, `experiment_id uuid?`, `flag_id uuid?`, `owner_id uuid?`, `account_ref text?`, `trigger_kind text`, `filters jsonb`, `message_template text?`, `min_interval_seconds integer`, `group_window_seconds integer`, `dedup_window_seconds integer`, `enabled boolean` | PK `id`. FK на эксперимент, флаг или владельца при соответствующей области. CHECK согласует `scope_kind` со ссылками. Для области `all` все ссылки пусты. `account_ref` обозначает идентификатор интеграции, если появится область `account`. Интервалы неотрицательны. |
| `notifications.notification_destinations` | `id uuid`, `name text`, `channel_kind text`, `address text`, `integration_ref text?`, `enabled boolean` | PK `id`. Адрес может обозначать чат или канал. `integration_ref` ссылается на конфигурацию подключения. Учётные данные каналов задаются конфигурацией запуска. |
| `notifications.rule_destinations` | `rule_id uuid`, `destination_id uuid` | PK `(rule_id, destination_id)`, FK на правило и место доставки. |
| `notifications.notification_signals` | `id uuid`, `source_kind text`, `source_key text`, `experiment_id uuid?`, `payload jsonb`, `occurred_at timestamptz` | PK `id`, UK `(source_kind, source_key)`, FK на эксперимент при наличии. Стабильный ключ источника предотвращает повторную регистрацию сигнала. |
| `notifications.notifications` | `id uuid`, `rule_id uuid`, `dedup_key text`, `aggregation_key text?`, `payload jsonb`, `created_at timestamptz`, `scheduled_at timestamptz` | PK `id`, FK на правило. `payload` содержит подготовленные данные сообщения. Состав ключей дедупликации и группировки уточним вместе с политикой уведомлений. |
| `notifications.notification_sources` | `notification_id uuid`, `signal_id uuid` | PK `(notification_id, signal_id)`, FK на сообщение и сигнал. Хранит происхождение сгруппированного сообщения. |
| `notifications.notification_deliveries` | `notification_id uuid`, `destination_id uuid`, `status text`, `attempt_count integer`, `next_attempt_at timestamptz`, `lease_until timestamptz?`, `claim_token uuid?`, `sent_at timestamptz?`, `last_error text?` | PK `(notification_id, destination_id)`, FK на сообщение и получателя. Статусы `pending`, `sent`, `failed`. Проверка согласует `sent_at` со статусом и `claim_token` со сроком захвата. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `notification_rules_enabled_trigger_idx` · `(trigger_kind)` · `WHERE enabled` | Найти включённые правила для сигнала, затем применить область и фильтры. |
| `notifications_rule_dedup_time_idx` · `(rule_id, dedup_key, created_at DESC)` | Проверить историю по ключу в пределах окна дедупликации. Согласование одновременных записей и лимитов относится к операции подготовки сообщений. |
| `notifications_rule_scheduled_idx` · `(rule_id, scheduled_at DESC)` | Найти последнее запланированное сообщение правила, чтобы выдержать интервал между отправками. |
| `notification_deliveries_pending_idx` · `(next_attempt_at, notification_id, destination_id)` · `WHERE status = 'pending'` | Выбрать готовые к отправке или повтору доставки. |

## Сохранённый вид отчёта

```mermaid
erDiagram
    direction LR
    experiments ||--o{ report_views : "отчёт по эксперименту"
    metrics |o--o{ report_views : "выбранная метрика"
    report_views {
        uuid id PK
        uuid experiment_id FK
        uuid metric_id FK
        timestamptz window_start
        timestamptz window_end
    }
    style report_views fill:#e0efff,stroke:#3c669e,color:#142d4c
    style experiments,metrics fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `insights.report_views` | `id uuid`, `experiment_id uuid`, `metric_id uuid?`, `window_start timestamptz`, `window_end timestamptz`, `dimensions jsonb`, `created_by uuid`, `created_at timestamptz` | PK `id`, FK на эксперимент, автора и метрику при её выборе. CHECK `window_start < window_end`. `id` позволяет повторно открыть параметры отчёта, права на чтение проверяет приложение. |

Открытие постоянной ссылки использует индекс PK. По её параметрам отчёт рассчитывается заново. Экспорт строится из результата отчёта. [ТЗ, §§ 7–8](../../task/task.md)
