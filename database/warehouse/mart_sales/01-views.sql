-- Uma linha por item elegível. Pagamentos já foram consolidados antes da carga da fato.
CREATE VIEW mart_sales.sales AS
SELECT f.order_item_id, f.order_id, d.full_date AS sale_date, d.year, d.month,
 p.product_id, p.name AS product_name, c.category_id, c.name AS category_name,
 u.customer_id, u.name AS customer_name, u.city, u.state,
 m.method AS payment_method, f.quantity, f.gross_amount, f.discount_amount, f.net_amount
FROM dw.fact_sales f JOIN dw.dim_date d USING(date_key)
JOIN dw.dim_product p USING(product_key) JOIN dw.dim_category c USING(category_key)
JOIN dw.dim_customer u USING(customer_key) JOIN dw.dim_payment_method m USING(payment_method_key)
WHERE f.eligible;
CREATE VIEW mart_sales.monthly AS
SELECT date_trunc('month',sale_date)::date AS month,
 sum(gross_amount) AS gross_revenue, sum(discount_amount) AS discounts,
 sum(net_amount) AS net_revenue, count(DISTINCT order_id) AS orders,
 sum(quantity) AS units, sum(net_amount)/NULLIF(count(DISTINCT order_id),0) AS average_ticket
FROM mart_sales.sales GROUP BY 1;
CREATE VIEW mart_sales.by_category AS
SELECT category_id, category_name, sum(gross_amount) AS gross_revenue,
 sum(net_amount) AS net_revenue, sum(quantity) AS units, count(DISTINCT order_id) AS orders
FROM mart_sales.sales GROUP BY 1,2;
CREATE VIEW mart_sales.by_product AS
SELECT product_id, sum(quantity) AS units, sum(net_amount) AS net_revenue
FROM mart_sales.sales GROUP BY 1;
CREATE VIEW mart_sales.by_customer AS
SELECT customer_id, customer_name, count(DISTINCT order_id) AS orders,
 sum(quantity) AS units, sum(net_amount) AS net_revenue
FROM mart_sales.sales GROUP BY 1,2;
CREATE VIEW mart_sales.by_payment_method AS
SELECT payment_method, count(DISTINCT order_id) AS orders, sum(net_amount) AS net_revenue
FROM mart_sales.sales GROUP BY 1;
