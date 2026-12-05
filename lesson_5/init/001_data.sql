-- Подготовленный ODS интернет-магазина. Генератор детерминированный.
CREATE DATABASE superset;
CREATE SCHEMA ods;
CREATE TABLE ods.orders (
  order_id integer PRIMARY KEY, order_date date NOT NULL,
  channel text NOT NULL, status text NOT NULL,
  amount numeric(12,2) NOT NULL, loaded_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO ods.orders(order_id,order_date,channel,status,amount)
SELECT i,DATE '2026-11-01'+((i-1)%30),
       CASE WHEN i%7=0 THEN 'app' WHEN i%3=1 THEN 'web' ELSE 'store' END,
       CASE WHEN i%10=0 THEN 'cancelled' ELSE 'paid' END,100+(i%17)*25
FROM generate_series(1,1000) AS g(i);
CREATE TABLE ods.order_items (
  order_id integer REFERENCES ods.orders, line_number integer,
  product_id text NOT NULL, PRIMARY KEY(order_id,line_number)
);
INSERT INTO ods.order_items
SELECT o.order_id,n,'SKU'||lpad(((o.order_id+n)%50)::text,3,'0')
FROM ods.orders o JOIN generate_series(1,3) AS g(n) ON n<=1+o.order_id%3;
-- Подключение BI имеет только чтение в аналитической БД.
CREATE USER bi_reader WITH PASSWORD 'bi_password';
SELECT format('GRANT CONNECT ON DATABASE %I TO bi_reader',current_database()) \gexec
GRANT USAGE ON SCHEMA ods TO bi_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA ods TO bi_reader;
