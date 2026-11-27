SELECT sale_date, sum(net_amount) AS net_revenue, count(DISTINCT order_id) AS orders
FROM mart_sales.sales GROUP BY sale_date ORDER BY sale_date;
