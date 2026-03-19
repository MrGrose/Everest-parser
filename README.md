# Everest parser

Парсер данных из `fedresurs.ru` и `kad.arbitr.ru` с сохранением результатов в PostgreSQL.

Поток данных: `ИНН -> Fedresurs -> номер дела -> KAD -> PostgreSQL`.

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)
[![Playwright](https://img.shields.io/badge/Playwright-Chromium-informational)](https://playwright.dev/python/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-red)](https://www.sqlalchemy.org/)
[![Poetry](https://img.shields.io/badge/Poetry-pyproject.toml-60A5FA)](https://python-poetry.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)](https://docs.docker.com/compose/)

## Быстрый старт (Docker)

Рекомендуемый способ запуска - через Docker Compose.

1. Подготовьте входные файлы:
   - `data/fed/*.xlsx` с колонкой `ИНН`;
   - `data/kad/*.xlsx` с колонкой `№ дела` (нужно для режима `KAD_ONLY=true`).
2. Создайте `.env` (по примеру) и проверьте базовые переменные БД.
3. Поднимите только PostgreSQL:

```bash
make up-db
```

4. Запустите нужный режим:

```bash
make run-full
```

5. Смотрите логи:

```bash
make logs
```

## Локальный запуск (без Docker)

Локальный запуск поддерживается для отладки. Основной и рекомендуемый способ запуска - Docker Compose.

1. Установите зависимости:

```bash
poetry install
poetry run playwright install --with-deps chromium
```

2. Поднимите PostgreSQL в контейнере:

```bash
make up-db
```

3. Экспортируйте переменные окружения для локального процесса:

```bash
export DATABASE_URL="postgresql://user:pass@127.0.0.1:5438/bankruptcy"
export DATA_FED_DIR="$(pwd)/data/fed"
export DATA_KAD_DIR="$(pwd)/data/kad"
export LOG_LEVEL=INFO
```

4. Запустите приложение:

```bash
poetry run python -m src.main
```

Если KAD нестабилен при локальном запуске, используйте более мягкие параметры:

```bash
export PLAYWRIGHT_HEADLESS=false
export PARSER_PAGE_TIMEOUT_MS=120000
export PARSER_MAX_RETRIES=5
export PARSER_SLOW_MO_MS=400
poetry run python -m src.main
```

## Режимы запуска

Режим задается переменными в `.env` (приоритет: `FEDRESURS_ONLY` -> `KAD_ONLY` -> полный пайплайн).

Если одновременно заданы `FEDRESURS_ONLY=true` и `KAD_ONLY=true`, используется `FEDRESURS_ONLY`.

1. `FEDRESURS_ONLY=true`  
   Парсинг только Fedresurs по ИНН, сохранение в `fedresurs_data`.

2. `KAD_ONLY=true`  
   Парсинг только KAD по списку дел из `data/kad/*.xlsx`, сохранение в `kad_data`.

3. Полный пайплайн (по умолчанию)  
   Не задавайте `FEDRESURS_ONLY` и `KAD_ONLY`.  
   Логика: `ИНН -> Fedresurs -> case_number -> KAD`.

## Формат входных файлов

- Для `data/fed/*.xlsx` обязательна колонка `ИНН`.
- Для `data/kad/*.xlsx` обязательна колонка `№ дела`.
- Пустые или некорректные строки пропускаются с предупреждением в логах.
- Если по ИНН данные не найдены, это считается валидным результатом, а не падением.

## Makefile команды

- `make up-db` - поднять только PostgreSQL в фоне.
- `make run-full` - запустить полный пайплайн (Fedresurs + KAD).
- `make run-fed` - запустить только Fedresurs (по ИНН).
- `make run-kad` - запустить только KAD (по номерам дел).
- `make test-mas` - запустить интеграционный автотест для сценария 100+ входов.
- `make logs` - показать логи парсера.
- `make up-b` - поднять все сервисы с пересборкой образа.
- `make down` - остановить все сервисы.
- `make down-v` - остановить и удалить тома (сбросить БД).

## Конфигурация

При запуске через Docker Compose переменные читаются из `.env`.

Основные параметры:
- `DATABASE_URL` - строка подключения к БД парсера (в контейнере: хост `db`, порт `5432`).
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` - параметры контейнера БД.
- `POSTGRES_PORT` - порт БД на хосте (по умолчанию `5438`).
- `DATA_FED_DIR` - путь к файлам Fedresurs (по умолчанию `/app/data/fed`).
- `DATA_KAD_DIR` - путь к файлам KAD (по умолчанию `/app/data/kad`).
- `LOG_TO_FILE` - писать логи в файл (`true/false`, по умолчанию `false`).
- `LOG_FILE_PATH` - путь к файлу логов при `LOG_TO_FILE=true`.
- `LOG_LEVEL` - `INFO`, `WARNING`, `ERROR`.
- `PARSER_MAX_RETRIES` - число повторных попыток.
- `PARSER_RETRY_BASE_DELAY` - базовая задержка retry в секундах.
- `PARSER_MIN_DELAY`, `PARSER_MAX_DELAY` - пауза между действиями на сайте.
- `PARSER_CONCURRENCY` - конкурентность обработки ИНН.
- `PARSER_PAGE_TIMEOUT_MS` - таймаут ожиданий Playwright.
- `PARSER_SLOW_MO_MS` - замедление действий Playwright.
- `PLAYWRIGHT_HEADLESS` - headless режим (`true/false`).
- `PROXY_SERVER` - прокси для Playwright.
- `FEDRESURS_ONLY` - режим только Fedresurs.
- `KAD_ONLY` - режим только KAD.

## Логирование и устойчивость

- По умолчанию логи идут в stdout.
- Формат: `%(asctime)s [%(levelname)s] %(message)s`.
- `INFO` - успешные шаги.
- `WARNING` - retry, отсутствие данных, некорректные строки.
- `ERROR` - ошибки после исчерпания попыток.

Временные сетевые ошибки обрабатываются через retry с экспоненциальной задержкой. Между действиями используются случайные паузы и ротация User-Agent, чтобы снизить риск блокировки.

## Докачка

Состояние обработки хранится в `parse_task_state`:
- `in_progress` - запись взята в работу;
- `done` - обработка завершена (включая кейс "данные не найдены");
- `failed` - обработка завершилась ошибкой.

Поведение при повторном запуске:
- в тот же день сущности со статусом `done` пропускаются;
- задачи со статусом `failed` пробуются повторно.
- в полном пайплайне (`ИНН -> FED -> KAD`) пропуск ИНН выполняется по статусу `parse_task_state=done`, чтобы не терять шаг KAD после частично успешного прогона.

## Модели

`fedresurs_data`:
- `id` (PK)
- `inn` (String, INDEX)
- `case_number` (String, nullable)
- `last_date` (DATE, nullable)
- `parsed_day` (DATE) - день парсинга (UTC), для уникальности
- `parsed_at` (TIMESTAMP)

`kad_data`:
- `id` (PK)
- `case_number` (String, INDEX)
- `last_date` (DATE, nullable)
- `document` (TEXT, nullable)
- `document_name` (TEXT, nullable)
- `parsed_day` (DATE) - день парсинга (UTC), для уникальности
- `parsed_at` (TIMESTAMP)

`parse_task_state`:
- `id` (PK)
- `entity_type` (`inn` или `case`)
- `entity_id` (ИНН или номер дела)
- `run_day` (DATE) - день запуска (UTC)
- `status` (`in_progress` / `done` / `failed`)
- `attempts` (Integer) - число попыток в текущий день
- `last_error` (TEXT, nullable) - последняя ошибка
- `updated_at` (TIMESTAMP)

Таблицы создаются автоматически через `create_all()` при первом запуске. Для полного сброса БД используйте:

```bash
docker compose down -v && docker compose up --build
```

## Производительность (живой прогон)

- Вход: 100 ИНН (тестовые значения) из data/fed/*.xlsx
- Длительность: около 46 минут.
- Результат: пайплайн завершился без падения процесса.

Ориентир времени на 100+ ИНН: 40-60 минут при щадящих настройках (`PARSER_CONCURRENCY=1`, задержки `2-5` сек).

## Автотест массового ввода (100+)


- Тест tests/test_massive.py
- В тесте на лету генерируется xlsx-файл с 100+ ИНН (без тестовых файлов в репозитории)
- Тип теста: интеграционный smoke-тест пайплайна
- Проверяет: чтение 100+ ИНН и корректный проход main_async без ERROR/CRITICAL
- Примечание: используется monkeypatch run_ingestion, поэтому тест не обращается к реальным сайтам

Запуск:

```bash
make test-mas
```

## Проверка результата в БД

После запуска можно быстро проверить, что данные записаны в PostgreSQL:

```bash
docker compose exec db psql -U "${POSTGRES_USER:-user}" -d "${POSTGRES_DB:-bankruptcy}" -c "SELECT id, inn, case_number, last_date, parsed_at FROM fedresurs_data ORDER BY id DESC LIMIT 10;"
```

```bash
docker compose exec db psql -U "${POSTGRES_USER:-user}" -d "${POSTGRES_DB:-bankruptcy}" -c "SELECT id, case_number, last_date, document_name, parsed_at FROM kad_data ORDER BY id DESC LIMIT 10;"
```

```bash
docker compose exec db psql -U "${POSTGRES_USER:-user}" -d "${POSTGRES_DB:-bankruptcy}" -c "SELECT entity_type, entity_id, status, attempts, updated_at FROM parse_task_state ORDER BY id DESC LIMIT 20;"
```

## Почему Playwright

Сайты `fedresurs.ru` и `kad.arbitr.ru` используют динамическую подгрузку и сложный UI. Playwright:
- запускает полноценный Chromium в headless режиме;
- работает с вкладками, ожиданиями и DOM селекторами;
- обычно устойчивее к UI изменениям, чем парсинг сырых HTML ответов.

## Пример запуска

Тестовые ИНН: `231138771115, 7707083893, 7719402047`.

1. Подготовьте файл, например `data/fed/input.xlsx`, с колонкой `ИНН`.
2. Запустите:

```bash
make run-full
```

Демонстрация:

![Демонстрация работы](demo.gif)