"""Reconstrução transacional das fatos: simples e consistente para este volume local."""

from pathlib import Path
from sqlalchemy import text


def load_warehouse(conn):
    sql = Path(__file__).with_name("load.sql").read_text()
    # psycopg permite o script sem parâmetros pelo cursor, na mesma transação SQLAlchemy.
    with conn.connection.cursor() as cursor:
        cursor.execute(sql)
    return conn.execute(text("SELECT count(*) FROM dw.fact_sales")).scalar_one()
