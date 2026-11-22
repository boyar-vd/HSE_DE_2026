# Практика занятия 2 — пошаговая инструкция (macOS + Windows)

**Тема:** оркестрация ETL-пайплайнов в Apache Airflow.

**Цель:** поднять локальный стенд Airflow + PostgreSQL + MinIO, запустить готовый DAG с заказами, проверить результат и идемпотентность, затем самостоятельно добавить сенсор, ожидающий CSV в S3-бакете.

**Что должно быть в итоге:**

- Airflow доступен в браузере, scheduler выполняет задачи.
- Бакет `landing-zone` создаётся автоматически.
- DAG `orders_etl` генерирует и загружает 1000 заказов в `stg.orders`.
- DAG `orders_s3_sensor` ожидает внешнюю пачку и загружает её после появления файла.
- Повторная обработка той же пачки не создаёт дубли.

**Что установить заранее:** Docker Desktop и DBeaver Community. Python на компьютере для основной практики не нужен: скрипты выполняются в контейнерах. Для дополнительной локальной проверки достаточно Python 3.10+.

> **Обозначения:** 🍎 — macOS/Linux; 🪟 — Windows PowerShell. Если ОС не указана, команда одинакова. Все команды после перехода в `lesson_2` выполняйте именно из этой папки. Стенд самостоятельный: все его файлы, схема БД и зависимости находятся здесь.

---

## Структура занятия

```text
lesson_2/
├── .env.example               # шаблон локальных настроек
├── .gitignore
├── .dockerignore
├── docker-compose.yml         # весь стенд и автоматическая инициализация
├── Dockerfile
├── requirements.txt           # зависимости образа Airflow
├── init/
│   └── init.sql                # схема и таблица заказов
├── dags/
│   ├── demo_linear.py          # простой линейный граф
│   ├── demo_parallel.py        # независимые ветки и объединение
│   ├── order_data.py           # воспроизводимый CSV и валидация
│   └── orders_etl.py           # готовый DAG со всей логикой задач
├── exercises/
│   └── orders_s3_sensor.py     # заготовка упражнения с TODO
├── scripts/
│   ├── init_storage.py         # автоматическое создание бакета
│   ├── configure_airflow.py    # начальные Connections и Variable
│   └── upload_orders.py        # внешний источник для сенсора
├── checks.sql                 # SQL для DBeaver
└── readme.md
```

Файлы `.env`, кэши и виртуальные окружения в репозиторий не добавляются. Заготовка упражнения лежит вне `dags/`, поэтому Airflow не обнаруживает её до вашего решения.

---

## Шаг 1. Проверить Docker Desktop

Откройте Docker Desktop и дождитесь готовности Engine. На Windows используйте Linux containers и WSL 2 backend. Рекомендуется актуальный Docker Compose v2, не ниже 2.14.

```bash
docker --version
docker compose version
docker info
```

Если `docker info` сообщает `Cannot connect to the Docker daemon`, дождитесь запуска Docker Desktop. На macOS/Windows выделите Docker не менее 4 ГБ оперативной памяти, желательно 8 ГБ. Первый запуск также потребует свободного места для образов.

---

## Шаг 2. Перейти в папку и создать `.env`

Из корня репозитория курса:

```bash
cd lesson_2
```

🍎 macOS/Linux:

```bash
cp .env.example .env
```

🪟 Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Значения для локальной практики можно оставить без изменений. Проверьте важные параметры:

```env
AIRFLOW_ADMIN_USER=admin
AIRFLOW_ADMIN_PASSWORD=admin_local_only
POSTGRES_USER=de_user
POSTGRES_PASSWORD=de_password
POSTGRES_DB=raw_data
MINIO_ROOT_USER=minio_admin
MINIO_ROOT_PASSWORD=minio_password
POSTGRES_PORT=15432
MINIO_API_PORT=19000
MINIO_CONSOLE_PORT=19001
AIRFLOW_PORT=18080
```

Полный набор настроек находится в `.env.example`. Пароль БД метаданных `AIRFLOW_DB_PASSWORD` в этом учебном примере должен состоять из латинских букв, цифр и `_`: он подставляется в URL подключения. Учётные данные предназначены для локального стенда, порты опубликованы только на `127.0.0.1`. Connections в учебной БД хранятся без Fernet-шифрования.

На Linux выполните `id -u` и запишите результат в `AIRFLOW_UID`. На macOS/Windows оставьте `50000`.

---

## Шаг 3. Разобраться с адресами и портами

