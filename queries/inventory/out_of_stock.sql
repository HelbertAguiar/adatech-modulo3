SELECT product_id, product_name, reference_date
FROM mart_inventory.current_stock WHERE is_out_of_stock ORDER BY product_id;
