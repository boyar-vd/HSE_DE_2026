"""Генерация и валидация учебной пачки без Airflow и сетевых запросов."""

import csv
import io
import random
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

FIELDS = ["order_id", "order_date", "user_id", "amount", "status"]
STATUSES = ("new", "processing", "delivered", "cancelled")


def object_key(batch_id):
    if not isinstance(batch_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", batch_id):
        raise ValueError("batch_id: от 1 до 64 латинских букв, цифр, _ или -")
    return f"orders/incoming/{batch_id}.csv"


def make_csv(batch_id, count=1000):
    object_key(batch_id)
    if not isinstance(count, int) or not 1 <= count <= 10000:
        raise ValueError("Число заказов должно быть от 1 до 10000")
    rng = random.Random(batch_id)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    anchor = datetime(2026, 11, 1)
    for index in range(count):
        writer.writerow({
            "order_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"hse-de/orders/{batch_id}/{index}")),
            "order_date": (anchor + timedelta(seconds=rng.randrange(30 * 86400))).isoformat(),
            "user_id": rng.randint(1, 100),
            "amount": f"{Decimal(rng.randint(1000, 1000000)) / 100:.2f}",
            "status": rng.choice(STATUSES),
        })
    return output.getvalue().encode("utf-8")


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
