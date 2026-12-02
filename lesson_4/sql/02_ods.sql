-- Сравните типы STG (text) с ODS (date/numeric/timestamptz).
select promo_id,product_id,status,start_date,discount_percent,promo_product_key,row_hash,last_modified_date,loaded_at from ods.calendar where promo_id='P00001';
