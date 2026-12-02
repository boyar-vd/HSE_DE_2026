{{ config(alias='retailers') }}
select d.* from {{ ref('ods_retailers_archive') }} d
join {{ source('stg','current_batch') }} b using(snapshot_id)
