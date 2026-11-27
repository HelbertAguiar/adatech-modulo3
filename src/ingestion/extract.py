"""Extração consistente com limite superior protegido contra transações tardias."""

from datetime import datetime, timezone
from sqlalchemy import text
from src.config.contracts import ENTITIES
from src.config.settings import connect_retry


def extract(source_engine, lower_bound=None):
    rows = []
    with connect_retry(source_engine) as conn, conn.begin():
        conn.execute(text("SET LOCAL lock_timeout = '15s'"))
        # SHARE aguarda escritores e impede novos writes até terminar a leitura.
        conn.execute(text("LOCK TABLE " + ", ".join(ENTITIES) + " IN SHARE MODE"))
        upper = conn.execute(text("SELECT clock_timestamp()")).scalar_one()
        for entity in ENTITIES:
            predicate = "updated_at <= :upper"
            if lower_bound is not None:
                predicate += " AND updated_at > :lower"
            query = text(
                f"SELECT id, row_to_json(t)::text AS payload FROM {entity} t WHERE {predicate} ORDER BY updated_at,id"
            )
            for ordinal, row in enumerate(
                conn.execute(query, {"upper": upper, "lower": lower_bound}).mappings(),
                1,
            ):
                rows.append(
                    dict(
                        entity=entity,
                        ordinal=ordinal,
                        source_id=str(row["id"]),
                        payload=row["payload"],
                        extracted_at=upper,
                    )
                )
    return rows, upper


def store_raw(conn, batch_id, source, rows):
    if not rows:
        return
    statement = text(
        """INSERT INTO raw.records(batch_id,source,entity,ordinal,source_id,extracted_at,payload)
        VALUES (:batch_id,:source,:entity,:ordinal,:source_id,:extracted_at,CAST(:payload AS jsonb))
        ON CONFLICT (batch_id,entity,ordinal) DO NOTHING"""
    )
    for offset in range(0, len(rows), 2000):
        conn.execute(
            statement,
            [
                dict(row, batch_id=batch_id, source=source)
                for row in rows[offset : offset + 2000]
            ],
        )
