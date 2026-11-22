# Практическое ТЗ по настройкам, PostgreSQL и миграциям

Выполняй шаги по порядку из `lotty-backend`. В каждом шаге указано, какой файл создать, что в него положить и как проверить результат. Команды даны для Windows CMD. Файлы в инструкции предстоит написать. После шагов 1–7 работает инфраструктура, шаг 8 создаёт таблицы `access`, а шаг 9 доводит запуск в Compose до законченного сценария.

## 1. Определи, что именно создаём

| Уровень | Пример | Кто создаёт |
| --- | --- | --- |
| Сервер PostgreSQL и каталог его данных | Сервис `postgres`, том `postgres_data` | Docker Compose и официальный образ |
| База данных внутри сервера | `lotty` | Образ при первом старте с пустым томом, по `POSTGRES_DB` |
| Пользователь PostgreSQL | `lotty_local` | Образ при первом старте, по `POSTGRES_USER` и `POSTGRES_PASSWORD` |
| Схема внутри базы | `access`, позднее `flags` | Миграции Alembic |
| Таблицы | `access.users`, `access.sessions` | Миграции Alembic |
| Пользователь приложения | Первый Admin | CLI LOTTY после применения миграции `access` |

`lotty_local` позволяет Python подключиться к PostgreSQL. Admin позволяет человеку войти в API LOTTY. Пароли задаются отдельно. Схема `access` группирует таблицы в базе `lotty`. Для `flags` позднее создаётся вторая схема в этой же базе, чтобы можно было связать `created_by` с `access.users.id` внешним ключом.

