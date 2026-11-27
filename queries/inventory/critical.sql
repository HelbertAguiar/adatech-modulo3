SELECT product_id, product_name, quantity, min_stock, reference_date
FROM mart_inventory.current_stock WHERE is_critical ORDER BY quantity, product_id;
