"""Независимые Python-ветки читают XCom, затем finish объединяет их результаты."""

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator


def start_value():
    print("start: 10")
    return 10


def branch_value(ti, increment):
    # Каждая ветка читает одно и то же значение из XCom задачи start.
    value = ti.xcom_pull(task_ids="start")
    result = value + increment
    print(f"{ti.task_id}: {value} + {increment} = {result}")
    return result


def finish_value(ti):
    # Получаем результаты обеих веток в порядке переданных task_ids.
    values = list(ti.xcom_pull(task_ids=["branch_a", "branch_b"]))
    result = sum(values)
    print(f"finish: {values[0]} + {values[1]} = {result}")
    return result


with DAG(
    dag_id="demo_parallel",
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    # Расписание запуска DAG. None — без автоматического расписания:
    # запускаем вручную через Trigger DAG в UI или через CLI/API.
    # Примеры: "@daily" — ежедневно; "0 9 * * *" — каждый день в 09:00
    # в часовом поясе DAG (здесь UTC); timedelta(hours=1) — раз в час.
    schedule=None,
    # Обрабатывать ли пропущенные интервалы расписания после start_date.
    # True — scheduler создаёт запуски для пропущенных интервалов;
    # False — при включении DAG планируется только последний завершённый интервал.
    # При schedule=None параметр не создаёт исторические запуски.
    catchup=False,
    tags=["demo"],
):
    start = PythonOperator(task_id="start", python_callable=start_value)
    # Один callable используем дважды с разными аргументами-константами.
    branch_a = PythonOperator(
        task_id="branch_a", python_callable=branch_value,
        op_kwargs={"increment": 10},
    )
    branch_b = PythonOperator(
        task_id="branch_b", python_callable=branch_value,
        op_kwargs={"increment": 100},
    )
    finish = PythonOperator(task_id="finish", python_callable=finish_value)

    # Веткам не нужно ждать друг друга. finish ждёт успеха обеих.
    start >> [branch_a, branch_b] >> finish
