select * from {{ ref('sales_daily') }} where revenue<0 or paid_orders<=0
