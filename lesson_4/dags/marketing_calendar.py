"""Три явных шага: принимаем срез, выполняем dbt, отмечаем успех."""
from datetime import timedelta
import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

with DAG(
    dag_id='marketing_calendar',
    start_date=pendulum.datetime(2026, 1, 1, tz='UTC'),
    # Запускаем вручную, выбирая подготовленный срез. Расписания пока нет.
    schedule=None,
    # Не создаём обработки за прошлые интервалы.
    catchup=False,
    # Полные срезы применяем последовательно, без параллельных DagRun.
    max_active_runs=1,
    default_args={'retries': 0, 'execution_timeout': timedelta(minutes=10)},
    params={'snapshot': Param('snapshot_001', type='string',
                             enum=['snapshot_001', 'snapshot_002', 'snapshot_003'])},
    tags=['lesson_4', 'dbt', 'SCD2'],
    doc_md='Загрузка JSON → dbt build → отметка успеха. После ошибки исправьте причину и выполните Clear dbt_build с downstream.',
) as dag:
    # Jinja передаёт значения через env; команда использует переменные в кавычках.
    # RUN_ID один и тот же при повторе задач текущего DagRun.
    task_env={'SNAPSHOT': '{{ params.snapshot }}', 'RUN_ID': '{{ run_id }}'}

    load_snapshot = BashOperator(
        task_id='load_snapshot',
        bash_command='/opt/dbt-venv/bin/python /app/scripts/load_snapshot.py "$SNAPSHOT" --run-id "$RUN_ID"',
        env=task_env, append_env=True, skip_on_exit_code=None,
    )
    dbt_build = BashOperator(
        task_id='dbt_build',
        # dbt формирует и отправляет SQL. Преобразования считает PostgreSQL.
        bash_command='/opt/dbt-venv/bin/dbt build --project-dir /app/dbt --profiles-dir /app/dbt',
        env=task_env, append_env=True, skip_on_exit_code=None,
    )
    mark_complete = BashOperator(
        task_id='mark_complete',
        bash_command='/opt/dbt-venv/bin/python /app/scripts/mark_complete.py "$SNAPSHOT" --run-id "$RUN_ID"',
        env=task_env, append_env=True, skip_on_exit_code=None,
    )
    # Ненулевой код dbt делает задачу failed; отметка успеха не выполняется.
    load_snapshot >> dbt_build >> mark_complete