| Компонент | Адрес с компьютера | Адрес внутри Docker |
|---|---|---|
| Airflow UI | `http://localhost:18080` | `airflow-webserver:8080` |
| MinIO Console | `http://localhost:19001` | `minio:9001` |
| MinIO S3 API | `http://localhost:19000` | `http://minio:9000` |
| PostgreSQL с заказами | `localhost:15432` | `postgres:5432` |
| PostgreSQL метаданных | Не опубликован | `airflow-db:5432` |

Порты отличаются от типовых, чтобы стенд не конфликтовал с другими контейнерами. Если порт занят, поменяйте соответствующий `*_PORT` в `.env`, затем используйте новое значение в браузере или DBeaver. Внутренние адреса сервисов менять не требуется.

У проекта собственная сеть и собственные volumes. Он не использует таблицы, контейнеры или сети других занятий.

---

## Шаг 4. Поднять весь стенд одной командой

Сначала проверьте конфигурацию:

```bash
docker compose config --quiet
```

При успехе команда ничего не печатает. Затем:

```bash
docker compose up --build -d
```

Первый запуск скачивает образы и устанавливает зависимости. Это может занять несколько минут. Python-пакеты устанавливаются в Docker-образе, локальный venv не нужен.

Compose последовательно:

1. запускает PostgreSQL с таблицей `stg.orders`, MinIO и БД метаданных;
2. сервисом `storage-init` создаёт бакет;
3. сервисом `airflow-init` мигрирует метаданные, создаёт пользователя, Connections и Variable;
4. запускает webserver и scheduler после успешной инициализации.

Проверьте:

```bash
docker compose ps -a
docker compose logs storage-init airflow-init
```

**Ожидается:**

| Сервис | Нормальный результат |
|---|---|
| `postgres` | Running / healthy |
| `minio` | Running / healthy |
| `airflow-db` | Running / healthy |
| `storage-init` | Exited (0) |
| `airflow-init` | Exited (0) |
| `airflow-webserver` | Running / healthy после запуска |
| `airflow-scheduler` | Running / healthy после запуска |

`Exited (0)` у init-сервисов означает успех: они выполнили одноразовую настройку. `uploader` пока не запускается: это отдельный источник для упражнения.

В логах должны присутствовать `Bucket landing-zone ready` и `Airflow classroom configuration ready`. Если один init завершился с ошибкой, сначала разберите его логи: downstream-сервисы не должны стартовать до успешной настройки.

---

## Шаг 5. Подключить DBeaver и проверить пустую таблицу

Создайте PostgreSQL connection:

| Поле | Значение |
|---|---|
| Host | `localhost` |
| Port | `15432` |
| Database | `raw_data` |
| Username | `de_user` |
| Password | `de_password` |

Если меняли `.env`, используйте свои значения. Выполните Test Connection, затем откройте SQL Editor:

```sql
SELECT COUNT(*) FROM stg.orders;
```

На новом стенде результат — `0`. Таблица создаётся автоматически из `init/init.sql`. Существующий volume сохраняет прежние данные, поэтому после повторного запуска число может быть больше нуля.

Дополнительно откройте MinIO Console: `http://localhost:19001`. Вход: `minio_admin` / `minio_password`. Бакет `landing-zone` уже существует.

---

## Шаг 6. Открыть Airflow и изучить настройки

Откройте `http://localhost:18080` и войдите: `admin` / `admin_local_only` (либо ваши значения из `.env`).

В **Admin → Connections** должны быть:

- `minio_s3` — Amazon Web Services, endpoint в Extra: `http://minio:9000`;
- `orders_postgres` — PostgreSQL, host `postgres`, port `5432`, schema/database `raw_data`.

В **Admin → Variables** должна быть переменная `orders_bucket` со значением `landing-zone`.

Инициализация создаёт отсутствующие записи, но не перезаписывает ваши изменения через UI. Посмотрите поля Connection и сопоставьте их с адресами из шага 3. Пароли в логи и скриншоты выводить не нужно.

> Для MinIO кнопка **Test** у Amazon Connection может сообщать ошибку AWS STS: MinIO не обязан поддерживать этот AWS API. Корректность S3-доступа проверим реальным запуском задачи, а не результатом STS-проверки.

Проверьте импорт:

```bash
docker compose exec airflow-scheduler airflow dags list-import-errors
docker compose exec airflow-scheduler airflow dags list
```

