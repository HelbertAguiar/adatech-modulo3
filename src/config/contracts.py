"""Contrato compartilhado pelo saneamento e pelas views tipadas da Curada."""

ENTITIES = {
    "categories": {"id": "bigint", "name": "text", "updated_at": "timestamptz"},
    "customers": {
        "id": "bigint",
        "name": "text",
        "email": "text",
        "city": "text",
        "state": "text",
        "created_at": "timestamptz",
        "updated_at": "timestamptz",
    },
    "products": {
        "id": "bigint",
        "category_id": "bigint",
        "name": "text",
        "price": "numeric(14,2)",
        "min_stock": "integer",
        "created_at": "timestamptz",
        "updated_at": "timestamptz",
    },
    "orders": {
        "id": "bigint",
        "customer_id": "bigint",
        "status": "text",
        "ordered_at": "timestamptz",
        "updated_at": "timestamptz",
    },
    "order_items": {
        "id": "bigint",
        "order_id": "bigint",
        "product_id": "bigint",
        "quantity": "integer",
        "unit_price": "numeric(14,2)",
        "discount": "numeric(14,2)",
        "updated_at": "timestamptz",
    },
    "payments": {
        "id": "bigint",
        "order_id": "bigint",
        "method": "text",
        "status": "text",
        "amount": "numeric(14,2)",
        "paid_at": "timestamptz",
        "updated_at": "timestamptz",
    },
    "stock": {
        "id": "bigint",
        "quantity": "integer",
        "reference_at": "timestamptz",
        "updated_at": "timestamptz",
    },
    "inventory_movements": {
        "id": "bigint",
        "product_id": "bigint",
        "order_item_id": "bigint",
        "kind": "text",
        "quantity": "integer",
        "occurred_at": "timestamptz",
        "updated_at": "timestamptz",
    },
}
NULLABLE = {("payments", "paid_at"), ("inventory_movements", "order_item_id")}
REFERENCES = {
    "products": {"category_id": "categories"},
    "orders": {"customer_id": "customers"},
    "order_items": {"order_id": "orders", "product_id": "products"},
    "payments": {"order_id": "orders"},
    "stock": {"id": "products"},
    "inventory_movements": {"product_id": "products", "order_item_id": "order_items"},
}
