select snapshot_id,as_of,loaded_at,built_at from stg.batches order by as_of;
select snapshot_id,document_name,jsonb_array_length(payload->'records') as records from stg.current_documents order by document_name;
select promo_id,product_id,start_date,discount_percent from stg.calendar where promo_id='P00001' order by snapshot_id,product_id;
