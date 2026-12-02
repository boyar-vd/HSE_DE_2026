# Практика занятия 4 — пошаговая инструкция

**История данных, SCD и dbt в Airflow.** Самостоятельный стенд PostgreSQL, MinIO, dbt и Apache Airflow. Календарь приходит полным JSON-срезом с массивами продуктов и тремя справочниками. Зависимостей от других папок курса нет.

## Шаг 1. Подготовьте окружение

Откройте терминал в lesson_4. Если .env ещё нет:
```bash
cp .env.example .env
```
PowerShell: `Copy-Item .env.example .env`. Существующий файл не перезаписывайте. Остановите другой учебный стенд на портах 15432, 15433, 18080, 19000 и 19001.
```bash
docker compose build tools
docker compose up -d postgres minio airflow-webserver airflow-scheduler
docker compose ps -a
docker compose run --rm tools dbt --version
docker compose run --rm tools dbt debug
docker compose exec airflow-scheduler airflow dags list-import-errors --output json
```
Airflow-init должен завершиться с кодом 0, основные сервисы — стать healthy. Веб-интерфейс может запускаться около минуты. Ожидаем dbt 1.9.8, All checks passed и пустой список ошибок DAG.

| Сервис | Адрес | Учётные данные по умолчанию |
|---|---|---|
| PostgreSQL данных | localhost:15432, база marketing | de_user / de_password |
| MinIO Console | http://localhost:19001 | minio_admin / minio_password |
| MinIO API | http://localhost:19000 | Те же access/secret key |
| Airflow UI | http://localhost:18080 | admin / admin_local_only |
| Метаданные Airflow | localhost:15433, база airflow | airflow / airflow_local_only |

Используйте значения своей .env, если меняли их. Airflow 2.11.0 работает с LocalExecutor. dbt установлен в отдельное окружение /opt/dbt-venv: зависимости инструментов разделены. SQL выполняет PostgreSQL.

## Шаг 2. Сравните SCD0, SCD1, SCD2 и SCD3

```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/00_scd_types.sql
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/00_scd_results.sql
```
Первый файл создаёт отдельную схему demo_scd и показывает короткие реализации с комментариями. Второй показывает строки SCD2. В DBeaver выполните запросы отдельно:
```sql
SELECT * FROM demo_scd.type0;
SELECT * FROM demo_scd.type1;
SELECT * FROM demo_scd.type2 ORDER BY valid_from;
SELECT * FROM demo_scd.type3;
```
Для C1 источник последовательно прислал Тверь, Казань и Сочи:
- SCD0 сохраняет первоначальный registration_city=Тверь;
- SCD1 хранит только city=Сочи;
- SCD2 хранит три версии с интервалами;
- SCD3 хранит city=Сочи и previous_city=Казань, Тверь уже потеряна.

Правило выбирают по требованиям к атрибуту. Полная практическая история календаря ниже реализована как SCD2.

## Шаг 3. Изучите календарь и manifest

Каждый data/snapshot_001–003 содержит calendar.json, products.json, retailers.json, mechanics.json и manifest.json. Запись календаря — одно промо с массивом products. Python разворачивает его обычным циклом в строки промо × продукт; SQL использует обычные SELECT/JOIN/GROUP BY.

Механики: M01 — комбо из 3 продуктов, M02 — пара из 2, M03 — скидка на 1. discount_percent — процент скидки, bundle_size — количество продуктов в составе. Планового количества продаж нет.

Manifest задаёт snapshot_id, as_of, mode=full, complete=true, число записей и SHA-256 байтов каждого файла. В первом calendar.json 6000 промо, после разворачивания — 12000 пар. Справочники: 1200 продуктов, 40 сетей, 3 механики. Контрольная сумма сама по себе не доказывает бизнес-полноту: она задаётся договором источника.

## Шаг 4. Примите первый срез только в STG

```bash
docker compose run --rm tools python /app/scripts/load_snapshot.py snapshot_001
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/01_stg.sql
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/07_pipeline_status.sql
```
Исходные файлы сохранены в MinIO: bucket marketing-source, prefix marketing/calendar_001/. В PostgreSQL JSON доступен в stg.documents, плоские текстовые строки — в stg.calendar.

built_at пока NULL. stg.pipeline_state хранит owner=manual:snapshot_001: текущая обработка не завершена. Продолжайте тем же ручным pipeline; другой срез до его успеха не принимается. Срезы обрабатываем строго 001 → 002 → 003.

