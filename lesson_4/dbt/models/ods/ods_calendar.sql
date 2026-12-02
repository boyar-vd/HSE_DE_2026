{{ config(alias='calendar') }}
-- Текущий пакет выбираем обычным JOIN. Одна строка = промо × продукт.
select a.* from {{ ref('ods_calendar_archive') }} a
join {{ source('stg','current_batch') }} b using(snapshot_id)
