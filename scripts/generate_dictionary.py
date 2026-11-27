"""Gera o dicionário a partir dos catálogos dos bancos inicializados."""

from sqlalchemy import text
from src.config.settings import engine_for

PURPOSE = {
    "categories": (
        "Cadastro de categorias",
        "Uma categoria",
        "Cadastro OLTP; descrição Type 1 no DW",
    ),
    "customers": (
        "Cadastro de clientes sintéticos",
        "Um cliente",
        "Cadastro OLTP; email não segue ao DW",
    ),
    "products": (
        "Catálogo e parâmetros de reposição",
        "Um produto",
        "Cadastro OLTP; alterações observadas originam SCD2",
    ),
    "orders": (
        "Cabeçalho de pedidos",
        "Um pedido",
        "Plataforma; status determina elegibilidade junto ao pagamento",
    ),
    "order_items": (
        "Itens, preços e descontos",
        "Um item de pedido",
        "Plataforma; desconto é total do item",
    ),
    "payments": (
        "Tentativas de pagamento",
        "Uma tentativa",
        "Gateway simulado; agrupar confirmados por pedido",
    ),
    "stock": (
        "Posição atual do depósito",
        "Um produto",
        "Gestão de estoque; reconciliada com soma dos movimentos",
    ),
    "inventory_movements": (
        "Entradas e saídas físicas",
        "Um movimento",
        "Gestão de estoque; saída vinculada opcionalmente a item",
    ),
    "raw.records": (
        "Evidências de ingestão",
        "Uma ocorrência por lote/entidade/ordinal",
        "row_to_json da origem ou fixture; conteúdo sem regra de negócio",
    ),
    "curated.records": (
        "Estado corrente normalizado",
        "Uma entidade e ID",
        "Raw; contrato, deduplicação, atualização mais recente e FK lógica",
    ),
    "curated.product_versions": (
        "Versões observadas de produto",
        "Um produto e timestamp",
        "Raw aceita; conserva alterações para SCD2",
    ),
    "curated.quarantine": (
        "Rejeições e causas",
        "Uma ocorrência Raw rejeitada",
        "Raw; validação de campo, referência ou negócio",
    ),
    "metadata.batches": (
        "Controle de execuções",
        "Um UUID de lote",
        "Pipeline; contadores e estados transacionais",
    ),
    "metadata.checkpoints": (
        "Fronteira incremental confirmada",
        "Uma origem",
        "Pipeline; avança somente com commit da publicação",
    ),
    "metadata.stage_metrics": (
        "Contagens e durações por etapa",
        "Um lote e etapa",
        "Pipeline; upsert da última tentativa concluída",
    ),
    "dw.dim_date": ("Calendário UTC", "Um dia", "Datas da Curada; chave YYYYMMDD"),
    "dw.dim_customer": (
        "Contexto de cliente",
        "Um cliente",
        "curated.customers; Type 1, sem email",
    ),
    "dw.dim_category": (
        "Contexto de categoria",
        "Uma categoria",
        "curated.categories; Type 1",
    ),
    "dw.dim_product": (
        "Histórico descritivo de produto",
        "Uma versão de produto",
        "curated.product_versions; SCD2 com intervalos semiabertos",
    ),
    "dw.dim_payment_method": (
        "Contexto do pagamento",
        "Um método consolidado",
        "Lista pix, credit_card, boleto, mixed, unconfirmed",
    ),
    "dw.fact_sales": (
        "Medições de vendas",
        "Um item de pedido",
        "Itens + pedidos + pagamentos agrupados; dimensões pelo evento",
    ),
    "dw.fact_inventory_movement": (
        "Medições de movimentação",
        "Um movimento",
        "Curada; quantidade com sinal e dimensões pelo evento",
    ),
    "dw.fact_inventory_snapshot": (
        "Posição diária reconstruída",
        "Um produto e dia",
        "Soma acumulada dos movimentos; versão de produto no fechamento",
    ),
    "mart_sales.sales": (
        "Detalhe comercial elegível",
        "Um item elegível",
        "fact_sales e dimensões; filtro eligible",
    ),
    "mart_sales.monthly": (
        "Indicadores mensais",
        "Um mês",
        "sales; somas, count distinct e razão de ticket",
    ),
    "mart_sales.by_category": (
        "Resultado por categoria",
        "Uma categoria",
        "sales; somas e pedidos distintos",
    ),
    "mart_sales.by_product": (
        "Ranking de produtos",
        "Um ID de produto",
        "sales; agrega todas as versões SCD2",
    ),
    "mart_sales.by_customer": (
        "Volume por cliente",
        "Um cliente",
        "sales; somas e pedidos distintos",
    ),
    "mart_sales.by_payment_method": (
        "Distribuição de pagamento",
        "Um método",
        "sales; grupos mistos não são rateados",
    ),
    "mart_inventory.history": (
        "Histórico diário",
        "Um produto e dia",
        "Snapshot + dimensões; saldo semi-aditivo",
    ),
    "mart_inventory.movements": (
        "Fluxos diários",
        "Um produto e dia com movimento",
        "Movimentos + dimensões; somas por sinal",
    ),
    "mart_inventory.current_stock": (
        "Posição e reposição",
        "Um produto na última data global",
        "Histórico e movimentos; janela até 30 dias para giro/cobertura",
    ),
}
FIELDS = {
    "id": "Chave de negócio da entidade; em stock é também FK de produto.",
    "name": "Descrição ou nome sintético.",
    "email": "Email sintético example.test; não disponibilizado no DW.",
    "city": "Cidade sintética.",
    "state": "Sigla da UF.",
    "created_at": "Instante de cadastro em UTC.",
    "updated_at": "Instante de atualização da origem; trigger em UPDATE.",
    "category_id": "ID de categoria da origem.",
    "customer_id": "ID do cliente na origem.",
    "product_id": "ID do produto na origem; reúne suas versões dimensionais.",
    "order_id": "ID de pedido; contar distintamente para medir pedidos.",
    "order_item_id": "ID do item; em movimento pode ser nulo.",
    "movement_id": "ID do movimento na origem.",
    "price": "Preço de catálogo em BRL; não substitui o preço efetivo do item.",
    "min_stock": "Limiar mínimo de unidades em estoque.",
    "quantity": "Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo.",
    "unit_price": "Preço efetivo por unidade, BRL.",
    "discount": "Desconto total do item, BRL.",
    "status": "Estado: depende da entidade; domínios descritos nas constraints.",
    "ordered_at": "Instante de criação do pedido.",
    "paid_at": "Instante de confirmação; pode ser nulo se não confirmado.",
    "amount": "Valor da tentativa de pagamento, BRL.",
    "method": "Método de pagamento.",
    "kind": "in para entrada, out para saída.",
    "occurred_at": "Instante do movimento físico.",
    "reference_at": "Instante até o qual a posição operacional foi apurada.",
    "raw_id": "FK de linhagem para a ocorrência Raw.",
    "batch_id": "UUID do lote de ingestão/processamento.",
    "source": "Identificador de origem; fixtures são separadas da produção.",
    "entity": "Tabela/entidade de origem.",
    "ordinal": "Posição da ocorrência na entidade/lote; preserva duplicatas de entrada.",
    "source_id": "Chave original do registro.",
    "extracted_at": "Instante da extração consistente.",
    "ingested_at": "Instante de gravação Raw.",
    "payload": "Objeto JSONB original (Raw) ou normalizado (Curada).",
    "source_updated_at": "Atualização normalizada usada no upsert corrente.",
    "reason": "Motivo explícito da rejeição.",
    "rejected_at": "Instante do registro da rejeição.",
    "valid_from": "Início inclusivo da vigência.",
    "valid_to": "Fim exclusivo da vigência; infinity na versão atual.",
    "is_current": "Indica versão atual do produto.",
    "date_key": "Chave determinística YYYYMMDD, FK do calendário nas fatos.",
    "full_date": "Dia civil em UTC.",
    "year": "Ano.",
    "month": "Mês numérico na dimensão; início do mês na view mensal.",
    "day": "Dia do mês.",
    "quarter": "Trimestre de 1 a 4.",
    "customer_key": "Chave substituta da dimensão cliente.",
    "category_key": "Chave substituta de categoria.",
    "product_key": "Chave substituta de uma versão do produto.",
    "payment_method_key": "Chave substituta do método consolidado.",
    "category_name": "Nome da categoria.",
    "product_name": "Nome descritivo do produto.",
    "customer_name": "Nome sintético do cliente.",
    "payment_method": "Método consolidado; mixed para múltiplos métodos confirmados.",
    "gross_amount": "Quantidade vezes preço unitário do item, BRL.",
    "discount_amount": "Desconto total do item, BRL.",
    "net_amount": "Bruto menos desconto, BRL.",
    "eligible": "Pedido pago e total líquido coberto por pagamentos confirmados.",
    "signed_quantity": "Quantidade positiva na entrada e negativa na saída.",
    "sale_date": "Dia UTC do pedido.",
    "reference_date": "Data do fechamento do snapshot.",
    "movement_date": "Dia UTC do movimento.",
    "gross_revenue": "Soma de valores brutos elegíveis.",
    "net_revenue": "Soma de valores líquidos elegíveis.",
    "discounts": "Soma de descontos elegíveis.",
    "orders": "Quantidade de pedidos distintos no grupo.",
    "units": "Soma das unidades vendidas.",
    "average_ticket": "Receita líquida dividida por pedidos distintos.",
    "inbound_units": "Unidades de entrada no grupo.",
    "outbound_units": "Unidades de saída no grupo.",
    "net_units": "Entradas menos saídas.",
    "is_critical": "Saldo abaixo do mínimo.",
    "is_out_of_stock": "Saldo igual a zero.",
    "outbound_30d": "Saídas até 30 dias encerrados na data de referência.",
    "average_stock_30d": "Média dos saldos diários observados na janela.",
    "observed_days": "Número de dias observados, até 30.",
    "turnover_30d": "Saídas da janela / saldo médio; NULL se denominador zero.",
    "coverage_days": "Saldo / demanda média diária; NULL sem demanda.",
    "mode": "full, incremental ou fixture.",
    "started_at": "Início da criação do lote.",
    "finished_at": "Fim da tentativa mais recente.",
    "lower_bound": "Checkpoint inferior exclusivo; NULL na carga full.",
    "upper_bound": "Fronteira de extração superior inclusiva.",
    "extracted_count": "Total de ocorrências Raw no lote.",
    "accepted_count": "Ocorrências aceitas na Curada.",
    "rejected_count": "Ocorrências em quarentena.",
    "duplicate_count": "Ocorrências duplicadas exatas descartadas na Curada.",
    "duration_seconds": "Tempo da última tentativa em segundos.",
    "error": "Exceção da execução; NULL se sucesso.",
    "attempts": "Quantidade de tentativas do mesmo lote.",
    "watermark": "Fronteira superior já publicada com sucesso.",
    "stage": "Etapa ingestion, curated, dw ou marts.",
    "rows_count": "Quantidade da etapa.",
    "elapsed_seconds": "Duração da etapa em segundos.",
}
print("# Dicionário de dados\n")
print(
    "Gerado por [generate_dictionary.py](../scripts/generate_dictionary.py) a partir do PostgreSQL inicializado. Tipos, campos e constraints correspondem ao DDL executado. Valores financeiros são BRL; datas são UTC.\n"
)
for prefix, schemas, label in [
    ("OLTP", ["public"], "Origem operacional"),
    (
        "DW",
        ["metadata", "raw", "curated", "dw", "mart_sales", "mart_inventory"],
        "Banco analítico",
    ),
]:
    engine = engine_for(prefix)
    print(f"## {label}\n")
    with engine.connect() as conn:
        for schema in schemas:
            tables = (
                conn.execute(
                    text(
                        """SELECT table_name,table_type FROM information_schema.tables
                WHERE table_schema=:schema ORDER BY table_name"""
                    ),
                    {"schema": schema},
                )
                .mappings()
                .all()
            )
            for table in tables:
                name = table["table_name"]
                full = f"{schema}.{name}"
                purpose, grain, origin = PURPOSE.get(
                    full, PURPOSE.get(name, ("Registro analítico", "Ver chave", "ETL"))
                )
                if schema == "curated" and table["table_type"] == "VIEW":
                    origin = f"View tipada de curated.records, entidade {name}; campos normalizados pelo contrato Python."
                print(
                    f'### {full}\n\n{purpose} **Grão:** {grain}. **Origem e transformação:** {origin}. Tipo: {table["table_type"]}.\n'
                )
                print("| Campo | Tipo | Nulo | Significado |\n|---|---|---|---|")
                columns = conn.execute(
                    text(
                        """SELECT a.attname AS name,format_type(a.atttypid,a.atttypmod) AS type,
                    NOT a.attnotnull AS nullable FROM pg_attribute a
                    WHERE a.attrelid=CAST(:full AS regclass) AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum"""
                    ),
                    {"full": full},
                ).mappings()
                for col in columns:
                    null = "Sim" if col["nullable"] else "Não"
                    if table["table_type"] == "VIEW":
                        null = "Derivada¹"
                    print(
                        f'| `{col["name"]}` | `{col["type"]}` | {null} | {FIELDS.get(col["name"],"Campo derivado da regra da view.")} |'
                    )
                constraints = (
                    conn.execute(
                        text(
                            "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid=CAST(:full AS regclass) ORDER BY contype,conname"
                        ),
                        {"full": full},
                    )
                    .scalars()
                    .all()
                )
                indexes = (
                    conn.execute(
                        text(
                            "SELECT indexdef FROM pg_indexes WHERE schemaname=:schema AND tablename=:name AND indexdef LIKE 'CREATE UNIQUE%'"
                        ),
                        {"schema": schema, "name": name},
                    )
                    .scalars()
                    .all()
                )
                print("\n**Chaves e restrições:**\n")
                for rule in constraints + indexes:
                    print(f"- `{rule}`")
                if not constraints and not indexes:
                    print(
                        "Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem."
                    )
                print()
    engine.dispose()
print(
    "¹ Views não declaram NOT NULL no catálogo. A nulabilidade efetiva depende das tabelas de base, joins e divisões protegidas com NULLIF. Campos de data e moeda da Curada são convertidos por casts SQL após validação Python.\n"
)
