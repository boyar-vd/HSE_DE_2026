-- Текущее состояние календаря: одна строка на промо, состав — массив.
select * from dm.mart_marketing_calendar
where promo_id in ('P00001','P00002') order by promo_id;
-- Краткий обзор календаря по статусам и механикам.
select status, mechanic_name, count(*) as promo_count
from dm.mart_marketing_calendar group by status,mechanic_name
order by status,mechanic_name;
