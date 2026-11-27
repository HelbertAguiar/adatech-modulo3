-- Exemplo para o produto 1; substitua a chave para analisar outro produto.
SELECT reference_date, quantity, min_stock FROM mart_inventory.history
WHERE product_id=1 ORDER BY reference_date;
