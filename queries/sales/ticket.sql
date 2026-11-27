SELECT sum(net_amount)/NULLIF(count(DISTINCT order_id),0) AS ticket_medio FROM mart_sales.sales;
