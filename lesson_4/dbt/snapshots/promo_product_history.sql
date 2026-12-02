{% snapshot promo_product_history %}
{{ config(target_schema='dds',unique_key='promo_product_key',strategy='check',
          check_cols=['row_hash'],invalidate_hard_deletes=true) }}
-- SCD2 одной пары промо–продукт: изменение строки создаёт версию, исчезновение закрывает её.
-- Snapshot_id и loaded_at сохраняем для аудита, но не сравниваем как бизнес-атрибуты.
select * from {{ ref('ods_calendar') }}
{% endsnapshot %}
