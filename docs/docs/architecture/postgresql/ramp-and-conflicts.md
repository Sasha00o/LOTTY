# 06. Автопилот раскатки и конфликты

[Карта PostgreSQL](../postgresql.md)

## План раскатки

```mermaid
erDiagram
    direction LR
    experiment_versions ||--o{ ramp_plans : "план версии"
    ramp_plans ||--o{ ramp_steps : "ступени"
    ramp_steps ||--o{ ramp_gates : "условия"
    ramp_steps ||--o| ramp_progress : "текущая ступень"
    ramp_plans ||--o{ ramp_decisions : "история решений"
    ramp_plans {
        uuid id PK
        uuid experiment_id FK
        integer experiment_version_no FK
        text status
    }
    ramp_steps {
        uuid plan_id PK, FK
        integer step_no PK
        smallint audience_bps
    }
    ramp_progress {
        uuid plan_id PK, FK
        integer step_no FK
        text mode
    }
    ramp_decisions {
        uuid id PK
        uuid plan_id FK
        text action
        timestamptz decided_at
    }
    style ramp_plans,ramp_steps,ramp_progress fill:#e0efff,stroke:#3c669e,color:#142d4c
    style experiment_versions fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `ramp_up.ramp_plans` | `id uuid`, `experiment_id uuid`, `experiment_version_no integer`, `status text`, `safety_actions jsonb`, `created_by uuid`, `created_at timestamptz` | PK `id`, составной FK на версию, FK на автора. Статусы `draft`, `active`, `retired`. План хранит допустимые реакции при нарушении условий. |
| `ramp_up.ramp_steps` | `plan_id uuid`, `step_no integer`, `audience_bps smallint`, `observation_seconds integer` | PK `(plan_id, step_no)`, FK на план. Номер и окно положительны, доля от `0` до `10000`. Наличие ступеней и их порядок проверяются при публикации плана. |
| `ramp_up.ramp_gates` | `id uuid`, `plan_id uuid`, `step_no integer`, `kind text`, `metric_id uuid?`, `metric_version_no integer?`, `condition jsonb` | PK `id`, FK на ступень. Необязательный составной FK на версию метрики с `MATCH FULL`. `kind` обозначает достаточность данных, безопасность или качество. |
| `ramp_up.ramp_progress` | `plan_id uuid`, `step_no integer`, `mode text`, `entered_at timestamptz`, `updated_at timestamptz` | PK `plan_id`. FK `(plan_id, step_no) → ramp_steps`. Режим `automatic` или `manual`. |
| `ramp_up.ramp_decisions` | `id uuid`, `plan_id uuid`, `from_step_no integer`, `to_step_no integer?`, `actor_id uuid?`, `action text`, `reason text`, `observed_values jsonb`, `decided_at timestamptz`, `status_change_id uuid?` | PK `id`, FK на исходную и, при переходе, целевую ступень того же плана. FK на инициатора и связанный переход статуса при наличии. `observed_values` хранит проверенные показатели, пороги и результаты. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `ramp_plans_one_active_uq` · UNIQUE `(experiment_id)` · `WHERE status = 'active'` | Гарантирует один активный план на эксперимент. |
| `ramp_plans_experiment_history_idx` · `(experiment_id, created_at DESC)` | Находит историю планов эксперимента. |
| `ramp_gates_step_idx` · `(plan_id, step_no)` | Загружает набор условий текущей ступени. |
| `ramp_decisions_plan_time_idx` · `(plan_id, decided_at DESC)` | Открывает аудит действий автопилота. |

`ramp_progress` отражает текущую ступень. Как её эффективная доля попадёт в выдачу флага и как будут рассчитаны веса вариантов на каждой ступени, нужно согласовать с правилом заморозки версии и ревизией кэша флага.

## Правила конфликтов и аудит выдачи

```mermaid
erDiagram
    direction LR
    experiment_versions ||--o{ experiment_conflicts : "настройки версии"
    conflict_domains ||--o{ experiment_conflicts : "область конфликта"
    conflict_policies ||--o{ experiment_conflicts : "правило выбора"
    conflict_domains ||--o{ conflict_resolutions : "разбор конфликта"
    conflict_policies ||--o{ conflict_resolutions : "применённая политика"
    conflict_resolutions ||--|{ resolution_candidates : "участники"
    conflict_resolutions ||--o{ decision_conflicts : "объяснение решения"
    flag_decisions ||--o{ decision_conflicts : "факт выдачи"
    experiment_conflicts {
        uuid experiment_id PK, FK
        integer version_no PK, FK
        uuid domain_id PK, FK
        uuid policy_id FK
    }
    conflict_resolutions {
        uuid id PK
        uuid domain_id FK
        uuid policy_id FK
        text subject_id
        timestamptz resolved_at
    }
    resolution_candidates {
        uuid resolution_id PK, FK
        uuid experiment_id PK, FK
        integer version_no FK
        boolean is_winner
    }
    decision_conflicts {
        uuid decision_id PK, FK
        uuid resolution_id PK, FK
    }
    style conflict_domains,conflict_resolutions,experiment_conflicts fill:#e0efff,stroke:#3c669e,color:#142d4c
    style experiment_versions,flag_decisions fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `conflicts.conflict_domains` | `id uuid`, `domain_key text`, `name text`, `description text?`, `archived_at timestamptz?` | PK `id`, UK `domain_key`. |
| `conflicts.conflict_policies` | `id uuid`, `strategy text`, `parameters jsonb`, `created_at timestamptz` | PK `id`. Стратегии `mutual_exclusion`, `bid`, `priority_tiers`. Для изменения действующей политики создаётся новая запись, чтобы сохранить смысл исторических ссылок. |
| `experiments.experiment_conflicts` | `experiment_id uuid`, `version_no integer`, `domain_id uuid`, `policy_id uuid`, `priority integer?`, `bid numeric?` | PK `(experiment_id, version_no, domain_id)`, FK на версию, домен и политику. Применимость ставки и приоритета проверяется при сохранении конфигурации. |
| `conflicts.conflict_resolutions` | `id uuid`, `domain_id uuid`, `policy_id uuid`, `subject_id text`, `reason text`, `resolved_at timestamptz` | PK `id`, FK на домен и применённую политику. Запись фиксирует контекст выбора. |
| `conflicts.resolution_candidates` | `resolution_id uuid`, `experiment_id uuid`, `version_no integer`, `is_winner boolean`, `comparison_value jsonb?` | PK `(resolution_id, experiment_id)`, FK на результат и версию кандидата. `comparison_value` сохраняет фактическую ставку или приоритет. |
| `conflicts.decision_conflicts` | `decision_id uuid`, `resolution_id uuid` | PK `(decision_id, resolution_id)`, FK на выданное решение и результат выбора. Одно решение может зависеть от нескольких доменов. |

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `experiment_conflicts_domain_idx` · `(domain_id, experiment_id, version_no)` | Найти версии, затрагивающие заданный домен, для анализа конфликтов. |
| `conflict_resolutions_domain_time_idx` · `(domain_id, resolved_at DESC)` | Открыть историю конфликтов домена. |
| `resolution_candidates_one_winner_uq` · UNIQUE `(resolution_id)` · `WHERE is_winner` | Гарантирует максимум одного победителя в одном результате. Наличие победителя и принадлежность кандидатов домену проверяет операция записи. |

Таблицы аудита объясняют, какие кандидаты участвовали и почему выбран победитель. При обсуждении политики осталось определить порядок применения правил, если версии экспериментов указывают разные политики для одного домена или если один кандидат входит в несколько доменов. [ТЗ, §§ 10–11](../../task/task.md)
