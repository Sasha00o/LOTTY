# 05. Библиотека результатов

[Карта PostgreSQL](../postgresql.md) · [Следующий блок →](ramp-and-conflicts.md)

```mermaid
erDiagram
    direction LR
    experiment_outcomes ||--o| learning_entries : "итог и выводы"
    learning_entries ||--o{ learning_edits : "история правок"
    users ||--o{ learning_edits : "автор изменения"
    learning_entries {
        uuid experiment_id PK, FK
        text title
        text[] tags
        tsvector search_document
        timestamptz updated_at
    }
    learning_edits {
        bigint id PK
        uuid experiment_id FK
        uuid edited_by FK
        timestamptz edited_at
    }
    style learning_entries,learning_edits fill:#e0efff,stroke:#3c669e,color:#142d4c
    style experiment_outcomes,users fill:#eef0f3,stroke:#697586,color:#263344
```

| Таблица | Поля | Ключи и проверки |
| --- | --- | --- |
| `learnings.learning_entries` | `experiment_id uuid`, `title text`, `hypothesis text`, `summary text`, `tags text[]`, `audience_context jsonb`, `report_view_id uuid?`, `external_links jsonb`, `search_document tsvector`, `created_by uuid`, `created_at timestamptz`, `updated_at timestamptz` | PK и FK `experiment_id → experiments.experiment_outcomes.experiment_id`. FK на автора и сохранённый вид отчёта при наличии. Одна актуальная запись выводов на эксперимент. |
| `learnings.learning_edits` | `id bigint` identity, `experiment_id uuid`, `edited_by uuid`, `edited_at timestamptz`, `snapshot jsonb` | PK `id`, FK на запись и редактора. Снимок фиксирует содержимое после сохранения, чтобы восстановить историю правок. |

Ключ флага, владелец, версия и вид исхода доступны через связанные записи эксперимента. Основная метрика и характеристики вариантов читаются из итоговой версии. Аудит guardrails доступен через правила и срабатывания. В `audience_context` храним записанный командой контекст аудитории, например страны и платформы, по которым должна находиться запись.

| Дополнительный индекс | Для чего нужен |
| --- | --- |
| `learning_entries_search_idx` · GIN `(search_document)` | Полнотекстовый поиск по заголовку, гипотезе, заметкам и тегам. Вектор обновляется при сохранении записи с той же конфигурацией поиска, что используется в запросах. |
| `learning_entries_tags_idx` · GIN `(tags)` | Фильтры по тегам и поиск записей общей продуктовой зоны. |
| `learning_entries_audience_idx` · GIN `(audience_context jsonb_path_ops)` | Фильтры по стране и платформе через условие включения `@>`. |
| `learning_edits_history_idx` · `(experiment_id, edited_at DESC)` | Открыть историю правок одной записи. |
| `experiment_outcomes_kind_time_idx` · `(kind, recorded_at DESC)` | Фильтровать библиотеку по виду исхода и дате завершения. Индекс расположен на таблице итогов экспериментов. |
| `experiment_metrics_primary_lookup_idx` · `(metric_id, experiment_id, version_no)` · `WHERE role = 'primary'` | Найти эксперименты с выбранной основной метрикой. Индекс расположен на таблице привязки метрик к версии. |

Похожие эксперименты подбираются по атрибутам записей, версиям настроек и метрикам. Пары похожих экспериментов вычисляются при поиске. Политику обязательного заполнения выводов и выбор языка полнотекстового поиска согласуем отдельно. [ТЗ, § 9](../../task/task.md) · [Полнотекстовый поиск PostgreSQL](https://www.postgresql.org/docs/current/textsearch-tables.html)
