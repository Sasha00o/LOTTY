# 03. Метрики и защитные правила

[Карта PostgreSQL](../postgresql.md) · [Следующий блок →](notifications-and-insights.md)

```mermaid
erDiagram
    direction LR
    metrics ||--|{ metric_versions : "версии расчёта"
    metric_versions ||--o{ metric_event_types : "источники расчёта"
    event_types ||--o{ metric_event_types : "тип события"
    metric_versions ||--o{ experiment_metrics : "выбранная версия метрики"
    experiment_metrics ||--o{ guardrail_rules : "защитная метрика"
    guardrail_rules ||--o{ guardrail_triggers : "срабатывания"
    experiment_status_changes |o--o{ guardrail_triggers : "выполненное изменение"
    metrics {
        uuid id PK
        text metric_key UK
        integer current_version_no FK
    }
    metric_versions {
        uuid metric_id PK, FK
        integer version_no PK
        text aggregation_unit
    }
    metric_event_types {
        uuid metric_id PK, FK
        integer version_no PK, FK
        text input_key PK
        uuid event_type_id FK
    }
    guardrail_rules {
        uuid id PK
        uuid experiment_id FK
        integer experiment_version_no FK
        uuid metric_id FK
        numeric threshold
        text action
    }
    guardrail_triggers {
        uuid id PK
        uuid rule_id FK
        numeric measured_value
        timestamptz triggered_at
    }
    style metrics,metric_versions,guardrail_rules fill:#e0efff,stroke:#3c669e,color:#142d4c
    style event_types,experiment_metrics,experiment_status_changes fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `analytics.metrics` | `id uuid`, `metric_key text`, `current_version_no integer`, `archived_at timestamptz?`, `created_at timestamptz` | PK `id`, UK `metric_key`. Отложенный FK `(id, current_version_no) → metric_versions(metric_id, version_no)`. |
| `analytics.metric_versions` | `metric_id uuid`, `version_no integer`, `name text`, `description text?`, `aggregation_unit text`, `calculation jsonb`, `attribution_filter jsonb?`, `created_at timestamptz` | PK `(metric_id, version_no)`, FK на метрику. При сохранении проверяется спецификация расчёта, используемые входы и единица подсчёта. |
| `analytics.metric_event_types` | `metric_id uuid`, `version_no integer`, `input_key text`, `event_type_id uuid` | PK `(metric_id, version_no, input_key)`. Составной FK на версию метрики, FK на тип события. Имена входов позволяют различать события в формуле, включая числитель и знаменатель. |
| `guardrails.guardrail_rules` | `id uuid`, `experiment_id uuid`, `experiment_version_no integer`, `metric_id uuid`, `threshold numeric`, `window_seconds integer`, `action text`, `enabled boolean`, `created_at timestamptz` | PK `id`. Составной FK `(experiment_id, experiment_version_no, metric_id) → experiments.experiment_metrics(experiment_id, version_no, metric_id)`. CHECK `window_seconds > 0` и действие `pause` или `rollback_to_control`. |
| `guardrails.guardrail_triggers` | `id uuid`, `rule_id uuid`, `metric_key text`, `metric_version_no integer`, `measured_value numeric`, `threshold numeric`, `window_start timestamptz`, `window_end timestamptz`, `action text`, `triggered_at timestamptz`, `status_change_id uuid?` | PK `id`, FK на правило и, при наличии, переход статуса. CHECK `window_start < window_end`. Метрика, окно, порог и действие копируются как снимок аудита. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `guardrail_rules_enabled_experiment_idx` · `(experiment_id, experiment_version_no)` · `WHERE enabled` | Выбрать активные правила для текущей версии запущенного эксперимента. |
| `guardrail_triggers_rule_time_idx` · `(rule_id, triggered_at DESC)` | Открыть историю конкретного правила или собрать срабатывания эксперимента через его правила. |

`experiments.experiment_metrics` связывает настройки эксперимента с конкретной версией расчёта. Guardrail использует ту же привязку, поэтому его порог относится к выбранной для эксперимента метрике. Отчёт и динамика по вариантам вычисляются по аналитическим данным ClickHouse. В PostgreSQL остаются конфигурация и факты аудита. [ТЗ, §§ 5–6](../../task/task.md)
