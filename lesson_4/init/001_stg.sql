-- Сырые значения остаются текстом. PostgreSQL не разворачивает JSON-массивы.
create schema stg;
create table stg.batches (
 snapshot_id text primary key,as_of timestamptz unique not null,
 manifest_sha256 text not null,loaded_at timestamptz not null default clock_timestamp(),
 built_at timestamptz
);
create table stg.current_batch(singleton boolean primary key check(singleton),snapshot_id text references stg.batches);
create table stg.documents(snapshot_id text references stg.batches,document_name text,payload jsonb,primary key(snapshot_id,document_name));
create table stg.calendar(
 snapshot_id text references stg.batches,promo_id text,product_id text,promo_name text,status text,
 retailer_id text,start_date text,end_date text,mechanic_id text,discount_percent text,
 bundle_size text,last_modified_date text,primary key(snapshot_id,promo_id,product_id)
);
create table stg.products(snapshot_id text references stg.batches,product_id text,name text,category text,brand text,primary key(snapshot_id,product_id));
create table stg.retailers(snapshot_id text references stg.batches,retailer_id text,name text,region text,primary key(snapshot_id,retailer_id));
create table stg.mechanics(snapshot_id text references stg.batches,mechanic_id text,name text,min_products text,primary key(snapshot_id,mechanic_id));
create view stg.current_documents as select d.* from stg.documents d join stg.current_batch c using(snapshot_id);
