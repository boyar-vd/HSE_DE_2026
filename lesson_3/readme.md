# Практика занятия 3 — пошаговая инструкция

**Моделирование данных и основы dbt.** Функции PostgreSQL и две модели dbt на одних трёх заказах, проверки данных и документация. Стенд самостоятельный: PostgreSQL и контейнер с dbt, без зависимости от других папок курса.

## Шаг 1. Подготовьте окружение

Откройте терминал в lesson_3. Если .env ещё нет:
```bash
cp .env.example .env
```
PowerShell: `Copy-Item .env.example .env`. Существующий .env не перезаписывайте. Остановите другой учебный стенд, если он занимает порт 15432.
```bash
docker compose build tools
docker compose up -d postgres
docker compose ps
docker compose run --rm tools dbt --version
docker compose run --rm tools dbt debug
```
Ожидаем healthy и All checks passed. Используем dbt Core 1.9.8, dbt-postgres 1.9.1 и PostgreSQL 15. Python/dbt на ноутбуке не нужны.

DBeaver: localhost:15432, база marketing, пользователь de_user, пароль de_password либо значения своей .env. SQL-инициализация PostgreSQL выполняется при первом создании volume.

## Шаг 2. Посмотрите исходные данные

PostgreSQL выполнил init/001_stg.sql и init/002_demo.sql: создал stg.demo_orders и вставил три строки. Это внешний вход для dbt.
```sql
SELECT * FROM stg.demo_orders ORDER BY order_id;
```
| order_id | customer_id | order_date_text | amount_text |
|---|---|---|---|
| 101 | C1 | 2026-11-01 | 100.50 |
| 102 | C1 | 2026-11-02 | 200.00 |
| 103 | C2 | 2026-11-02 | 50.00 |

Значения пока текстовые. Гранулярность — один заказ, ключ — order_id. В теории слоёв это вход STG. У мини-примера нет отдельной исторической DDS: он показывает простую цепочку «вход → типизация → итог».

## Шаг 3. Разберите классический подход

SQL-функция хранит преобразование в PostgreSQL и вызывается через SELECT. PL/pgSQL позволяет объединить несколько команд, задать их порядок, использовать условия и переменные. CREATE OR REPLACE FUNCTION определяет функцию; вызов выполняет её код.

В мини-проекте две функции читают тот же stg.demo_orders, что и dbt:
- classic_etl.refresh_orders() переводит текст в integer/date/numeric и полностью обновляет classic_ods.orders;
- classic_etl.refresh_customer_totals() группирует заказы по customer_id и записывает COUNT/SUM в classic_dm.customer_totals.

В ODS гранулярность — один заказ, в DM — покупатель с итогом. Run_orders_pipeline вызывает оба шага через PERFORM в нужном порядке. Один вызов координатора входит в одну транзакцию клиента: ошибка откатывает изменения обоих шагов. COMMIT внутри такой функции не нужен.

В учебном примере используем полный пересчёт через TRUNCATE + INSERT. Повтор заменяет результат и не накапливает дубли. Таблицы объявлены явно с primary key и NOT NULL. Если вход содержит конфликт ключей или неверный тип, PostgreSQL отклонит вставку.

## Шаг 4. Выполните функции на трёх заказах

Установите таблицы и определения функций из файла с комментариями:
```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/01_classic_functions.sql
```
Покажите отдельные шаги в DBeaver:
```sql
SELECT classic_etl.refresh_orders();
SELECT * FROM classic_ods.orders ORDER BY order_id;
SELECT classic_etl.refresh_customer_totals();
SELECT * FROM classic_dm.customer_totals ORDER BY customer_id;
```
Функции refresh_* возвращают void: результат преобразования читаем из таблиц. У C1 два заказа на 300.50, у C2 — один на 50.00.

Для полного обновления вызывайте координатор:
```bash
docker compose run --rm tools python /app/scripts/sql.py --sql "SELECT classic_etl.run_orders_pipeline()"
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/02_classic_results.sql
```
Координатор вернёт счётчики orders=3, customers=2. Повторите вызов: число строк и суммы останутся прежними. Последовательность шагов описана внутри функции, а PostgreSQL выполняет оба SQL-преобразования.

## Шаг 5. Разберите проект dbt

Проект — папка dbt с dbt_project.yml, SQL и YAML. Основная сущность — модель: файл с SELECT.

| Файл / понятие | Назначение |
|---|---|
| dbt_project.yml | Имя проекта и настройки моделей |
| profiles.yml | Параметры подключения через env_var |
| Адаптер dbt-postgres | Подключение к PostgreSQL и работа с его SQL |
| models/sources.yml | Описание уже загруженной stg.demo_orders |
| source | Ссылка на внешний вход, сама данные не загружает |
| ref | Ссылка на другую модель и зависимость в графе |
| models/schema.yml | Описания моделей/колонок и проверки |
| target/ и logs/ | Результаты компиляции, документация и журналы; не идут в Git |

В общем ETL/ELT-пайплайне dbt отвечает за Transform. Extract и Load выполняют другие инструменты. dbt раскрывает Jinja и формирует SQL, а приведение типов, SUM и GROUP BY выполняет PostgreSQL.