## Шаг 5. Покажите классический SCD2 в функциях PostgreSQL

```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/classic/01_functions.sql
docker compose run --rm tools python /app/scripts/sql.py --sql "SELECT classic_etl.run_batch('calendar_001')"
docker compose run --rm tools python /app/scripts/sql.py --file /app/classic/02_queries.sql
```
refresh_ods приводит типы и считает ключ/row_hash. refresh_dds выполняет UPDATE закрытия изменённых/исчезнувших версий и INSERT новых. refresh_dm строит обзор, run_batch задаёт порядок в одной транзакции. Повтор возвращает already_applied. Схемы classic_* используются для сравнения с dbt-маршрутом.

## Шаг 6. Постройте первый календарь через dbt

```bash
docker compose run --rm tools python /app/scripts/pipeline.py snapshot_001
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/02_ods.sql
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/03_dds.sql
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/04_counts.sql
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/06_calendar.sql
```
Pipeline принимает пакет, выполняет dbt build и отмечает built_at после успеха. Сейчас в проекте 13 моделей, 1 snapshot и 20 проверок данных.

| Слой | Преобразования |
|---|---|
| STG | Структура, архив, текстовые строки, аудит пакета |
| ODS | Типы и форматы, текущий срез, стабильный ключ пары, row_hash |
| DDS | Справочники с техническими ключами, версии пар и интервалы |
| DM | Отбор текущих версий, JOIN справочников и состав промо через array_agg |

Дубли входного бизнес-ключа отклоняет загрузчик. ODS выделяет заголовки уже согласованных строк состава, а не выбирает произвольного победителя конфликта.

**dm.mart_marketing_calendar** содержит одно текущее промо на строку: название, статус, период, скидку, сеть/регион, механику, product_ids/product_names и product_count. Отменённые промо включены, пока источник их передаёт; исчезнувшие отсутствуют в текущей витрине и остаются в истории.

## Шаг 7. Разберите snapshot и технические поля

В dbt/snapshots/promo_product_history.sql:
- target_schema='dds' — схема таблицы истории;
- unique_key='promo_product_key' — стабильный ключ пары между запусками;
- strategy='check' — сравнение выбранных значений;
- check_cols=['row_hash'] — сравнивается хеш бизнес-содержимого;
- invalidate_hard_deletes=true — закрываются исчезнувшие из полного входа пары.

Смена состояния создаёт новую строку. Неизменившийся вход новой версии не создаёт. Snapshot выполняет сравнение только при запуске и не восстанавливает пропущенные промежуточные состояния. Объявление unique_key само по себе не проверяет уникальность.

В dds.fct_promo_products dbt_scd_id переименован в version_key, dbt_valid_from/to — в valid_from/to; is_current означает valid_to IS NULL. В этой check-конфигурации интервалы отражают время наблюдения, а классические функции используют as_of пакета. Период start_date/end_date акции — отдельное бизнес-время.

snapshot_id и source_system описывают происхождение. last_modified_date — изменение у источника, loaded_at — приём, built_at — успешный build. Row_hash исключает номер доставки и время загрузки. Участие продукта определяется парой promo_id/product_id, а версия — отдельным version_key.

## Шаг 8. Примените следующие срезы и проверьте повтор

```bash
docker compose run --rm tools python /app/scripts/pipeline.py snapshot_002
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/04_counts.sql
docker compose run --rm tools python /app/scripts/pipeline.py snapshot_003
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/04_counts.sql
docker compose run --rm tools python /app/scripts/pipeline.py snapshot_003
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/05_as_of.sql
```
| Пакет | Промо / строки витрины | Текущие пары | Все версии пар |
|---|---:|---:|---:|
| 001 | 6000 | 12000 | 12000 |
| 002 | 6005 | 12005 | 12011 |
| 003 | 6004 | 12001 | 12013 |

В 002 P00001 меняет статус, скидку и один продукт, P00002 — период, P00003 исчезает, добавляются 6 промо. В 003 P00001 отменяется и становится парой, P00004 исчезает. После повтора остаётся 12013 версий. Запрос первого наблюдения возвращает P00001: planned, 15%, SKU0008/0009/0010.

## Шаг 9. Запустите тот же процесс через Airflow

