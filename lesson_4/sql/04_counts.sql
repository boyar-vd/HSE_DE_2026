select (select count(*) from ods.promotions) as current_promos,
       (select count(*) from ods.calendar) as current_pairs,
       (select count(*) from dds.fct_promo_products) as pair_versions,
       (select count(*) from dds.fct_promo_products where is_current) as open_versions,
       (select count(*) from dm.mart_marketing_calendar) as calendar_promos;
