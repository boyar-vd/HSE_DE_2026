"""Упражнение: добавьте сенсор, затем скопируйте файл в dags/."""

import csv
import io
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import pendulum
from airflow.decorators import dag, task
from airflow.models.param import Param
from airflow.operators.python import get_current_context
from airflow.providers.amazon.aws.sensors.s3 import S3KeySensor

S3_CONN_ID = "minio_s3"
POSTGRES_CONN_ID = "orders_postgres"
FIELDS = ["order_id", "order_date", "user_id", "amount", "status"]
STATUSES = ("new", "processing", "delivered", "cancelled")

KEY = "orders/incoming/{{ params.batch_id }}.csv"


def current_object_key():
    # В Python-задачах читаем параметры через context во время выполнения.
    batch_id = get_current_context()["params"]["batch_id"]
    if not isinstance(batch_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", batch_id):
        raise ValueError("Некорректный batch_id")
    return f"orders/incoming/{batch_id}.csv"


# Проверяем CSV перед загрузкой и при сверке результата. Сетевых вызовов здесь нет.
def parse_csv(body):
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    if reader.fieldnames != FIELDS:
        raise ValueError(f"Неверные колонки CSV: {reader.fieldnames}")
    result, seen = [], set()
    for line_number, row in enumerate(reader, start=2):
        try:
            order_id = str(uuid.UUID(row["order_id"]))
            date = datetime.fromisoformat(row["order_date"])
            if date.tzinfo is not None:
                date = date.astimezone(timezone.utc).replace(tzinfo=None)
            amount = Decimal(row["amount"])
            user_id = int(row["user_id"])
            if (order_id in seen or not amount.is_finite() or amount <= 0
                    or amount > Decimal("99999999.99")
                    or amount != amount.quantize(Decimal("0.01"))
                    or user_id <= 0 or user_id > 2147483647
                    or row["status"] not in STATUSES or None in row):
                raise ValueError("Неверный заказ или повтор ID")
        except (ValueError, TypeError, KeyError, InvalidOperation) as exc:
            raise ValueError(f"Ошибка CSV в строке {line_number}: {exc}") from exc
        seen.add(order_id)
        result.append((order_id, date, user_id, amount, row["status"]))
    if not result:
        raise ValueError("Пустая пачка")
    return result


@dag(
    dag_id="orders_s3_sensor",
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    params={
        "batch_id": Param("batch_002", type="string", pattern=r"^[a-zA-Z0-9_-]{1,64}$"),
    },
    default_args={"retries": 1, "retry_delay": timedelta(seconds=15)},
    tags=["hse", "exercise"],
)
def orders_s3_sensor():
    @task
    def load_to_postgres():
        from airflow.models import Variable
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        from psycopg2.extras import execute_values

        # Получаем ключ ожидаемого файла из параметров текущего запуска.
        key = current_object_key()

        # Подключаемся к S3 и читаем файл, появления которого дождался сенсор.
        bucket = Variable.get("orders_bucket", default_var="landing-zone")
        s3 = S3Hook(aws_conn_id=S3_CONN_ID).get_conn()
        body = s3.get_object(Bucket=bucket, Key=key)["Body"]
        try:
            csv_bytes = body.read()
        finally:
            body.close()

        # Проверяем схему, даты, суммы, статусы и уникальность ID внутри файла.
        # Для денежных значений используем Decimal вместо float.
        rows = parse_csv(csv_bytes)

        # Подключаемся к PostgreSQL через Connection orders_postgres.
        conn = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID).get_conn()
        try:
            # Загружаем пачку в одной транзакции: при ошибке вставка откатится.
            # UNIQUE order_id и ON CONFLICT защищают повтор от дублей.
            with conn, conn.cursor() as cur:
                inserted = execute_values(
                    cur,
                    """
                    INSERT INTO stg.orders (order_id, order_date, user_id, amount, status)
                    VALUES %s
                    ON CONFLICT (order_id) DO NOTHING
                    RETURNING order_id
                    """,
                    rows,
                    fetch=True,
                )
            logging.info(
                "Read=%s inserted=%s skipped=%s key=%s",
                len(rows), len(inserted), len(rows) - len(inserted), key,
            )
        finally:
            # Закрываем подключение и при успехе, и при исключении.
            conn.close()

        # Возвращаем через XCom размер исходной пачки для следующей проверки.
        return len(rows)

    @task
    def check_result(expected):
        from airflow.models import Variable
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook
        from airflow.providers.postgres.hooks.postgres import PostgresHook

        key = current_object_key()

        # Повторно читаем исходный файл из S3: это эталон для проверки данных.
        bucket = Variable.get("orders_bucket", default_var="landing-zone")
        s3 = S3Hook(aws_conn_id=S3_CONN_ID).get_conn()
        body = s3.get_object(Bucket=bucket, Key=key)["Body"]
        try:
            rows = parse_csv(body.read())
        finally:
            body.close()

        # Подключаемся к PostgreSQL и выбираем только заказы текущей пачки.
        conn = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID).get_conn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT order_id::text, order_date, user_id, amount, status
                    FROM stg.orders
                    WHERE order_id = ANY(%s::uuid[])
                    """,
                    ([row[0] for row in rows],),
                )
                actual = {row[0]: row[1:] for row in cur.fetchall()}
        finally:
            conn.close()

        # Сравниваем количество и все значения заказов с исходным CSV.
        # При расхождении выбрасываем исключение: Airflow отметит задачу ошибкой.
        wanted = {row[0]: row[1:] for row in rows}
        if len(rows) != expected or actual != wanted:
            raise ValueError(f"Пачка не совпала: expected={expected}, found={len(actual)}")
        logging.info("Verified=%s key=%s", len(rows), key)


    # TODO: создайте wait_for_file = S3KeySensor(...).
    # Подключение: minio_s3. Бакет берите из {{ var.value.orders_bucket }}.
    # Ключ: KEY. Режим: reschedule. Интервал: 15 c. Timeout: 300 c.
    # deferrable=False, retries=0. Инструкция содержит пример настройки.
    # Памятка по параметрам S3KeySensor:
    # task_id: уникальное имя задачи в DAG, например "wait_for_file".
    # aws_conn_id: ID настроенного Connection, здесь "minio_s3".
    # bucket_name: имя бакета или Jinja-шаблон из Variable.
    # bucket_key: точный ключ, шаблон или список ключей (ожидаются все).
    # Для полного s3://bucket/key задайте bucket_name=None.
    # mode: "poke" держит слот, "reschedule" освобождает его между проверками.
    # poke_interval: пауза проверок, например 15/30/60 секунд или timedelta.
    # timeout: общий лимит ожидания, например 300 секунд или timedelta(minutes=5).
    # deferrable: False для обычного режима; True требует triggerer.
    # retries: 0/1/2/... повторных попыток после допускающих retry ошибок,
    # а не число проверок файла. AirflowSensorTimeout не повторяется через retries.
    # Дополнительно: wildcard_match=True для маски "*.csv";
    # soft_fail=True переводит timeout в skipped вместо failed;
    # retry_delay=timedelta(seconds=30) задаёт паузу между retry.
    # Ожидание наличия объекта не проверяет содержимое CSV.

    # Число прочитанных строк передаём из загрузки в проверку через XCom.
    count = load_to_postgres()
    check_result(count)
    # TODO: добавьте зависимость wait_for_file >> count.


orders_s3_sensor()