Откройте http://localhost:18080, войдите и найдите DAG marketing_calendar. Снимите его с паузы. Trigger DAG откроет форму выбора snapshot. После ручных шагов 1–8 выберите **snapshot_003** для безопасного повтора.

В Graph три задачи:
```text
load_snapshot → dbt_build → mark_complete
```
Дождитесь success всего запуска. Откройте лог dbt_build: видны модели, snapshot, проверки и итог команды. Эта задача запускает:
```bash
/opt/dbt-venv/bin/dbt build --project-dir /app/dbt --profiles-dir /app/dbt
```
В DBeaver снова 6004 промо, 12001 пара, 12013 версий; built_at заполнено, owner пустой. Если хотите обработать все срезы сразу через Airflow, начинайте с 001 на чистом стенде и ждите успеха перед каждым следующим срезом.

Альтернатива форме UI — CLI из Bash:
```bash
docker compose exec airflow-scheduler airflow dags unpause marketing_calendar
docker compose exec airflow-scheduler airflow dags trigger marketing_calendar --run-id demo_success_003 --conf '{"snapshot":"snapshot_003"}'
```
Имя run-id должно быть уникальным для нового запуска. Повтор задачи текущего запуска выполняется через Clear и сохраняет прежний run_id.

DAG имеет schedule=None, catchup=False, max_active_runs=1 и retries=0. Параметр snapshot ограничен тремя допустимыми значениями. Jinja передаёт snapshot и run_id через env, команды используют переменные в кавычках.

## Шаг 10. Покажите ошибку dbt в Airflow

Включите отдельную учебную проверку:
```bash
docker compose run --rm tools python /app/scripts/demo_failure.py on
```
Создайте новый запуск DAG с snapshot_003. Загрузка пройдёт, dbt_build станет failed, mark_complete — upstream_failed. В логе найдите FAIL теста demo_failure и ненулевой код dbt.
```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/07_pipeline_status.sql
```
built_at текущего пакета NULL, owner содержит run_id незавершённого запуска. Другая обработка не может занять этот вход. Флаг не меняет исходный JSON и не повреждает календарную историю.

## Шаг 11. Исправьте причину и повторите задачи

```bash
docker compose run --rm tools python /app/scripts/demo_failure.py off
```
В Grid откройте **тот же упавший запуск**, выберите dbt_build → Clear → включите Downstream для mark_complete → подтвердите. Дождитесь success. Не создавайте другой DagRun для обхода незавершённой обработки: новый run_id будет отклонён загрузчиком.

Проверьте built_at, пустого owner и прежнее число версий 12013. Даже если часть dbt-моделей успела построиться до ошибки, повтор не должен добавлять неизменившиеся исторические строки.

## Шаг 12. Добавьте поле витрины и выполните DAG

В dbt/models/dm/mart_marketing_calendar.sql добавьте в SELECT:
```sql
c.end_date - c.start_date + 1 as duration_days,
```
Обе даты уже есть в GROUP BY, менять гранулярность не нужно. Подсказка: exercises/calendar_duration.sql. Запустите DAG с snapshot_003 и дождитесь success.
```bash
docker compose run --rm tools python /app/scripts/sql.py --sql "SELECT promo_id,duration_days FROM dm.mart_marketing_calendar WHERE promo_id='P00001'"
```
Ожидаем 7 дней для периода 2–8 декабря. Число промо 6004, ключ promo_id уникален. Добавьте описание duration_days в models/schema.yml.

## Шаг 13. Обновите документацию

```bash
docker compose run --rm tools dbt docs generate
docker compose run --rm -p 127.0.0.1:28080:8080 tools dbt docs serve --host 0.0.0.0 --port 8080 --no-browser
```
Откройте http://localhost:28080 и покажите граф от источников через ODS и snapshot к витрине. Target (/var/dbt/target) и logs (/var/dbt/logs) находятся в Docker volumes, поэтому скомпилированный SQL смотрите через сайт или командой cat внутри tools. После показа остановите сервер Ctrl+C.

## Шаг 14. Завершите работу

```bash
docker compose stop
```
Volumes сохраняют данные. Для нового последовательного прогона используйте отдельное имя Compose-проекта, а не отправляйте 001 после 003 в ту же БД. Для восстановления текущего запуска исправьте причину и повторите его задачи.

После занятия выдаётся [ДЗ2](../hw/hw_2.md): Airflow для собственного пайплайна. Данные и дополнительные инструменты выбираются по задаче, маркетинговый календарь необязателен.
