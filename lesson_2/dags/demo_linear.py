"""Линейный граф: Python-задачи печатают значения и передают их через XCom."""

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator


def start_value():
    # Печатаем константу в лог. return автоматически сохраняется в XCom
    # с ключом return_value, поскольку do_xcom_push=True по умолчанию.
    print("start: 10")
    return 10


def process_value(ti):
    # PythonOperator передаёт ti (Task Instance) из context выполнения.
    # Читаем return_value задачи start в текущем запуске DAG.
    value = ti.xcom_pull(task_ids="start")
    result = value + 5
    print(f"process: {value} + 5 = {result}")
    return result


def finish_value(ti):
    value = ti.xcom_pull(task_ids="process")
    print(f"finish: получено {value}")
    return value


with DAG(
    dag_id="demo_linear",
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
    process = PythonOperator(task_id="process", python_callable=process_value)
    finish = PythonOperator(task_id="finish", python_callable=finish_value)


    start >> process >> finish