Не должно быть ошибок; в списке должен быть `orders_etl`. Если файл только появился, дайте scheduler время на обнаружение.

---

## Шаг 7. Прочитать готовый DAG

Перед разбором ETL можно открыть в UI два демонстрационных DAG с тегом `demo`:

- `demo_linear`: `start → process → finish`;
- `demo_parallel`: после `start` обе ветки `branch_a` и `branch_b` готовы независимо, а `finish` ждёт успеха обеих.

Снимите DAG с паузы, выполните Trigger и откройте Graph. В примерах используется `PythonOperator`: задачи печатают значения в лог и возвращают их через XCom с ключом `return_value`. Следующие задачи читают результаты через `ti.xcom_pull()`. В `demo_linear` значения идут по цепочке `10 → 15 → 15`; в `demo_parallel` ветки получают `10`, возвращают `20` и `110`, а `finish` возвращает сумму `130`. Откройте Logs и XCom каждого Task Instance и сопоставьте значения с Graph. Возможность параллельного исполнения зависит от свободных ресурсов Airflow.

Откройте `dags/orders_etl.py`. Найдите:

- `@dag` и параметры `schedule=None`, `catchup=False`, `max_active_runs=1`;
- `@task` и три функции задач;
- параметр запуска `batch_id`;
- вызов `get_current_context()` внутри задачи;
- передачу ключа файла и количества строк через возвращаемые значения.

Граф:

```text
generate_and_upload → load_to_postgres → check_result
         └───────────────────────────────────↑
                    ключ CSV через XCom
```

CSV хранится в MinIO. XCom содержит небольшой ключ объекта и число строк. Подключения создаются только при выполнении задач, а не во время чтения DAG-файла.

`schedule=None` означает ручной запуск. Это позволяет сначала спокойно изучить поведение без неожиданных плановых запусков.

---

## Шаг 8. Выполнить первую загрузку

1. Найдите `orders_etl` и снимите с паузы.
2. Нажмите **Trigger DAG**. Оставьте `batch_id=batch_001`.
3. В Grid выберите созданный запуск и дождитесь успеха всех трёх задач.
4. В Graph посмотрите зависимости.
5. В логах `load_to_postgres` найдите:

```text
Read=1000 inserted=1000 skipped=0 key=orders/incoming/batch_001.csv
```

6. В логах `check_result` найдите `Verified=1000`.
7. В XCom первой задачи найдите ключ CSV.
8. В MinIO откройте `landing-zone/orders/incoming/batch_001.csv`.
9. В DBeaver выполните `checks.sql`.

На чистом стенде: `total=1000`, `unique_orders=1000`, `invalid_orders=0`.

Задача проверки сопоставляет ID и значения конкретной пачки с БД. Глобальный `COUNT(*)` сам по себе не доказывает корректность загрузки.

---

## Шаг 9. Проверить идемпотентность

Запишите `COUNT(*)`. В Grid выберите завершённый Dag Run и очистите **Clear** задачи загрузки и проверки, не затрагивая другие запуски. При необходимости включите downstream для проверки.

После повтора ожидается:

```text
Read=1000 inserted=0 skipped=1000
Verified=1000
```

Число строк не изменится. Можно очистить и все три задачи: для того же `batch_id` генератор создаёт одинаковые ID и значения.

**Почему это работает:**

- одна пачка определяется `batch_id`;
- UUID5 и seed генератора зависят от этого идентификатора;
- `order_id` уникален;
- вставка использует транзакцию и `ON CONFLICT DO NOTHING`.

Генерация со случайными новыми UUID каждый раз создала бы новые заказы. Для проверки повтора используйте ту же пачку. Укажите другой `batch_id`, если действительно хотите новую пачку.

**Clear** повторяет выбранные задачи существующего запуска. **Trigger DAG** создаёт новый Dag Run. В этом примере даже новый запуск с прежним `batch_id` обрабатывает те же данные.

---

## Шаг 10. Создать DAG с S3-сенсором

Задача: получить граф `wait_for_file → load_to_postgres → check_result`. В нём нет генератора: файл создаёт внешний процесс.

Сначала откройте `exercises/orders_s3_sensor.py`. Это заготовка с TODO, которую нужно **отредактировать до копирования в `dags/`**. Она уже содержит загрузку, проверку, параметр `batch_id` и получение context. Вся логика чтения CSV, работы с S3 и PostgreSQL находится в этом файле: импортировать функции из других учебных модулей не нужно.

Вместо первого блока TODO добавьте:

