-- Альтернативный SCD2 на функциях PostgreSQL. Гранулярность: промо × продукт.
create schema if not exists classic_ods;
create schema if not exists classic_dds;
create schema if not exists classic_dm;
create schema if not exists classic_etl;
create table if not exists classic_ods.calendar(
 promo_product_key text primary key,promo_id text,product_id text,promo_name text,status text,
 retailer_id text,start_date date,end_date date,mechanic_id text,discount_percent numeric,
 bundle_size integer,last_modified_date timestamptz,row_hash text
);
create table if not exists classic_dds.calendar_history(
 like classic_ods.calendar including defaults,
 valid_from timestamptz not null,valid_to timestamptz,
 is_current boolean generated always as (valid_to is null) stored,
 version_key bigint generated always as identity primary key,
 check(valid_to is null or valid_to>=valid_from)
);
-- Запрещаем две открытые версии одного бизнес-ключа.
create unique index if not exists classic_one_current
 on classic_dds.calendar_history(promo_product_key) where valid_to is null;
create table if not exists classic_dm.summary(status text primary key,promo_count bigint,product_pairs bigint);
create table if not exists classic_etl.state(singleton boolean primary key check(singleton),snapshot_id text,as_of timestamptz);

create or replace function classic_etl.refresh_ods(p_snapshot text)
returns bigint language plpgsql as $$
declare v_rows bigint;
begin
 -- Полностью заменяем текущий ODS данными выбранного пакета.
 truncate classic_ods.calendar;
 insert into classic_ods.calendar
 select md5('promo_product:'||promo_id||':'||product_id),promo_id,product_id,promo_name,status,
        retailer_id,start_date::date,end_date::date,mechanic_id,discount_percent::numeric,
        bundle_size::integer,last_modified_date::timestamptz,
        -- Хешируем бизнес-поля. loaded_at и номер доставки не участвуют.
        md5(jsonb_build_array(promo_id,product_id,promo_name,status,retailer_id,
          start_date::date,end_date::date,mechanic_id,discount_percent::numeric(5,2),bundle_size::integer)::text)
 from stg.calendar where snapshot_id=p_snapshot;
 -- Возвращаем число вставленных строк для контроля результата.
 get diagnostics v_rows=row_count;
 if v_rows=0 then raise exception 'Пустой/неизвестный пакет %',p_snapshot;end if;
 return v_rows;
end $$;

create or replace function classic_etl.refresh_dds(p_as_of timestamptz)
returns void language plpgsql as $$
begin
 -- 1. Закрываем изменившиеся и исчезнувшие пары полного среза.
 update classic_dds.calendar_history h set valid_to=p_as_of
 where h.valid_to is null and not exists(
   select 1 from classic_ods.calendar o
   where o.promo_product_key=h.promo_product_key and o.row_hash=h.row_hash
 );
 -- 2. Добавляем пары, у которых теперь нет открытой версии.
 insert into classic_dds.calendar_history(promo_product_key,promo_id,product_id,promo_name,status,retailer_id,start_date,end_date,mechanic_id,discount_percent,bundle_size,last_modified_date,row_hash,valid_from,valid_to)
 select o.*,p_as_of,null::timestamptz from classic_ods.calendar o
 where not exists(select 1 from classic_dds.calendar_history h
                  where h.promo_product_key=o.promo_product_key and h.valid_to is null);
 -- Неизменившиеся пары не трогаем. Повтор не создаёт новые версии.
end $$;

create or replace function classic_etl.refresh_dm()
returns void language plpgsql as $$
begin
 -- Демонстрационная сводка использует только текущие версии.
 truncate classic_dm.summary;
 insert into classic_dm.summary
 select status,count(distinct promo_id),count(*)
 from classic_dds.calendar_history where is_current group by status;
end $$;

create or replace function classic_etl.run_batch(p_snapshot text)
returns jsonb language plpgsql as $$
declare v_as_of timestamptz;v_previous classic_etl.state%rowtype;v_rows bigint;
begin
 -- Не допускаем двух одновременных классических загрузок.
 perform pg_advisory_xact_lock(30004);
 select as_of into v_as_of from stg.batches where snapshot_id=p_snapshot;
 if not found then raise exception 'Нет пакета % в STG',p_snapshot;end if;
 select * into v_previous from classic_etl.state where singleton for update;
 if found then
   -- Повтор уже обработанного пакета безопасен, возврат назад запрещён.
   if v_previous.snapshot_id=p_snapshot then return jsonb_build_object('status','already_applied');end if;
   if v_as_of<=v_previous.as_of then raise exception 'Нарушен порядок пакетов';end if;
 end if;
 -- Функции работают в одной транзакции клиента. COMMIT внутри нет.
 v_rows:=classic_etl.refresh_ods(p_snapshot);
 perform classic_etl.refresh_dds(v_as_of);
 perform classic_etl.refresh_dm();
 -- Отмечаем состояние только после успешного выполнения всех переходов.
 insert into classic_etl.state values(true,p_snapshot,v_as_of)
 on conflict(singleton) do update set snapshot_id=excluded.snapshot_id,as_of=excluded.as_of;
 return jsonb_build_object('status','built','current_pairs',v_rows,
        'versions',(select count(*) from classic_dds.calendar_history));
end $$;
