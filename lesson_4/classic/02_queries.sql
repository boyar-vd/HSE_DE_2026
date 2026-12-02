-- Классические интервалы заданы по as_of, dbt-интервалы — по времени наблюдения.
select * from classic_etl.state;
select * from classic_dm.summary order by status;
select promo_id,product_id,status,discount_percent,valid_from,valid_to,is_current
from classic_dds.calendar_history where promo_id='P00001' order by product_id,valid_from;
