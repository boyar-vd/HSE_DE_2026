# Практика занятия 1 — пошаговая инструкция

**Цель:** запустить PostgreSQL и MinIO через Docker Compose, сгенерировать CSV с 1000 заказами, загрузить его в MinIO, затем перенести данные в таблицу `stg.orders` PostgreSQL и проверить результат в DBeaver.

Сценарий: **Python на ноутбуке → CSV в MinIO → Python на ноутбуке → PostgreSQL → DBeaver**.

Нужны Docker Desktop, DBeaver Community и Python 3.10+. Команды Docker выполняем в терминале ноутбука из папки `lesson_1`; SQL — в DBeaver. Python-скрипты этого занятия запускаются на ноутбуке в виртуальном окружении.

## Шаг 1. Проверьте Docker и откройте папку занятия

Запустите Docker Desktop и дождитесь готовности Docker Engine. В терминале:

```bash
docker version
docker compose version
```

В `docker version` должны быть разделы Client и Server. Если Server недоступен, проверьте, запущен ли Docker Desktop. В Windows используйте Linux containers и WSL 2 backend.

Из корня клонированного репозитория `HSE_DE_2026` перейдите в практику:

```bash
cd lesson_1
```

Структура папки:

```text
lesson_1/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── init/
│   └── init.sql
└── scripts/
    ├── generate_and_upload.py
    ├── load_to_postgres.py
    └── requirements.txt
```

`.env` и `.venv` создаются локально и в Git не публикуются.

## Шаг 2. Создайте `.env` и проверьте подключения

Скопируйте пример, если `.env` ещё нет.

**macOS / Linux:**

```bash
cp .env.example .env
```

**Windows, PowerShell:**

```powershell
Copy-Item .env.example .env
```

**Windows, cmd:**

```cmd
copy .env.example .env
```

Если `.env` уже существует, проверьте его настройки без перезаписи паролей:

```env
POSTGRES_USER=de_user
POSTGRES_PASSWORD=de_password
POSTGRES_DB=raw_data
POSTGRES_PORT=15432
MINIO_ROOT_USER=minio_admin
MINIO_ROOT_PASSWORD=minio_password
MINIO_API_PORT=19000
MINIO_CONSOLE_PORT=19001
```

| Подключение с ноутбука | Адрес | Учебные данные для входа |
|---|---|---|
| PostgreSQL / DBeaver | `localhost:15432` | База `raw_data`, `de_user` / `de_password` |
| MinIO S3 API / Python | `http://localhost:19000` | `minio_admin` / `minio_password` |
| MinIO Console / браузер | `http://localhost:19001` | `minio_admin` / `minio_password` |

Порты и имена переменных соответствуют остальным занятиям курса. Каждое занятие использует свой Compose-проект и свои тома. Перед запуском остановите другой учебный стенд, если он занимает эти порты: выполните `docker compose stop` **из его папки**, затем вернитесь в `lesson_1`.

Внутри Docker-сети адреса другие: `postgres:5432` и `minio:9000`. Публикация порта `15432:5432` означает: порт `15432` на ноутбуке ведёт на порт `5432` внутри PostgreSQL. Внешние порты привязаны к `127.0.0.1`.

## Шаг 3. Разберите Docker Compose

Откройте `docker-compose.yml`. Имя проекта — `hse_de_lesson_1`. Compose формирует имена контейнеров автоматически, как в других занятиях:

| Сервис | Имя контейнера при обычном запуске | Назначение |
|---|---|---|
| `postgres` | `hse_de_lesson_1-postgres-1` | Реляционная база данных |
| `minio` | `hse_de_lesson_1-minio-1` | S3-совместимое объектное хранилище |
| `storage-init` | `hse_de_lesson_1-storage-init-1` | Однократное создание бакета `landing-zone` |

Фиксированные `container_name` не нужны. В командах используем имя **сервиса**, например `docker compose logs postgres`, а не полное имя контейнера.

Что задаёт Compose:

- Образы PostgreSQL 15 и MinIO, используемые в учебном стеке.
- Внешние порты из `.env`; внутренние порты сервисов остаются стандартными.
- Именованные тома `pg_data` и `minio_data`, сохраняющие данные между запусками.
- Проверки готовности PostgreSQL и MinIO.
- Запуск `storage-init` после готовности MinIO. Он создаёт бакет, если его ещё нет, и завершается.

Проверьте конфигурацию:

```bash
docker compose config --quiet
```

Команда проверяет YAML и подстановку переменных. При успехе обычно ничего не выводит.

## Шаг 4. Посмотрите SQL-инициализацию PostgreSQL

Откройте `init/init.sql`:

```sql
CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE IF NOT EXISTS stg.orders (
    id SERIAL PRIMARY KEY,
    order_id UUID UNIQUE NOT NULL,
    order_date TIMESTAMP NOT NULL,
    user_id INT NOT NULL,
    amount NUMERIC(10, 2) NOT NULL,
    status VARCHAR(50) NOT NULL,
    loaded_at TIMESTAMP DEFAULT now()
);
```

`stg` — схема для загруженных данных, `order_id` — уникальный идентификатор заказа, `loaded_at` — техническое время загрузки строки.

PostgreSQL выполняет файлы из `init` только при первом создании базы в пустом томе. Обычный перезапуск не очищает данные и не повторяет инициализацию.

## Шаг 5. Запустите инфраструктуру

```bash
docker compose up -d
docker compose ps -a
docker compose logs storage-init
```

- `up -d` запускает сервисы в фоне. При первом запуске скачивает образы.
- `ps -a` показывает также завершившийся одноразовый сервис.
- `logs storage-init` показывает результат создания бакета.

**Ожидаем:**

- `postgres` и `minio` — `Up (healthy)`; сначала возможен статус `health: starting`.
- `storage-init` — `Exited (0)`.
- В его журнале есть `Bucket landing-zone ready.`.

`Exited (0)` для `storage-init` означает успешное завершение, а не ошибку. Повторный запуск не удаляет существующий бакет и его объекты.

При проблемах:

```bash
docker compose logs --tail 100 postgres
docker compose logs --tail 100 minio
docker compose logs --tail 100 storage-init
```

Если порт занят, проверьте `docker ps` и остановите соответствующий учебный стенд из его папки. Для обычной работы менять согласованные порты не требуется.

## Шаг 6. Создайте виртуальное окружение и установите зависимости

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r scripts/requirements.txt
```

**Windows, PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r scripts/requirements.txt
```

Если PowerShell блокирует активацию, можно обращаться к Python окружения напрямую, без изменения политики выполнения:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r scripts/requirements.txt
```

В таком случае в следующих шагах вместо `python` используйте `.\.venv\Scripts\python.exe`.

**Windows, cmd:**

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r scripts\requirements.txt
```

Если команда `python` не найдена в Windows, для создания окружения можно использовать `py -3 -m venv .venv`.

Проверьте зависимости в выбранном окружении:

```bash
python -c "import boto3, psycopg2, faker, dotenv; print('OK')"
```

**Ожидаем:** `OK`. Устанавливаются boto3 для S3, psycopg2 для PostgreSQL, Faker и python-dotenv.

## Шаг 7. Разберите два Python-скрипта

Откройте файлы в `scripts`:

| Скрипт | Что делает |
|---|---|
| `generate_and_upload.py` | Генерирует 1000 заказов, формирует CSV в памяти и загружает его в `s3://landing-zone/orders/orders.csv` |
| `load_to_postgres.py` | Читает CSV из MinIO и вставляет заказы в `stg.orders` |

Оба скрипта читают учётные данные из `.env`. Поскольку они работают на ноутбуке, S3 endpoint — `localhost` с `MINIO_API_PORT`, PostgreSQL — `localhost` с `POSTGRES_PORT`. По умолчанию это `19000` и `15432`.

Поля заказов: `order_id`, `order_date`, `user_id`, `amount`, `status`. Статусы — `new`, `processing`, `delivered`, `cancelled`. Состав данных и их обработка одинаковы при любом способе настройки портов.

Вставка использует `ON CONFLICT (order_id) DO NOTHING`: повторная загрузка **того же файла** не добавляет дубли заказов.

## Шаг 8. Подключите DBeaver к PostgreSQL

Создайте подключение PostgreSQL:

| Поле | Значение |
|---|---|
| Host | `localhost` |
| Port | `15432` |
| Database | `raw_data` |
| Username | `de_user` |
| Password | `de_password` |

Нажмите Test Connection; при первом подключении скачайте предложенный JDBC-драйвер. В дереве базы откройте схему `stg`, таблицу `orders`. На свежем стенде таблица пока пустая.

Если меняли `.env`, используйте свои значения. На занятиях 1–2 учебная база называется `raw_data`, в заданиях с маркетинговым календарём — `marketing`; адрес PostgreSQL, порт и стандартный пользователь остаются согласованными.

## Шаг 9. Сгенерируйте CSV и загрузите его в MinIO

**Где:** терминал в `lesson_1`, виртуальное окружение активно.

```bash
python scripts/generate_and_upload.py
```

В Windows также можно использовать путь `scripts\generate_and_upload.py`.

**Ожидаем:**

```text
Uploaded 1000 orders to s3://landing-zone/orders/orders.csv
```