## Шаг 6. Выполните две модели

```bash
docker compose run --rm tools dbt run --select demo_orders demo_customer_totals
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/00_demo.sql
```
- demo_orders.sql читает `source('stg', 'demo_orders')`, переводит order_id в integer, дату в date и сумму в numeric. Материализация table сохраняет строки в demo.demo_orders.
- demo_customer_totals.sql читает `ref('demo_orders')`, группирует по покупателю и считает COUNT/SUM. В файле задана материализация view: demo.demo_customer_totals хранит определение запроса и вычисляется при чтении.

В DBeaver выполните оба запроса:
```sql
SELECT * FROM demo.demo_orders ORDER BY order_id;
SELECT * FROM demo.demo_customer_totals ORDER BY customer_id;
```
Ожидаем C1: 2 заказа, 300.50; C2: 1 заказ, 50.00. Во второй модели гранулярность изменилась: одна строка теперь означает покупателя с итогом его заказов.

## Шаг 7. Посмотрите SQL после Jinja

```bash
docker compose run --rm tools dbt compile --select demo_orders
```
Сравните models/demo/demo_orders.sql с dbt/target/compiled/marketing/models/demo/demo_orders.sql. Вместо source появится имя входной таблицы PostgreSQL. Вторая модель аналогично получает имя первой через ref.

Jinja — шаблонизация до выполнения SQL. `config(materialized='view')` задаёт способ создания результата. PostgreSQL выполняет уже обычный SQL без фигурных скобок.

## Шаг 8. Выполните проверки

В models/schema.yml для demo_orders заданы unique/not_null по order_id и not_null по customer_id. У итогов по покупателю — unique/not_null по customer_id.
```bash
docker compose run --rm tools dbt test
docker compose run --rm tools dbt test --select demo_orders --store-failures
```
Ожидаем 5 PASS для проекта и 3 PASS при выборе demo_orders. Проверки не создают автоматически ограничения UNIQUE/NOT NULL и не исправляют данные.

unique формирует SELECT с GROUP BY и HAVING COUNT(*) > 1, not_null — SELECT с WHERE поле IS NULL. Пустой результат означает отсутствие нарушений. Примеры запросов находятся в sql/00_demo_unique_check.sql и sql/00_demo_not_null_check.sql.

## Шаг 9. Намеренно добавьте дубль

```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/00_demo_add_duplicate.sql
docker compose run --rm tools dbt test --select demo_orders --store-failures
```
В demo.demo_orders добавилась одна копия заказа 101. Проверка unique **ожидаемо падает**: 2 PASS, 1 ERROR, ненулевой код команды. Нарушение одно — группа ключа 101. Исходная stg.demo_orders не меняется.
```sql
SELECT * FROM dbt_test__audit.unique_demo_orders_order_id;
```
Представление итогов читает изменённую таблицу, поэтому до восстановления сумма C1 стала 401.00. Это полезно для сравнения table и view: строки первой таблицы изменили, а представление пересчиталось при чтении.

## Шаг 10. Восстановите результат

```bash
docker compose run --rm tools dbt run --select demo_orders demo_customer_totals
docker compose run --rm tools dbt test --select demo_orders --store-failures
```
Table-модель пересоздала заказы из чистого входа, view снова читает три правильные строки. Ожидаем 3 PASS и C1=300.50. Проверка обнаружила проблему; исправление сделал повторный запуск модели.

## Шаг 11. Сгенерируйте и покажите документацию

```bash
docker compose run --rm tools dbt docs generate
docker compose run --rm -p 127.0.0.1:28080:8080 tools dbt docs serve --host 0.0.0.0 --port 8080 --no-browser
```
Откройте http://localhost:28080. Найдите demo_orders и посмотрите Description, Columns и метки U/N, Code → Source/Compiled, Depends On и Referenced By. Нажмите View Lineage Graph: stg.demo_orders → demo_orders → demo_customer_totals.

Сайт собирает описания из YAML и зависимости source/ref. Остановите сервер Ctrl+C перед следующей командой в том же терминале.

## Шаг 12. Сравните функции и dbt

После успешного восстановления моделей выполните:
```bash
docker compose run --rm tools python /app/scripts/sql.py --file /app/sql/03_compare_results.sql
```
Для каждого покупателя запрос покажет две строки — functions и dbt. В обоих случаях C1: 2 заказа и 300.50; C2: 1 заказ и 50.00.

| Преобразование | Классический вариант | dbt |
|---|---|---|
| Типы заказов | refresh_orders() | demo_orders.sql |
| Итоги | refresh_customer_totals() | demo_customer_totals.sql |
| Порядок | Явные вызовы координатора | ref и граф зависимостей |
| Результат | Две таблицы classic_* | Table заказов и view итогов |

У функций разработчик явно задаёт порядок и транзакцию. dbt добавляет соглашения проекта, граф, проверки и документацию. Бизнес-значения сравниваем на одном входе после успешных обновлений; способы физического хранения в примере отличаются.

## Шаг 13. Завершите работу

```bash
docker compose stop
```
Volumes сохраняют данные. Для продолжения — docker compose up -d postgres. Следующее занятие посвящено SCD, календарю и запуску dbt через Airflow.