```python
wait_for_file = S3KeySensor(
    task_id="wait_for_file",
    aws_conn_id="minio_s3",
    bucket_name="{{ var.value.orders_bucket }}",
    bucket_key=KEY,
    mode="reschedule",
    poke_interval=15,
    timeout=300,
    deferrable=False,
    retries=0,
)
```

Вместо второго TODO добавьте:

```python
wait_for_file >> count
```

Переменная `KEY` уже задана:

```python
KEY = "orders/incoming/{{ params.batch_id }}.csv"
```

Это Jinja-шаблоны в поддерживаемых полях **S3KeySensor**. Внутри задач `@task` параметр читается через context: строковые Jinja-аргументы TaskFlow автоматически не рендерит.

Разберите настройки:

| Настройка | Значение |
|---|---|
| `aws_conn_id` | Именованное подключение к MinIO |
| `bucket_name` | Variable `orders_bucket` |
| `bucket_key` | Ключ пачки из параметров запуска |
| `mode="reschedule"` | Освободить слот между проверками |
| `poke_interval=15` | Пауза между проверками, секунд |
| `timeout=300` | Максимальное ожидание, секунд |
| `deferrable=False` | Не использовать triggerer |
| `retries=0` | Один цикл ожидания без нового цикла после timeout |

Сохраните исправленный файл, затем скопируйте:

🍎 macOS/Linux:

```bash
cp exercises/orders_s3_sensor.py dags/orders_s3_sensor.py
```

🪟 Windows PowerShell:

```powershell
Copy-Item exercises/orders_s3_sensor.py dags/orders_s3_sensor.py
```

Проверьте отсутствие ошибок импорта командой из шага 6. В UI должен появиться `orders_s3_sensor`. Пересобирать контейнер при правке DAG не нужно: каталог `dags/` смонтирован в Airflow.

> В заготовке до исправления нет ожидания. Если запустить её без выполнения TODO, загрузка попробует прочитать файл сразу. Убедитесь, что Graph содержит именно три задачи, включая `wait_for_file`.

---

## Шаг 11. Наблюдать ожидание файла

1. Убедитесь, что `orders/incoming/batch_002.csv` ещё отсутствует в бакете. Если уже есть, используйте новый идентификатор, например `batch_003`, **в обоих следующих действиях**.
2. Снимите `orders_s3_sensor` с паузы и запустите с `batch_id=batch_002`.
3. Посмотрите Graph: загрузка ещё не стартовала.
4. В логах `wait_for_file` найдите попытки проверки ключа.

Между проверками состояние может быть `up_for_reschedule`. Это нормальное ожидание, а не ошибка и не retry. Выполните следующий шаг до истечения 300 секунд. Если время истекло, сначала создайте новый запуск и сразу переходите к загрузке файла.

---

## Шаг 12. Загрузить внешний файл

Пока сенсор ожидает, выполните в другом терминале из той же папки:

```bash
docker compose run --rm uploader --batch-id batch_002
```

Ожидается:

```text
Uploaded=1000 s3://landing-zone/orders/incoming/batch_002.csv
```

Это отдельный источник данных: он запускается вне DAG, создаёт CSV и помещает объект в MinIO. Сервис использует тот же подготовленный образ, ничего устанавливать на компьютер не нужно.

Вернитесь в Airflow. При ближайших проверках сенсор обнаружит объект, затем запустятся загрузка и проверка. Посмотрите фактическое значение `bucket_key` во вкладке Rendered Templates.

На чистом стенде после `batch_001` и `batch_002`:

```sql
SELECT COUNT(*) FROM stg.orders;
-- 2000
```

Повтор загрузки той же пачки через Clear сохраняет число строк. Уже существующий объект позволяет сенсору завершиться при первой проверке — для нового опыта ожидания выбирайте новый `batch_id`.

---

## Шаг 13. Разобрать ошибку и восстановиться

**Эксперимент A: файл не появился.** Запустите сенсорный DAG с новым `batch_id=missing_001`, но не запускайте источник. При `timeout=300` и `retries=0` примерно через пять минут ожидания сенсор завершится с ошибкой; загрузка не выполнится. Точное время зависит от проверок и scheduler.

Откройте логи и найдите причину. Для ускоренного опыта поменяйте timeout сенсора на `60` до нового запуска.

**Восстановление:** создайте файл:

```bash
docker compose run --rm uploader --batch-id missing_001
```

Затем выполните Clear сенсора и downstream в том же Dag Run. После успеха добавится новая пачка из 1000 заказов.

