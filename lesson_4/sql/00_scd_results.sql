-- Обзор после выполнения sql/00_scd_types.sql.
select 'SCD0: исходный город' as approach,registration_city as city,null::text as previous_city
from demo_scd.type0
union all
select 'SCD1: текущее значение',city,null::text from demo_scd.type1
union all
select 'SCD3: текущий и предыдущий',city,previous_city from demo_scd.type3;
select version_key,customer_id,city,valid_from,valid_to,is_current from demo_scd.type2 order by valid_from;
