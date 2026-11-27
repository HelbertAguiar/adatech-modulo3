SELECT coalesce(sum(gross_amount),0) AS faturamento_bruto,
 coalesce(sum(net_amount),0) AS faturamento_liquido,
 count(DISTINCT order_id) AS pedidos, coalesce(sum(quantity),0) AS unidades,
 sum(net_amount)/NULLIF(count(DISTINCT order_id),0) AS ticket_medio
FROM mart_sales.sales;
