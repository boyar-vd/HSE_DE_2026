-- Тот же источник, что у dbt: stg.demo_orders, три текстовых заказа.
-- Результаты функций находятся в отдельных схемах для сравнения с dbt.
create schema if not exists classic_etl;
create schema if not exists classic_ods;
create schema if not exists classic_dm;

create table if not exists classic_ods.orders (
    order_id integer primary key,
    customer_id text not null,
    order_date date not null,
    amount numeric(12,2) not null
);
create table if not exists classic_dm.customer_totals (
    customer_id text primary key,
    order_count bigint not null,
    total_amount numeric not null
);

-- Шаг 1: полностью обновляем типизированные заказы.
create or replace function classic_etl.refresh_orders()
returns void 
language plpgsql 
as $$
begin
    -- Очищаем результат. Вместе с INSERT это часть текущей транзакции.
    truncate classic_ods.orders;

    insert into classic_ods.orders(order_id,customer_id,order_date,amount)
    select 
        order_id::integer,
        customer_id,stg.demo_orders
        order_date_text::date,
        amount_text::numeric(12,2)
    from stg.demo_orders;

    truncate stg.demo_orders;

    analyze classic_ods.orders;

end;
$$;

-- Шаг 2: рассчитываем витрину, одна строка — один покупатель.
create or replace function classic_etl.refresh_customer_totals()
returns void language plpgsql as $$
begin

    truncate classic_dm.customer_totals;

    insert into classic_dm.customer_totals(customer_id,order_count,total_amount)
    select 
        customer_id
        ,count(*)
        ,sum(amount)
    from classic_ods.orders
    group by customer_id;

    analyze classic_dm.customer_totals;

end;
$$;

-- Координатор: порядок шагов описываем явно.
create or replace function classic_etl.run_orders_pipeline()
returns jsonb language plpgsql as $$
begin
    -- Два вызова координатора не выполняются одновременно.
    perform pg_advisory_xact_lock(30030);
    
    -- PERFORM вызывает функцию, когда её результат не нужен.
    perform classic_etl.refresh_orders();
    perform classic_etl.refresh_customer_totals();
    -- Возвращаем счётчики для демонстрации результата.
    return jsonb_build_object(
        'orders',(select count(*) from classic_ods.orders),
        'customers',(select count(*) from classic_dm.customer_totals)
    );
    -- COMMIT здесь не нужен: транзакцией управляет вызывающий клиент.
    -- При ошибке изменения всего вызова откатываются.
end;
$$;
