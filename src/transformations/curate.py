import json
from sqlalchemy import text
from src.config.contracts import ENTITIES
from src.quality.validation import normalize, validate_relations, InvalidRecord


def curate(conn, batch_id):
    state = {entity: {} for entity in ENTITIES}
    for current in conn.execute(
        text("SELECT entity,source_id,payload FROM curated.records")
    ).mappings():
        state[current["entity"]][current["source_id"]] = current["payload"]
    rows = (
        conn.execute(
            text("SELECT * FROM raw.records WHERE batch_id=:batch ORDER BY raw_id"),
            {"batch": batch_id},
        )
        .mappings()
        .all()
    )
    order = {name: i for i, name in enumerate(ENTITIES)}
    rows = sorted(
        rows,
        key=lambda r: (
            order.get(r["entity"], 99),
            str(r["payload"].get("updated_at", "")),
            r["raw_id"],
        ),
    )
    accepted, rejected, duplicates = [], [], 0
    seen = {}
    for raw in rows:
        entity = raw["entity"]
        try:
            row = normalize(entity, raw["payload"])
            key = (entity, row["id"], row["updated_at"])
            if key in seen:
                if seen[key] != row:
                    raise InvalidRecord(
                        "versões conflitantes com a mesma chave e atualização"
                    )
                duplicates += 1
                continue
            validate_relations(entity, row, state)
            previous = state[entity].get(row["id"])
            if (
                previous
                and previous["updated_at"] == row["updated_at"]
                and previous != row
            ):
                raise InvalidRecord("conflito com versão já aceita")
            seen[key] = row
            if previous is None or row["updated_at"] >= previous["updated_at"]:
                state[entity][row["id"]] = row
            accepted.append(
                dict(
                    entity=entity,
                    source_id=row["id"],
                    payload=json.dumps(row),
                    updated=row["updated_at"],
                    raw_id=raw["raw_id"],
                )
            )
        except InvalidRecord as exc:
            rejected.append(
                dict(
                    raw_id=raw["raw_id"],
                    batch=batch_id,
                    entity=entity,
                    payload=json.dumps(raw["payload"]),
                    reason=str(exc),
                )
            )
    if accepted:
        conn.execute(
            text(
                """INSERT INTO curated.records(entity,source_id,payload,source_updated_at,raw_id)
            VALUES (:entity,:source_id,CAST(:payload AS jsonb),:updated,:raw_id)
            ON CONFLICT(entity,source_id) DO UPDATE SET payload=excluded.payload,
            source_updated_at=excluded.source_updated_at,raw_id=excluded.raw_id
            WHERE excluded.source_updated_at >= curated.records.source_updated_at"""
            ),
            accepted,
        )
        versions = [row for row in accepted if row["entity"] == "products"]
        if versions:
            conn.execute(
                text(
                    """INSERT INTO curated.product_versions(product_id,valid_from,payload,raw_id)
                VALUES (:source_id,:updated,CAST(:payload AS jsonb),:raw_id)
                ON CONFLICT(product_id,valid_from) DO NOTHING"""
                ),
                versions,
            )
    conn.execute(
        text("DELETE FROM curated.quarantine WHERE batch_id=:batch"),
        {"batch": batch_id},
    )
    if rejected:
        conn.execute(
            text(
                """INSERT INTO curated.quarantine(raw_id,batch_id,entity,payload,reason)
            VALUES (:raw_id,:batch,:entity,CAST(:payload AS jsonb),:reason)"""
            ),
            rejected,
        )
    return len(accepted), len(rejected), duplicates
