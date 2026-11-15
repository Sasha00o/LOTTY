# 01. Доступ, флаги и эксперименты

> Для реализации пользователей и флагов эту раннюю модель уточняет [подробное ТЗ](../../specifications/flags-and-access.md) и [раздел доступа](../../specifications/access.md). Там определены дополнительные поля, сессии, журнал изменений, идемпотентность и точные ограничения. Таблицы экспериментов и политик ревью ниже остаются планом следующих задач.

[Карта PostgreSQL](../postgresql.md) · [Следующий блок →](decisions-and-events.md)

## Доступ и политика ревью

```mermaid
erDiagram
    direction LR
    users ||--o{ user_roles : "назначение роли"
    users |o--o| review_policies : "персональное правило"
    review_policies ||--o{ policy_reviewers : "список ревьюеров"
    users ||--o{ policy_reviewers : "может одобрять"
    users {
        uuid id PK
        text login UK
        boolean is_active
    }
    user_roles {
        uuid user_id PK, FK
        text role PK
    }
    review_policies {
        uuid id PK
        uuid owner_id FK, UK
        integer min_approvals
    }
    policy_reviewers {
        uuid policy_id PK, FK
        uuid reviewer_id PK, FK
    }
    style users,review_policies fill:#e0efff,stroke:#3c669e,color:#142d4c
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `access.users` | `id uuid`, `login text`, `display_name text`, `is_active boolean`, `created_at timestamptz` | PK `id`, UK `login`. Способ аутентификации уточним отдельно. |
| `access.user_roles` | `user_id uuid`, `role text` | PK `(user_id, role)`, FK `user_id → access.users.id`. CHECK для `admin`, `experimenter`, `approver`, `viewer`. |
| `access.review_policies` | `id uuid`, `owner_id uuid?`, `min_approvals integer`, `updated_at timestamptz` | PK `id`, UK и FK `owner_id → access.users.id`. `NULL` обозначает правило по умолчанию. `min_approvals > 0` в предложенной модели. |
| `access.policy_reviewers` | `policy_id uuid`, `reviewer_id uuid` | PK `(policy_id, reviewer_id)`, FK на политику и пользователя. При настройке проверяем полномочия списка и достижимость порога. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `review_policies_default_uq` · UNIQUE по выражению `(1)` · `WHERE owner_id IS NULL` | Разрешает одну строку политики по умолчанию. |

## Флаг, версии и ревью

```mermaid
erDiagram
    direction LR
    feature_flags ||--o{ experiments : "один флаг"
    users ||--o{ experiments : "владелец"
    experiments ||--|{ experiment_versions : "история версий"
    experiment_versions ||--|{ experiment_variants : "варианты версии"
    experiment_versions ||--o{ experiment_metrics : "набор метрик"
    experiment_versions ||--o{ review_rounds : "подача на ревью"
    review_rounds ||--o{ review_round_reviewers : "состав раунда"
    review_round_reviewers ||--o| review_votes : "один голос"
    experiments ||--o| experiment_outcomes : "итог"
    experiments ||--o{ experiment_status_changes : "аудит статуса"
    feature_flags {
        uuid id PK
        text flag_key UK
        text value_type
        bigint config_revision
    }
    experiments {
        uuid id PK
        uuid flag_id FK
        uuid owner_id FK
        integer current_version_no FK
        text status
    }
    experiment_versions {
        uuid experiment_id PK, FK
        integer version_no PK
        smallint audience_bps
    }
    experiment_variants {
        uuid experiment_id PK, FK
        integer version_no PK, FK
        text variant_key PK
        smallint weight_bps
        boolean is_control
    }
    review_rounds {
        uuid id PK
        uuid experiment_id FK
        integer version_no FK
        text status
    }
    review_round_reviewers {
        uuid round_id PK, FK
        uuid reviewer_id PK, FK
    }
    review_votes {
        uuid round_id PK, FK
        uuid reviewer_id PK, FK
        text verdict
    }
    style experiments,experiment_versions,review_rounds fill:#e0efff,stroke:#3c669e,color:#142d4c
    style users fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `flags.feature_flags` | `id uuid`, `flag_key text`, `value_type text`, `default_value jsonb`, `config_revision bigint`, `created_at timestamptz`, `updated_at timestamptz` | PK `id`, UK `flag_key`. CHECK `value_type IN ('string','number','boolean')` и `jsonb_typeof(default_value) = value_type`. Ревизия положительная и меняется вместе с настройками, влияющими на выдачу. |
| `experiments.experiments` | `id uuid`, `flag_id uuid`, `owner_id uuid`, `name text`, `status text`, `current_version_no integer`, `created_at timestamptz`, `updated_at timestamptz` | PK `id`. FK на флаг и владельца. FK `(id, current_version_no) → experiment_versions(experiment_id, version_no)` проверяется в конце транзакции, чтобы при создании вместе записать эксперимент и первую версию. Статусы соответствуют § 2.5 ТЗ. |
| `experiments.experiment_versions` | `experiment_id uuid`, `version_no integer`, `hypothesis text`, `audience_bps smallint`, `targeting_rule jsonb?`, `created_by uuid`, `created_at timestamptz` | PK `(experiment_id, version_no)`. FK на эксперимент и автора. CHECK `version_no > 0`, доля от `0` до `10000`. |
| `experiments.experiment_variants` | `experiment_id uuid`, `version_no integer`, `variant_key text`, `value jsonb`, `weight_bps smallint`, `is_control boolean` | PK `(experiment_id, version_no, variant_key)`. FK первых двух полей на версию. Вес от `0` до `10000`. Тип значения и сумму весов проверяет операция сохранения версии. |
| `experiments.experiment_metrics` | `experiment_id uuid`, `version_no integer`, `metric_id uuid`, `metric_version_no integer`, `role text` | PK `(experiment_id, version_no, metric_id)`. FK `(experiment_id, version_no)` на версию эксперимента и `(metric_id, metric_version_no) → analytics.metric_versions(metric_id, version_no)`. Роль `primary` или `secondary`. |
| `experiments.review_rounds` | `id uuid`, `experiment_id uuid`, `version_no integer`, `policy_id uuid`, `requested_by uuid`, `min_approvals integer`, `status text`, `opened_at timestamptz`, `closed_at timestamptz?` | PK `id`. FK на версию, исходную политику и инициатора. Порог копируется при подаче. Статусы `open`, `approved`, `changes_requested`, `rejected`. CHECK `min_approvals > 0`. |
| `experiments.review_round_reviewers` | `round_id uuid`, `reviewer_id uuid` | PK `(round_id, reviewer_id)`. FK на раунд и пользователя. Это список допущенных ревьюеров на момент подачи. |
| `experiments.review_votes` | `round_id uuid`, `reviewer_id uuid`, `verdict text`, `comment text?`, `created_at timestamptz` | PK и FK `(round_id, reviewer_id) → review_round_reviewers`. Один голос на ревьюера за раунд. Вердикты `approve`, `request_changes`, `reject`. |
| `experiments.experiment_status_changes` | `id uuid`, `experiment_id uuid`, `version_no integer`, `from_status text?`, `to_status text`, `actor_id uuid?`, `source text`, `reason text?`, `changed_at timestamptz` | PK `id`, FK на версию и пользователя, если переход ручной. `source` показывает происхождение изменения, например `user`, `guardrail` или `ramp_up`. |
| `experiments.experiment_outcomes` | `experiment_id uuid`, `version_no integer`, `kind text`, `winner_variant_key text?`, `reason text`, `recorded_by uuid`, `recorded_at timestamptz` | PK `experiment_id`, обязательный FK на версию и автора. При `rollout` обязателен FK `(experiment_id, version_no, winner_variant_key)` на вариант. При `rollback` и `no_effect` поле победителя пустое. Обоснование непустое. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `experiments_one_active_per_flag_uq` · UNIQUE `(flag_id)` · `WHERE status IN ('running', 'paused')` | Гарантирует максимум один запущенный или приостановленный эксперимент для флага. |
| `experiments_flag_created_idx` · `(flag_id, created_at DESC)` | Найти историю экспериментов флага, включая завершённые. |
| `experiments_owner_created_idx` · `(owner_id, created_at DESC)` | Показать эксперименты владельца и фильтровать библиотеку по владельцу. |
| `experiment_variants_one_control_uq` · UNIQUE `(experiment_id, version_no)` · `WHERE is_control` | Гарантирует максимум один контрольный вариант в версии. |
| `experiment_metrics_one_primary_uq` · UNIQUE `(experiment_id, version_no)` · `WHERE role = 'primary'` | Гарантирует максимум одну основную метрику версии. |
| `review_rounds_one_open_uq` · UNIQUE `(experiment_id)` · `WHERE status = 'open'` | Разрешает один открытый раунд на эксперимент. |
| `review_rounds_history_idx` · `(experiment_id, version_no, opened_at DESC)` | Находит историю подачи конкретной версии. |
| `experiment_status_changes_history_idx` · `(experiment_id, changed_at DESC)` | Показывает хронологию переходов. |

Полный набор вариантов и метрик сохраняется одной операцией. Перед подачей на ревью приложение проверяет наличие контрольного варианта, сумму весов и необходимые метрики. Изменение статуса, закрытие раунда и запись аудита согласуются в одной транзакции. При запуске проверяется одобрение именно `current_version_no`. [ТЗ, §§ 0–2](../../task/task.md)
