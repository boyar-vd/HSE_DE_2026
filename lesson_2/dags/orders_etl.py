"""Учебный ETL: вся логика генерации, загрузки и проверки находится в этом файле."""

import csv
import io
import logging
import random
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import pendulum
from airflow.decorators import dag, task
from airflow.models.param import Param
from airflow.operators.python import get_current_context

# Названия Connections и Variable, созданных при запуске учебного стенда.
S3_CONN_ID = "minio_s3"
POSTGRES_CONN_ID = "orders_postgres"
FIELDS = ["order_id", "order_date", "user_id", "amount", "status"]
STATUSES = ("new", "processing", "delivered", "cancelled")


# Общая проверка CSV для загрузки и сверки результата.
# Здесь нет подключений: функция только преобразует байты файла в строки заказов.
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
    dag_id="orders_etl",
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    params={
        "batch_id": Param("batch_001", type="string", pattern=r"^[a-zA-Z0-9_-]{1,64}$"),
    },
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=30),
        "execution_timeout": timedelta(minutes=5),
    },
    tags=["hse", "lesson_2"],
)
def orders_etl():
    @task
    def generate_and_upload():
        from airflow.models import Variable
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook

        # Получаем идентификатор пачки из параметров текущего запуска DAG.
        batch_id = get_current_context()["params"]["batch_id"]
        if not isinstance(batch_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", batch_id):
            raise ValueError("Некорректный batch_id")
        key = f"orders/incoming/{batch_id}.csv"

        # Генерируем CSV-файл в памяти: заголовок и 1000 заказов.
        # Seed и UUID5 сохраняют те же значения и ID при повторе одной пачки.
        rng = random.Random(batch_id)
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        anchor = datetime(2026, 11, 1)
        for index in range(1000):
            writer.writerow({
                "order_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"hse-de/orders/{batch_id}/{index}")),
                "order_date": (anchor + timedelta(seconds=rng.randrange(30 * 86400))).isoformat(),
                "user_id": rng.randint(1, 100),
                "amount": f"{Decimal(rng.randint(1000, 1000000)) / 100:.2f}",
                "status": rng.choice(STATUSES),
            })
        csv_bytes = output.getvalue().encode("utf-8")

        # Читаем имя бакета из Variable и подключаемся к S3 через Connection.
        bucket = Variable.get("orders_bucket", default_var="landing-zone")
        s3 = S3Hook(aws_conn_id=S3_CONN_ID)

        # Загружаем файл в MinIO. При повторе заменяем объект той же пачки.
        s3.load_bytes(csv_bytes, key=key, bucket_name=bucket, replace=True)
        logging.info("Uploaded=1000 key=%s", key)

        # Передаём через XCom только ключ объекта, сам CSV остаётся в S3.
        return key

    @task
    def load_to_postgres(key):
        from airflow.models import Variable
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        from psycopg2.extras import execute_values

        # Подключаемся к S3 и читаем CSV по ключу из предыдущей задачи.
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
    def check_result(key, expected):
        from airflow.models import Variable
        from airflow.providers.amazon.aws.hooks.s3 import S3Hook
        from airflow.providers.postgres.hooks.postgres import PostgresHook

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

    # Описываем зависимости задач и передачу небольших результатов через XCom.
    key = generate_and_upload()
    count = load_to_postgres(key)
    check_result(key, count)


# Создаём описание DAG для обнаружения scheduler. Обработка начнётся при запуске.
orders_etl()
