-- built_at остаётся NULL, пока все проверки dbt не пройдут.
select snapshot_id,as_of,loaded_at,built_at from stg.batches order by as_of;
-- owner сохраняется между задачами и не позволяет пропустить незавершённый запуск.
select snapshot_id,owner,started_at from stg.pipeline_state;
select fail_dbt_check from stg.demo_control;
