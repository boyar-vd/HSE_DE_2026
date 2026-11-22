SELECT COUNT(*) AS total, COUNT(DISTINCT order_id) AS unique_orders FROM stg.orders;

SELECT * FROM stg.orders ORDER BY id LIMIT 5;

SELECT status, COUNT(*) AS orders, SUM(amount) AS amount
FROM stg.orders GROUP BY status ORDER BY status;

SELECT COUNT(*) AS invalid_orders FROM stg.orders
WHERE amount <= 0 
   OR user_id <= 0
   OR status NOT IN ('new', 'processing', 'delivered', 'cancelled');
