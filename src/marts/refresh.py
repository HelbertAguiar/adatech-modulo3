from sqlalchemy import text


def refresh(conn):
    # Views comuns refletem o DW na mesma transação, sem refresh materializado.
    sales = conn.execute(
        text("SELECT coalesce(sum(net_revenue),0) FROM mart_sales.monthly")
    ).scalar_one()
    dw = conn.execute(
        text("SELECT coalesce(sum(net_amount),0) FROM dw.fact_sales WHERE eligible")
    ).scalar_one()
    if sales != dw:
        raise ValueError("Divergência entre mart comercial e DW")
    return conn.execute(
        text("SELECT count(*) FROM mart_inventory.current_stock")
    ).scalar_one()
