-- Маленький внешний источник для знакомства с dbt.
-- PostgreSQL выполняет этот файл при первом создании volume.
create table stg.demo_orders (
 order_id text, customer_id text, order_date_text text, amount_text text
);
insert into stg.demo_orders values
 ('101','C1','2026-11-01','100.50'),
 ('102','C1','2026-11-02','200.00'),
 ('103','C2','2026-11-02','50.00');
