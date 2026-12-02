-- Один покупатель меняет город: Тверь → Казань → Сочи.
-- Даты t1/t2/t3 заменены конкретными датами для понятных SELECT.
-- Весь пример можно повторить: очищаем только учебные таблицы demo_scd.
begin;
create schema if not exists demo_scd;

-- SCD0: город регистрации фиксируем при первом появлении.
create table if not exists demo_scd.type0(customer_id text primary key, registration_city text);
truncate demo_scd.type0;
insert into demo_scd.type0 values('C1','Тверь');
-- Источник прислал другой город, но договор SCD0 запрещает менять это поле.
insert into demo_scd.type0 values('C1','Казань') on conflict(customer_id) do nothing;

-- SCD1: текущее значение перезаписываем, прежнее не сохраняем.
create table if not exists demo_scd.type1(customer_id text primary key, city text);
truncate demo_scd.type1;
insert into demo_scd.type1 values('C1','Тверь');
update demo_scd.type1 set city='Казань' where customer_id='C1';
update demo_scd.type1 set city='Сочи' where customer_id='C1';

-- SCD2: разные состояния — разные строки, интервалы [from, to).
create table if not exists demo_scd.type2(
 version_key integer primary key,customer_id text,city text,
 valid_from date,valid_to date,
 is_current boolean generated always as (valid_to is null) stored
);
truncate demo_scd.type2;
insert into demo_scd.type2(version_key,customer_id,city,valid_from) values(1,'C1','Тверь','2026-11-01');
-- Закрываем прежнюю версию и вставляем следующую в той же транзакции.
update demo_scd.type2 set valid_to='2026-11-10' where customer_id='C1' and valid_to is null;
insert into demo_scd.type2(version_key,customer_id,city,valid_from) values(2,'C1','Казань','2026-11-10');
update demo_scd.type2 set valid_to='2026-11-20' where customer_id='C1' and valid_to is null;
insert into demo_scd.type2(version_key,customer_id,city,valid_from) values(3,'C1','Сочи','2026-11-20');

-- SCD3: одна строка хранит текущий и один предыдущий город.
create table if not exists demo_scd.type3(customer_id text primary key,city text,previous_city text);
truncate demo_scd.type3;
insert into demo_scd.type3 values('C1','Тверь',null);
-- В PostgreSQL правые части UPDATE читают значения строки до изменения.
update demo_scd.type3 set previous_city=city,city='Казань' where customer_id='C1';
update demo_scd.type3 set previous_city=city,city='Сочи' where customer_id='C1';
commit;

-- Показать по очереди в DBeaver: тип 0 сохраняет Тверь, тип 1 — только Сочи,
-- тип 2 — все три строки, тип 3 — Сочи и Казань (Тверь уже потеряна).
select * from demo_scd.type0;
select * from demo_scd.type1;
select * from demo_scd.type2 order by valid_from;
select * from demo_scd.type3;