Откройте **http://localhost:19001** и войдите с `minio_admin` / `minio_password`. В бакете `landing-zone` найдите `orders/orders.csv`. Файл содержит заголовок и 1000 строк данных.

Console работает на порту `19001`, а Python обращается к S3 API на `19000`. Это два интерфейса одного сервиса.

## Шаг 10. Загрузите данные из MinIO в PostgreSQL

**Где:** тот же терминал и виртуальное окружение.

```bash
python scripts/load_to_postgres.py
```

**Ожидаем:**

```text
Loaded 1000 orders into stg.orders
```

Скрипт скачивает существующий CSV, преобразует значения и вставляет строки в таблицу. Сообщение показывает число прочитанных заказов; при повторе часть или все строки могут быть пропущены по уникальному ключу.

## Шаг 11. Проверьте результат в DBeaver

**Где:** SQL-редактор подключения к `raw_data`.

```sql
-- На свежем стенде после одной генерации и загрузки: 1000 строк.
SELECT count(*) AS orders_count
FROM stg.orders;

-- Поля данных и технические поля загрузки.
SELECT *
FROM stg.orders
ORDER BY id
LIMIT 5;

-- Сколько заказов каждого статуса.
SELECT status, count(*) AS orders_count
FROM stg.orders
GROUP BY status
ORDER BY orders_count DESC;

-- Диапазон и среднее значение суммы заказа.
SELECT min(amount), max(amount), avg(amount)
FROM stg.orders;
```

Распределение статусов и суммы случайные: фиксированных контрольных значений для них нет. На свежем стенде после одной генерации количество заказов равно 1000.

## Шаг 12. Проверьте повторную загрузку

Повторите **только загрузку**, не генерацию:

```bash
python scripts/load_to_postgres.py
```

В DBeaver:

```sql
SELECT count(*) AS orders_count
FROM stg.orders;
```

**Ожидаем:** количество не изменилось — на свежем стенде осталось 1000 строк. Это идемпотентность загрузки того же входа по `order_id`.

Если снова выполнить `generate_and_upload.py`, он создаст другие UUID и заменит объект CSV в MinIO новым набором. Загрузка такого файла добавит новые заказы. Поэтому повтор генерации и повтор загрузки одного файла дают разные результаты.

## Завершение работы

**Где:** терминал в `lesson_1`.

```bash
docker compose down
```

Команда останавливает и удаляет контейнеры и сеть проекта. Именованные тома с данными сохраняются. Для продолжения:

```bash
docker compose up -d
```

Повторное создание бакета безопасно: `storage-init` использует `--ignore-existing`. Данные PostgreSQL и MinIO относятся к проекту `hse_de_lesson_1`; другие занятия имеют собственные проекты и данные.

## Типичные проблемы

| Симптом | Что проверить |
|---|---|
| Docker Engine недоступен | Docker Desktop запущен; `docker version` показывает Server |
| Порт занят | `docker ps`; другой учебный стенд остановлен на 15432 / 19000 / 19001 |
| Нет бакета `landing-zone` | `docker compose logs storage-init`; после готовности MinIO повторить `docker compose run --rm storage-init` |
| Скрипт не видит S3 | MinIO healthy, `MINIO_API_PORT=19000`, endpoint для ноутбука — `localhost`, не имя сервиса `minio` |
| DBeaver или скрипт не подключается к БД | PostgreSQL healthy, порт 15432, база raw_data, настройки `.env` |
| Пароль PostgreSQL не подходит | Пароль в существующем томе не меняется от редактирования `.env`; используйте настройки, с которыми создавалась база |
| Нет таблицы `stg.orders` | SQL-инициализация выполняется только при первом создании базы; проверьте журнал PostgreSQL и выбранный проект |
| `ModuleNotFoundError` | Используется Python из `.venv`, зависимости установлены в это окружение |
| PowerShell блокирует активацию | Запускать `.\.venv\Scripts\python.exe` напрямую |
| Строк больше 1000 | Генератор запускали повторно: новые UUID добавляют новые заказы. Для проверки повторной загрузки используйте один и тот же файл |

## Что важно запомнить

- Compose-проект определяет группу сервисов, их сеть и тома. Имена контейнеров формируются автоматически.
- Адреса внутри Docker и адреса с ноутбука различаются. В Python и DBeaver этого занятия используем внешние порты из `.env`.
- MinIO хранит объект CSV, PostgreSQL — строки таблицы. Перенос выполняет наш Python-скрипт.
- Том сохраняет данные после остановки контейнера; обычный перезапуск не очищает таблицы.
- Уникальный `order_id` позволяет повторно загрузить один файл без дублей.
