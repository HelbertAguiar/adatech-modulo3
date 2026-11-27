"""Uma transação operacional nova e uma alteração SCD2 para demonstração."""

from sqlalchemy import text


def demo_increment(engine):
    with engine.begin() as conn:
        conn.execute(
            text(
                "LOCK TABLE categories,customers,products,orders,order_items,payments,stock,inventory_movements IN EXCLUSIVE MODE"
            )
        )
        product = (
            conn.execute(text("SELECT * FROM products ORDER BY id LIMIT 1"))
            .mappings()
            .one()
        )
        pid = product["id"]
        conn.execute(
            text("UPDATE products SET name=name || ' v2',price=price+1 WHERE id=:id"),
            {"id": pid},
        )
        at = conn.execute(text("SELECT clock_timestamp()")).scalar_one()
        ids = {
            table: conn.execute(
                text(f"SELECT coalesce(max(id),0)+1 FROM {table}")
            ).scalar_one()
            for table in ("orders", "order_items", "payments", "inventory_movements")
        }
        customer = conn.execute(text("SELECT min(id) FROM customers")).scalar_one()
        params = dict(
            pid=pid,
            cid=customer,
            at=at,
            oid=ids["orders"],
            iid=ids["order_items"],
            payid=ids["payments"],
            mid=ids["inventory_movements"],
            price=product["price"] + 1,
        )
        conn.execute(
            text("INSERT INTO orders VALUES (:oid,:cid,'paid',:at,:at)"), params
        )
        conn.execute(
            text("INSERT INTO order_items VALUES (:iid,:oid,:pid,1,:price,0,:at)"),
            params,
        )
        conn.execute(
            text(
                "INSERT INTO payments VALUES (:payid,:oid,'pix','confirmed',:price,:at,:at)"
            ),
            params,
        )
        conn.execute(
            text(
                "INSERT INTO inventory_movements VALUES (:mid,:pid,NULL,'in',10,:at,:at)"
            ),
            params,
        )
        params["mid"] += 1
        conn.execute(
            text(
                "INSERT INTO inventory_movements VALUES (:mid,:pid,:iid,'out',1,:at,:at)"
            ),
            params,
        )
        conn.execute(text("UPDATE stock SET quantity=quantity+9 WHERE id=:pid"), params)
        conn.execute(text("UPDATE stock SET reference_at=:at"), params)
    return {"order_id": ids["orders"], "product_id": pid, "event_at": str(at)}