Здесь выбран PostgreSQL 17 для локальной разработки, асинхронный Psycopg 3 и параметры соединения отдельными переменными. Локальная роль PostgreSQL создаётся образом с широкими правами. Схему прав для развёрнутого окружения нужно проектировать отдельно, где мигратор и рабочий API могут подключаться разными ролями. [Переменные официального образа PostgreSQL](https://hub.docker.com/_/postgres)

## 2. Подготовь рабочий каталог и зависимости

```bat
cd /d "D:\aleks\Рабочий стол\pet project\LOTTY\lotty-backend"
uv --version
docker compose version
docker info
uv sync --locked
uv run python -m pytest
uv add pydantic-settings sqlalchemy "psycopg[binary]" alembic
```

Первые команды проверяют uv, Compose и доступ к работающему Docker. Сохрани исходный результат smoke-теста, чтобы отличать новую ошибку от уже существующей. `uv add` обновляет `pyproject.toml` и `uv.lock`. Кавычки оставь вокруг `psycopg[binary]`. В `pyproject.toml` в итоге должны быть четыре новые рабочие зависимости. Проверить разрешение lockfile можно повторным `uv sync --locked`.

## 3. Создай файлы окружения

В `lotty-backend/.env.example` запиши:

```dotenv
LOTTY_DB_NAME=lotty
LOTTY_DB_USER=lotty_local
LOTTY_DB_PASSWORD=replace-with-local-password
LOTTY_DB_HOST=127.0.0.1
LOTTY_DB_PORT=55432
LOTTY_LOG_LEVEL=INFO
```

| Поле | Откуда берётся реальное значение | Кто читает |
| --- | --- | --- |
| `LOTTY_DB_NAME` | Ты выбираешь имя локальной базы. Оставь `lotty`. | PostgreSQL через `POSTGRES_DB`, API, Alembic |
| `LOTTY_DB_USER` | Ты выбираешь имя локальной роли. Оставь `lotty_local`. | PostgreSQL через `POSTGRES_USER`, API, Alembic |
| `LOTTY_DB_PASSWORD` | Придумай отдельный локальный пароль и внеси его в `.env`. Для первого запуска удобно взять длинную случайную строку из букв и цифр. | PostgreSQL через `POSTGRES_PASSWORD`, API, Alembic |
| `LOTTY_DB_HOST` | `127.0.0.1` при запуске Python на Windows. В контейнере API Compose подставляет `postgres`. | API, Alembic |
| `LOTTY_DB_PORT` | `55432` при запуске Python на Windows. В сети Compose PostgreSQL слушает `5432`. | Compose публикует порт, API и Alembic используют соответствующий адрес |
| `LOTTY_LOG_LEVEL` | `INFO` по умолчанию, `DEBUG` для локальной диагностики при необходимости. | Настройки логов API |

Добавь в **корневой** `.gitignore` исключения `/lotty-backend/.env` и `/lotty-backend/.env.test`. В `.dockerignore` внутри `lotty-backend` исключи `.env`, `.env.test`, `.venv`, кеши и отчёты тестов. `.env.example` отслеживается Git. Затем:

```bat
copy .env.example .env
notepad .env
git check-ignore .env
```

В `.env` замени значение `replace-with-local-password`. Последняя команда должна вывести `.env`. Порядок загрузки закрепи явно. `docker compose --env-file .env` читает значения для `${...}` в Compose. Внутрь контейнеров попадают переменные, указанные в их `environment`. `uv run --env-file .env` передаёт значения процессу Python на Windows. Python читает окружение. Для контейнера этот же загрузчик работает с переменными, переданными Compose. Убери оставшиеся от экспериментов `LOTTY_*` из текущего сеанса CMD, если они переопределяют локальные значения. [Подстановка переменных в Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)

## 4. Подними PostgreSQL

Создай `lotty-backend/compose.yaml`. На этом шаге добавь сервис `postgres` по следующему контракту. Сервис `api` появится на шаге 9.

| Поле Compose | Значение |
| --- | --- |
| `image` | `postgres:17` |
| `environment.POSTGRES_DB` | `${LOTTY_DB_NAME:?set LOTTY_DB_NAME}` |
| `environment.POSTGRES_USER` | `${LOTTY_DB_USER:?set LOTTY_DB_USER}` |
| `environment.POSTGRES_PASSWORD` | `${LOTTY_DB_PASSWORD:?set LOTTY_DB_PASSWORD}` |
| `ports` | `127.0.0.1:${LOTTY_DB_PORT:-55432}:5432` |
| `volumes` | `postgres_data:/var/lib/postgresql/data`, плюс объявление именованного тома в корне файла |
| `healthcheck.test` | `CMD-SHELL` и `pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"` |
| Интервалы healthcheck | `interval: 5s`, `timeout: 3s`, `retries: 10`, `start_period: 5s` |

`$$` оставляет подстановку shell внутри контейнера. База и роль создадутся при первом `up` с новым томом. PostgreSQL хранит их внутри тома между запусками. Изменение пароля или имени базы в `.env` само по себе не обновляет существующую роль или базу. Для проверки текущего подключения сначала сверяй параметры с первоначальной инициализацией. [Как образ PostgreSQL инициализирует каталог данных](https://hub.docker.com/_/postgres)

```bat
docker compose --env-file .env config --quiet
docker compose --env-file .env up -d --wait postgres
docker compose --env-file .env ps
docker compose --env-file .env exec postgres psql -U lotty_local -d lotty -c "SELECT current_database(), current_user;"
```

Ожидаемый результат: сервис `healthy`, SQL возвращает `lotty` и `lotty_local`. Здесь имена совпадают с примером `.env`. Если их меняешь, подставь свои. Проверка через `exec` подтверждает существование базы и роли. Подключение с хоста и пароль проверишь через Alembic на шаге 7. В DBeaver при желании используй хост `127.0.0.1`, порт `55432`, базу `lotty`, пользователя `lotty_local` и пароль из `.env`.

## 5. Напиши загрузчик настроек и фабрику сессий

В `lotty-backend/src/lotty/bootstrap/settings.py` создай `Settings` на основе `BaseSettings`. Один префикс `LOTTY_`. Поля Python: `db_name`, `db_user`, `db_password`, `db_host`, `db_port`, `log_level`. Имя базы, имя пользователя, хост и пароль непустые, порт от 1 до 65535. `db_password` хранится как `SecretStr`. Для `log_level` задай default `INFO` и перечисление разрешённых уровней. Значения БД обязательны. Тесты передают настройки явно или проверяют загрузчик с подставленным окружением.

В `lotty-backend/src/lotty/shared/infrastructure/postgres.py` сделай следующие части:

1. Функция сборки SQLAlchemy `URL.create`. Получает драйвер `postgresql+psycopg`, `username`, `password`, `host`, `port`, `database` отдельными аргументами. Доставай содержимое `SecretStr` только в этой точке. URL с паролем руками не склеивай: специальные символы могут изменить смысл строки подключения. [SQLAlchemy URL.create](https://docs.sqlalchemy.org/en/20/core/engines.html#creating-urls-programmatically)
2. Функция создания `AsyncEngine` через `create_async_engine`. Один engine на приложение. Настрой проверку живости соединений в пуле и конечный таймаут подключения. Создание engine само не выполняет SQL. Для мигратора создай отдельный engine в `env.py` на том же URL.
3. Фабрика `async_sessionmaker` создаёт отдельную `AsyncSession` на прикладную операцию. Прикладная операция открывает транзакцию и отвечает за commit, rollback и закрытие. Репозиторий получает уже открытую сессию. Проверка readiness открывает короткое соединение самостоятельно.
4. Общий `DeclarativeBase` для PostgreSQL, например `shared/infrastructure/postgres_models.py`. Модели `access` и `flags` наследуются от него и остаются в своих модулях. Это позволяет Alembic получить единый `Base.metadata` с внешними ключами между схемами. Файл с Base не импортирует модели модулей.

Связь зависимостей: `bootstrap/settings.py` читает окружение → `bootstrap/api.py` передаёт параметры в адаптер → адаптер создаёт engine и фабрику сессий. Прикладной слой не читает окружение и не импортирует bootstrap.

## 6. Подключи ресурсы к FastAPI

В `bootstrap/api.py` объяви отдельную функцию `lifespan(app)` и подключи её через `app = FastAPI(lifespan=lifespan)`. Сохрани точку запуска `lotty.bootstrap.api:app`. Вызови `Settings()` внутри `lifespan`, чтобы прочитать окружение при запуске приложения. Передай поля настроек в `create_url`, создай engine и фабрику сессий, положи их в `app.state`. На `yield` FastAPI начинает обслуживать запросы. В `finally` вызови `await engine.dispose()`. При локальном запуске `.env` читает `uv run --env-file .env`.

Сохрани `GET /health` с ответом `200 {"ok": 200}`. `GET /ready` выполняет короткую проверку PostgreSQL и после первой миграции сравнивает набор фактических ревизий БД с ожидаемыми head. Недоступность, таймаут или отставшая схема дают 503. До первой ревизии достаточно подключения и `SELECT 1`. Предусмотри границу по времени для всей проверки. Успешный ответ может быть `200 {"status":"ready"}`. Ошибка readiness использует общий формат ошибок и не раскрывает адрес или пароль.

В тестах, которым нужен lifecycle, задай тестовые `LOTTY_DB_*` через `monkeypatch.setenv` до входа в `with TestClient(app)`. Тестовые значения прочитаются при вызове `Settings()` внутри `lifespan`. Случай с закрытой PostgreSQL должен сохранять работающий `/health`, поскольку создание engine не требует успешного SQL.

## 7. Подготовь Alembic и проверь подключение

Из `lotty-backend`, один раз и только пока этих файлов нет:

```bat
uv run alembic init -t async migrations/postgres
```

Ожидаемая структура:

```text
lotty-backend/
├── alembic.ini
└── migrations/
    └── postgres/
        ├── env.py
        ├── script.py.mako
        └── versions/
```

1. В `alembic.ini` проверь `script_location`, удобно привязать его к каталогу самого ini через `%(here)s/migrations/postgres`. Убери строку подключения из шаблона ini.
2. В `env.py` используй тот же `Settings`, что в API, и общий построитель URL. Передавай объект URL напрямую в асинхронный engine. Для online-миграций сохрани схему из шаблона Alembic с `connection.run_sync`. Используй краткоживущее соединение с `NullPool` и освобождай engine после выполнения. [Асинхронный Alembic](https://alembic.sqlalchemy.org/en/latest/cookbook.html#using-asyncio-with-alembic)
3. Установи `target_metadata = Base.metadata`. После появления ORM-моделей импортируй их явно в `env.py` или в отдельном модуле сборки metadata. Добавь `include_schemas=True` для генерации миграций. Если подключение видит посторонние схемы, ограничь просмотр схемами LOTTY. Для первой ревизии явно пропиши создание схемы `access`. Для таблицы версий Alembic используй общую схему `public`, доступную до миграций.
4. Проверь настройки Alembic:

```bat
uv run --env-file .env alembic current
uv run --env-file .env alembic heads
```

`current` подключается через настройки приложения. На этом шаге пустой вывод о ревизии ожидаем: миграций ещё нет. `heads` читает файлы миграций и сам по себе не доказывает, что пароль и подключение работают.

## 8. Напиши модели `access` и первую ревизию

1. Создай `src/lotty/access/infrastructure/postgres/models.py`. Определи ORM-модели с явной схемой `access` и именами таблиц из [ТЗ модуля доступа](access.md#4-хранение). Перенеси оттуда UUID, nullable, ограничения, внешние ключи, индекс сессий и составной ключ ролей. Не добавляй поля по аналогии с другими проектами.
2. Подключи модели к `target_metadata`. Создай первую ревизию вручную командой ниже. При дальнейшем использовании `--autogenerate` проверяй изменения глазами. Создание схемы и вставку служебной строки нужно описать явно.

```bat
uv run --env-file .env alembic revision -m "create access schema"
```

3. В `upgrade` соблюдай порядок: создать схему `access` → создать `users` → создать `user_roles` и `sessions` с внешними ключами → создать `admin_guard` → вставить строку `id=1`. В `downgrade` удаляй объекты в обратном порядке, начиная с зависимых таблиц. Не вставляй пароль или учётную запись администратора в миграцию.
4. Примени ревизию и сверь состояние:

```bat
uv run --env-file .env alembic upgrade head
uv run --env-file .env alembic current
uv run --env-file .env alembic heads
docker compose --env-file .env exec postgres psql -U lotty_local -d lotty -c "SELECT tablename FROM pg_tables WHERE schemaname = 'access' ORDER BY tablename;"
docker compose --env-file .env exec postgres psql -U lotty_local -d lotty -c "SELECT id FROM access.admin_guard;"
```

Должны появиться `admin_guard`, `sessions`, `user_roles`, `users`, строка guard `1` и одинаковая ревизия в `current` и `heads`. Второй `upgrade head` оставляет то же состояние. Проверку downgrade и повторного upgrade выполняй на отдельной пустой тестовой базе: откат схемы удаляет таблицы и данные. Для `flags` впоследствии добавь новую ревизию после `access`. Порядок там: схема `flags`, `feature_flags`, `flag_changes`, `creation_requests` с внешними ключами к `access` и `flags`. Поля и ограничения заданы в [ТЗ флагов](flags-and-access.md#4-postgresql).

## 9. Собери API в Docker и проверь оба способа запуска

Локальный запуск для разработки. Оставь PostgreSQL из Compose, в отдельном CMD из `lotty-backend` выполни:

```bat
uv run --env-file .env uvicorn lotty.bootstrap.api:app --reload
```

Проверь из второго окна CMD:

```bat
curl.exe -i http://127.0.0.1:8000/health
curl.exe -i http://127.0.0.1:8000/ready
```

Обе ручки дают 200 после миграции. Останови локальный Uvicorn через Ctrl+C перед запуском контейнера API, чтобы освободить порт 8000.

Создай рабочий `lotty-backend/Dockerfile` в корне backend. На момент написания есть пустой `src/Dockerfile`. Для нового файла используй образ с Python 3.14, установку через uv из lockfile, копирование исходников, конфигурации Alembic и миграций, запуск Uvicorn на `0.0.0.0:8000`. Зависимости разработки контейнеру API не нужны. Установка пакета должна включать `src/lotty`, чтобы импорт `lotty.bootstrap.api:app` работал в образе.

В `compose.yaml` добавь сервис `api` с `build: .`, публикацией `127.0.0.1:8000:8000` и зависимостью от `postgres` с условием `service_healthy`. В `environment` явно передай `LOTTY_DB_NAME`, `LOTTY_DB_USER`, `LOTTY_DB_PASSWORD`, `LOTTY_LOG_LEVEL` из файла окружения, а `LOTTY_DB_HOST` задай как `postgres` и `LOTTY_DB_PORT` как строку `5432`. Эти два значения совпадают с адресом БД внутри сети Compose. Выполни миграции отдельной командой:

```bat
docker compose --env-file .env up -d --wait postgres
docker compose --env-file .env build api
docker compose --env-file .env run --rm api uv run --no-sync alembic upgrade head
docker compose --env-file .env up -d api
curl.exe -i http://127.0.0.1:8000/ready
```

Для этого примера Dockerfile оставляет uv и установленное окружение в рабочем образе, а команда запуска задана через CMD или Compose `command`, чтобы `compose run` мог подставить Alembic. После реализации CLI запускай создание первого Admin из контекста, где уже доступны переменные PostgreSQL. Вариант с Python на Windows:

```bat
uv run --env-file .env python -m lotty.access.cli bootstrap-admin --login admin --display-name "Administrator"
```

Пароль Admin вводится интерактивно. Это первый пользователь приложения. Дальше переходи к входу и `/api/v1/auth/me` из [ТЗ доступа](access.md).

## 10. Выдели тестовую БД и проведи приёмку

Создай локальный `.env.test` с теми же именами переменных. Укажи `LOTTY_DB_NAME=lotty_test`, `LOTTY_DB_USER=lotty_test`, свой тестовый пароль и `LOTTY_DB_PORT=55433`. Хост остаётся `127.0.0.1`. Запускай тестовую PostgreSQL отдельным Compose-проектом, чтобы получить другой контейнер и отдельный именованный том:

```bat
docker compose -p lotty-test --env-file .env.test up -d --wait postgres
uv run --env-file .env.test alembic upgrade head
uv run --env-file .env.test python -m pytest
docker compose -p lotty-test --env-file .env.test down
```

Интеграционные фикстуры проверяют, что задана тестовая конфигурация и имя БД — `lotty_test`, до очистки или отката схемы. Перед командами в CMD проверь, что ранее выставленные `LOTTY_*` не переопределяют `.env.test`. Тесты без БД должны запускаться обычной `uv run python -m pytest` или отдельной командой для unit/smoke, которую укажешь в runbook после появления интеграционного набора.

| Симптом | Что проверить |
| --- | --- |
| `port is already allocated` | Свободен ли порт хоста. Меняй `LOTTY_DB_PORT` в `.env` и локальное подключение. Порт контейнера остаётся 5432. |
| `connection refused` | Запущен ли контейнер, опубликован ли порт, выбран ли правильный адрес для Windows или Compose. |
| `password authentication failed` | Совпадают ли настройки с ролью в существующем томе. `healthy` не доказывает пароль клиентского подключения. |
| `database does not exist` | Совпадает ли `LOTTY_DB_NAME` с базой, созданной при первом запуске тома. |
| `relation access.users does not exist` | Сверь `alembic current` и `heads` через тот же файл окружения, что использует API. |
| `/health` 200, `/ready` 503 | Проверь доступность PostgreSQL, таймаут запроса и ревизию БД. |

Для обычной остановки используй `docker compose --env-file .env down`, который сохраняет именованный том. После перезапуска повтори `alembic current` и запрос списка таблиц. Запиши в [инструкцию запуска](../getting_started/start.md) команды, которые реально прошли у тебя, и ожидаемые ответы. Инфраструктура принята, когда свежая локальная база поднимается по инструкции, первая миграция создаёт все четыре таблицы, `/ready` различает актуальную схему и недоступную БД, а тестовый запуск использует отдельную базу и том.