**Эксперимент B: временно недоступен источник.** Остановите только MinIO:

```bash
docker compose stop minio
```

Попробуйте загрузку в `orders_etl` и найдите сетевую ошибку и `up_for_retry`. В готовом DAG `retries=2` означает до трёх попыток, пауза — 30 секунд, не считая времени запроса.

Верните сервис:

```bash
docker compose start minio
```

Если попытки закончились, исправьте причину и выполните Clear упавших задач с downstream. Простой retry не исправляет неверный пароль или неправильную схему CSV.

---

## Шаг 14. Остановить стенд

```bash
docker compose stop
```

Возобновить:

```bash
docker compose up -d
```

Удалить контейнеры, сохранив данные:

```bash
docker compose down
```

Именованные volumes сохраняют заказы, бакет, метаданные и логи. Команда `docker compose down -v` удалит **все данные этого стенда**; используйте её только для осознанного полного сброса. Инициализационный SQL выполняется PostgreSQL только на пустом volume.

---

## Типичные проблемы и решения

| Симптом | Что проверить и сделать |
|---|---|
| Docker daemon недоступен | Запустить Docker Desktop и дождаться Engine |
| Bad response from Docker engine | Проверить работоспособность самого Docker Desktop; сначала восстановить Engine, затем повторить up |
| Ошибка установки пакетов или скачивания образа | Доступ к Docker Hub, GitHub и PyPI; повторить build после восстановления сети |
| Порт занят | Поменять соответствующий `*_PORT` в `.env`, повторить up и использовать новый адрес |
| Контейнер ожидает зависимость | `docker compose ps -a`, затем логи init-сервисов |
| `storage-init` завершился с ошибкой | Логи MinIO, доступность S3, совпадение root-параметров |
| `airflow-init` завершился с ошибкой | Логи миграции, готовность БД, полный `.env` |
| `airflow-webserver` перезапускается | Выделенная Docker память и логи webserver |
| Нет DAG | Каталог `dags/`, время обнаружения, `airflow dags list-import-errors` |
| `ModuleNotFoundError` Amazon provider | Пересобрать образ через `docker compose up --build -d`; зависимости уже указаны в requirements |
| UI доступен, задачи остаются queued | Логи и healthcheck scheduler |
| Сенсор сразу завершился | Файл уже существовал; выбрать новую пачку |
| Сенсор ждёт существующий файл | Бакет, фактический Rendered key, Connection и совпадение batch_id у источника |
| Нет загрузки после истечения timeout | Загрузить файл, выполнить Clear сенсора и downstream |
| STS Test Connection сообщает ошибку | Проверить реальный S3-доступ задачей, MinIO может не реализовывать STS |
| Ошибка пароля после изменения `.env` | Пароль уже созданной БД не меняется от правки env; вернуть прежний или изменить его средствами БД. Connections в UI тоже обновляются отдельно |
| Нет `stg.orders` при существующем volume | Выполнить `init/init.sql` в DBeaver в raw_data, не удаляя volume |
| Windows: проблемы с монтированием | Локальная папка вне OneDrive, доступ Docker к диску, файлы UTF-8 и LF |
| После изменений DAG остались старые Task Instance | Изучить новый Graph, создать новый запуск; не сравнивать разные версии графа как один опыт |

---

## Итог практики

Покажите успешные Dag Run обоих DAG, логи первой загрузки и повтора, SQL до/после и ожидание сенсора до внешней загрузки. Объясните различия Variable, Connection, XCom и context, а также Clear и Trigger DAG.

## Официальная документация

- [Airflow 2.11: Docker](https://airflow.apache.org/docs/apache-airflow/2.11.0/howto/docker-compose/index.html).
- [TaskFlow](https://airflow.apache.org/docs/apache-airflow/2.11.0/tutorial/taskflow.html).
- [Sensors](https://airflow.apache.org/docs/apache-airflow/2.11.0/core-concepts/sensors.html).
- [Amazon provider 9.8: S3 sensors](https://airflow.apache.org/docs/apache-airflow-providers-amazon/9.8.0/_api/airflow/providers/amazon/aws/sensors/s3/index.html).
- [Amazon Connection и MinIO](https://airflow.apache.org/docs/apache-airflow-providers-amazon/9.8.0/connections/aws.html).
- [Dataset scheduling](https://airflow.apache.org/docs/apache-airflow/2.11.0/authoring-and-scheduling/datasets.html).
