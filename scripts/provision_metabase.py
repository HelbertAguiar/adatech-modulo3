"""Provisionamento idempotente do laboratório via API Metabase 0.51.6."""

import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = os.getenv("METABASE_URL", "http://metabase:3000").rstrip("/")
SESSION = None


def api(method, path, payload=None):
    headers = {"Content-Type": "application/json"}
    if SESSION:
        headers["X-Metabase-Session"] = SESSION
    request = Request(
        BASE + "/api" + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=120) as response:
            body = response.read()
            return json.loads(body) if body else None
    except HTTPError as exc:
        # Apenas a resposta de erro, nunca o request com credenciais.
        detail = exc.read().decode()[:1500]
        raise RuntimeError(
            f"Metabase {method} {path}: HTTP {exc.code}: {detail}"
        ) from None


def items(result):
    return result if isinstance(result, list) else result.get("data", [])


def main():
    global SESSION
    email = os.environ["METABASE_ADMIN_EMAIL"]
    password = os.environ["METABASE_ADMIN_PASSWORD"]
    if not password:
        raise ValueError("Configure METABASE_ADMIN_PASSWORD no ambiente local")
    for attempt in range(30):
        try:
            if api("GET", "/health").get("status") == "ok":
                break
        except (URLError, RuntimeError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError(
            "Metabase não ficou saudável em 60 segundos; tente novamente após inicialização"
        )
    properties = api("GET", "/session/properties")
    if not properties.get("has-user-setup", False):
        api(
            "POST",
            "/setup",
            {
                "token": properties["setup-token"],
                "user": {
                    "first_name": "Nova",
                    "last_name": "Commerce",
                    "email": email,
                    "password": password,
                },
                "prefs": {
                    "site_name": "NovaCommerce",
                    "site_locale": "pt_BR",
                    "allow_tracking": False,
                },
            },
        )
    SESSION = api("POST", "/session", {"username": email, "password": password})["id"]
    try:
        database = next(
            (
                x
                for x in items(api("GET", "/database"))
                if x["name"] == "NovaCommerce — Data Marts"
            ),
            None,
        )
        if database is None:
            database = api(
                "POST",
                "/database",
                {
                    "name": "NovaCommerce — Data Marts",
                    "engine": "postgres",
                    "details": {
                        "host": "warehouse",
                        "port": 5432,
                        "dbname": os.environ["DW_DB"],
                        "user": os.environ["BI_USER"],
                        "password": os.environ["BI_PASSWORD"],
                        "ssl": False,
                    },
                    "is_full_sync": True,
                    "auto_run_queries": True,
                },
            )
        collection = next(
            (
                x
                for x in items(api("GET", "/collection"))
                if x["name"] == "NovaCommerce"
            ),
            None,
        )
        if collection is None:
            collection = api(
                "POST",
                "/collection",
                {
                    "name": "NovaCommerce",
                    "description": "Indicadores do projeto acadêmico, derivados exclusivamente dos Data Marts.",
                },
            )
        charts = [
            (
                "Comercial",
                "Faturamento mensal",
                "sales/monthly.sql",
                "bar",
                "month",
                ["net_revenue", "gross_revenue"],
            ),
            ("Comercial", "Ticket médio", "sales/ticket.sql", "scalar", None, []),
            (
                "Comercial",
                "Quantidade de pedidos",
                "sales/orders.sql",
                "scalar",
                None,
                [],
            ),
            (
                "Comercial",
                "Ranking de produtos",
                "sales/top_products.sql",
                "bar",
                "product_id",
                ["units"],
            ),
            (
                "Comercial",
                "Vendas por categoria",
                "sales/categories.sql",
                "bar",
                "category_name",
                ["net_revenue"],
            ),
            (
                "Comercial",
                "Evolução temporal das vendas",
                "sales/daily.sql",
                "line",
                "sale_date",
                ["net_revenue"],
            ),
            (
                "Estoque",
                "Produtos com estoque crítico",
                "inventory/critical.sql",
                "table",
                None,
                [],
            ),
            (
                "Estoque",
                "Produtos sem estoque",
                "inventory/out_of_stock.sql",
                "table",
                None,
                [],
            ),
            (
                "Estoque",
                "Evolução da posição — produto 1",
                "inventory/history.sql",
                "line",
                "reference_date",
                ["quantity", "min_stock"],
            ),
            (
                "Estoque",
                "Movimentações de entrada e saída",
                "inventory/movements.sql",
                "line",
                "movement_date",
                ["inbound_units", "outbound_units"],
            ),
            (
                "Estoque",
                "Cobertura estimada e giro",
                "inventory/coverage.sql",
                "table",
                None,
                [],
            ),
        ]
        cards = items(api("GET", "/card"))
        groups = {name: [] for name in ("Comercial", "Estoque")}
        for group, name, file, display, dimension, metrics in charts:
            card = next(
                (
                    x
                    for x in cards
                    if x["name"] == name and x.get("collection_id") == collection["id"]
                ),
                None,
            )
            if card is None:
                settings = (
                    {"graph.dimensions": [dimension], "graph.metrics": metrics}
                    if dimension
                    else {}
                )
                card = api(
                    "POST",
                    "/card",
                    {
                        "name": name,
                        "collection_id": collection["id"],
                        "display": display,
                        "visualization_settings": settings,
                        "dataset_query": {
                            "database": database["id"],
                            "type": "native",
                            "native": {
                                "query": (Path("queries") / file).read_text(),
                                "template-tags": {},
                            },
                        },
                    },
                )
            result = api("POST", f'/card/{card["id"]}/query', {})
            if result.get("status") != "completed":
                raise RuntimeError(
                    f'Consulta do cartão {name} falhou: {result.get("error")}'
                )
            groups[group].append(card["id"])
        dashboards = items(api("GET", "/dashboard"))
        output = []
        for group, card_ids in groups.items():
            name = f"NovaCommerce — {group}"
            dashboard = next(
                (
                    x
                    for x in dashboards
                    if x["name"] == name and x.get("collection_id") == collection["id"]
                ),
                None,
            )
            if dashboard is None:
                dashboard = api(
                    "POST",
                    "/dashboard",
                    {
                        "name": name,
                        "collection_id": collection["id"],
                        "description": "Atualizado após cada publicação bem-sucedida do ETL. Datas em UTC; valores monetários em BRL.",
                        "parameters": [],
                    },
                )
            detail = api("GET", f'/dashboard/{dashboard["id"]}')
            existing = detail.get("dashcards", [])
            present = {x.get("card_id") for x in existing}
            additions = []
            for card_id in card_ids:
                if card_id not in present:
                    position = len(existing) + len(additions)
                    additions.append(
                        {
                            "id": -1 - len(additions),
                            "card_id": card_id,
                            "row": (position // 2) * 6,
                            "col": (position % 2) * 9,
                            "size_x": 9,
                            "size_y": 6,
                            "parameter_mappings": [],
                            "visualization_settings": {},
                        }
                    )
            if additions:
                api(
                    "PUT",
                    f'/dashboard/{dashboard["id"]}/cards',
                    {"cards": existing + additions},
                )
            verified = api("GET", f'/dashboard/{dashboard["id"]}')
            if not set(card_ids).issubset(
                {x.get("card_id") for x in verified["dashcards"]}
            ):
                raise RuntimeError("Dashboard não contém todos os cartões esperados")
            output.append(
                {
                    "dashboard": name,
                    "path": f'/dashboard/{dashboard["id"]}',
                    "cards": len(card_ids),
                }
            )
        print(
            json.dumps(
                {
                    "database_id": database["id"],
                    "dashboards": output,
                    "queries_verified": len(charts),
                },
                ensure_ascii=False,
            )
        )
    finally:
        api("DELETE", "/session", {"metabase-session-id": SESSION})
        SESSION = None


if __name__ == "__main__":
    main()
