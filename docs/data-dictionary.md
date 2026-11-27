# Dicionário de dados

Gerado por [generate_dictionary.py](../scripts/generate_dictionary.py) a partir do PostgreSQL inicializado. Tipos, campos e constraints correspondem ao DDL executado. Valores financeiros são BRL; datas são UTC.

## Origem operacional

### public.categories

Cadastro de categorias **Grão:** Uma categoria. **Origem e transformação:** Cadastro OLTP; descrição Type 1 no DW. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `name` | `text` | Não | Descrição ou nome sintético. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `PRIMARY KEY (id)`
- `UNIQUE (name)`
- `CREATE UNIQUE INDEX categories_pkey ON public.categories USING btree (id)`
- `CREATE UNIQUE INDEX categories_name_key ON public.categories USING btree (name)`

### public.customers

Cadastro de clientes sintéticos **Grão:** Um cliente. **Origem e transformação:** Cadastro OLTP; email não segue ao DW. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `name` | `text` | Não | Descrição ou nome sintético. |
| `email` | `text` | Não | Email sintético example.test; não disponibilizado no DW. |
| `city` | `text` | Não | Cidade sintética. |
| `state` | `character(2)` | Não | Sigla da UF. |
| `created_at` | `timestamp with time zone` | Não | Instante de cadastro em UTC. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `PRIMARY KEY (id)`
- `UNIQUE (email)`
- `CREATE UNIQUE INDEX customers_pkey ON public.customers USING btree (id)`
- `CREATE UNIQUE INDEX customers_email_key ON public.customers USING btree (email)`

### public.inventory_movements

Entradas e saídas físicas **Grão:** Um movimento. **Origem e transformação:** Gestão de estoque; saída vinculada opcionalmente a item. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `product_id` | `bigint` | Não | ID do produto na origem; reúne suas versões dimensionais. |
| `order_item_id` | `bigint` | Sim | ID do item; em movimento pode ser nulo. |
| `kind` | `text` | Não | in para entrada, out para saída. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `occurred_at` | `timestamp with time zone` | Não | Instante do movimento físico. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK (((order_item_id IS NULL) OR (kind = 'out'::text)))`
- `CHECK ((kind = ANY (ARRAY['in'::text, 'out'::text])))`
- `CHECK ((quantity > 0))`
- `FOREIGN KEY (order_item_id) REFERENCES order_items(id)`
- `FOREIGN KEY (product_id) REFERENCES products(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX inventory_movements_pkey ON public.inventory_movements USING btree (id)`
- `CREATE UNIQUE INDEX one_sale_movement ON public.inventory_movements USING btree (order_item_id) WHERE (order_item_id IS NOT NULL)`

### public.order_items

Itens, preços e descontos **Grão:** Um item de pedido. **Origem e transformação:** Plataforma; desconto é total do item. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `order_id` | `bigint` | Não | ID de pedido; contar distintamente para medir pedidos. |
| `product_id` | `bigint` | Não | ID do produto na origem; reúne suas versões dimensionais. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `unit_price` | `numeric(14,2)` | Não | Preço efetivo por unidade, BRL. |
| `discount` | `numeric(14,2)` | Não | Desconto total do item, BRL. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK (((discount >= (0)::numeric) AND (discount <= ((quantity)::numeric * unit_price))))`
- `CHECK ((quantity > 0))`
- `CHECK ((unit_price >= (0)::numeric))`
- `FOREIGN KEY (order_id) REFERENCES orders(id)`
- `FOREIGN KEY (product_id) REFERENCES products(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (order_id, product_id)`
- `CREATE UNIQUE INDEX order_items_pkey ON public.order_items USING btree (id)`
- `CREATE UNIQUE INDEX order_items_order_id_product_id_key ON public.order_items USING btree (order_id, product_id)`

### public.orders

Cabeçalho de pedidos **Grão:** Um pedido. **Origem e transformação:** Plataforma; status determina elegibilidade junto ao pagamento. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `customer_id` | `bigint` | Não | ID do cliente na origem. |
| `status` | `text` | Não | Estado: depende da entidade; domínios descritos nas constraints. |
| `ordered_at` | `timestamp with time zone` | Não | Instante de criação do pedido. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK ((status = ANY (ARRAY['paid'::text, 'pending'::text, 'cancelled'::text])))`
- `FOREIGN KEY (customer_id) REFERENCES customers(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX orders_pkey ON public.orders USING btree (id)`

### public.payments

Tentativas de pagamento **Grão:** Uma tentativa. **Origem e transformação:** Gateway simulado; agrupar confirmados por pedido. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `order_id` | `bigint` | Não | ID de pedido; contar distintamente para medir pedidos. |
| `method` | `text` | Não | Método de pagamento. |
| `status` | `text` | Não | Estado: depende da entidade; domínios descritos nas constraints. |
| `amount` | `numeric(14,2)` | Não | Valor da tentativa de pagamento, BRL. |
| `paid_at` | `timestamp with time zone` | Sim | Instante de confirmação; pode ser nulo se não confirmado. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK ((amount >= (0)::numeric))`
- `CHECK (((status <> 'confirmed'::text) OR (paid_at IS NOT NULL)))`
- `CHECK ((method = ANY (ARRAY['pix'::text, 'credit_card'::text, 'boleto'::text])))`
- `CHECK ((status = ANY (ARRAY['confirmed'::text, 'pending'::text, 'failed'::text])))`
- `FOREIGN KEY (order_id) REFERENCES orders(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX payments_pkey ON public.payments USING btree (id)`

### public.products

Catálogo e parâmetros de reposição **Grão:** Um produto. **Origem e transformação:** Cadastro OLTP; alterações observadas originam SCD2. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `category_id` | `bigint` | Não | ID de categoria da origem. |
| `name` | `text` | Não | Descrição ou nome sintético. |
| `price` | `numeric(14,2)` | Não | Preço de catálogo em BRL; não substitui o preço efetivo do item. |
| `min_stock` | `integer` | Não | Limiar mínimo de unidades em estoque. |
| `created_at` | `timestamp with time zone` | Não | Instante de cadastro em UTC. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK ((updated_at >= created_at))`
- `CHECK ((min_stock >= 0))`
- `CHECK ((price >= (0)::numeric))`
- `FOREIGN KEY (category_id) REFERENCES categories(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX products_pkey ON public.products USING btree (id)`

### public.stock

Posição atual do depósito **Grão:** Um produto. **Origem e transformação:** Gestão de estoque; reconciliada com soma dos movimentos. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Não | Chave de negócio da entidade; em stock é também FK de produto. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `reference_at` | `timestamp with time zone` | Não | Instante até o qual a posição operacional foi apurada. |
| `updated_at` | `timestamp with time zone` | Não | Instante de atualização da origem; trigger em UPDATE. |

**Chaves e restrições:**

- `CHECK ((quantity >= 0))`
- `FOREIGN KEY (id) REFERENCES products(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX stock_pkey ON public.stock USING btree (id)`

## Banco analítico

### metadata.batches

Controle de execuções **Grão:** Um UUID de lote. **Origem e transformação:** Pipeline; contadores e estados transacionais. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `batch_id` | `uuid` | Não | UUID do lote de ingestão/processamento. |
| `mode` | `text` | Não | full, incremental ou fixture. |
| `source` | `text` | Não | Identificador de origem; fixtures são separadas da produção. |
| `status` | `text` | Não | Estado: depende da entidade; domínios descritos nas constraints. |
| `started_at` | `timestamp with time zone` | Não | Início da criação do lote. |
| `finished_at` | `timestamp with time zone` | Sim | Fim da tentativa mais recente. |
| `lower_bound` | `timestamp with time zone` | Sim | Checkpoint inferior exclusivo; NULL na carga full. |
| `upper_bound` | `timestamp with time zone` | Sim | Fronteira de extração superior inclusiva. |
| `extracted_count` | `integer` | Não | Total de ocorrências Raw no lote. |
| `accepted_count` | `integer` | Não | Ocorrências aceitas na Curada. |
| `rejected_count` | `integer` | Não | Ocorrências em quarentena. |
| `duplicate_count` | `integer` | Não | Ocorrências duplicadas exatas descartadas na Curada. |
| `duration_seconds` | `numeric` | Sim | Tempo da última tentativa em segundos. |
| `error` | `text` | Sim | Exceção da execução; NULL se sucesso. |
| `attempts` | `integer` | Não | Quantidade de tentativas do mesmo lote. |

**Chaves e restrições:**

- `CHECK ((mode = ANY (ARRAY['full'::text, 'incremental'::text, 'fixture'::text])))`
- `CHECK ((status = ANY (ARRAY['running'::text, 'extracted'::text, 'success'::text, 'failed'::text])))`
- `PRIMARY KEY (batch_id)`
- `CREATE UNIQUE INDEX batches_pkey ON metadata.batches USING btree (batch_id)`

### metadata.checkpoints

Fronteira incremental confirmada **Grão:** Uma origem. **Origem e transformação:** Pipeline; avança somente com commit da publicação. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `source` | `text` | Não | Identificador de origem; fixtures são separadas da produção. |
| `watermark` | `timestamp with time zone` | Não | Fronteira superior já publicada com sucesso. |
| `batch_id` | `uuid` | Não | UUID do lote de ingestão/processamento. |

**Chaves e restrições:**

- `FOREIGN KEY (batch_id) REFERENCES metadata.batches(batch_id)`
- `PRIMARY KEY (source)`
- `CREATE UNIQUE INDEX checkpoints_pkey ON metadata.checkpoints USING btree (source)`

### metadata.stage_metrics

Contagens e durações por etapa **Grão:** Um lote e etapa. **Origem e transformação:** Pipeline; upsert da última tentativa concluída. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `batch_id` | `uuid` | Não | UUID do lote de ingestão/processamento. |
| `stage` | `text` | Não | Etapa ingestion, curated, dw ou marts. |
| `rows_count` | `integer` | Não | Quantidade da etapa. |
| `elapsed_seconds` | `numeric` | Não | Duração da etapa em segundos. |

**Chaves e restrições:**

- `FOREIGN KEY (batch_id) REFERENCES metadata.batches(batch_id)`
- `PRIMARY KEY (batch_id, stage)`
- `CREATE UNIQUE INDEX stage_metrics_pkey ON metadata.stage_metrics USING btree (batch_id, stage)`

### raw.records

Evidências de ingestão **Grão:** Uma ocorrência por lote/entidade/ordinal. **Origem e transformação:** row_to_json da origem ou fixture; conteúdo sem regra de negócio. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |
| `batch_id` | `uuid` | Não | UUID do lote de ingestão/processamento. |
| `source` | `text` | Não | Identificador de origem; fixtures são separadas da produção. |
| `entity` | `text` | Não | Tabela/entidade de origem. |
| `ordinal` | `integer` | Não | Posição da ocorrência na entidade/lote; preserva duplicatas de entrada. |
| `source_id` | `text` | Sim | Chave original do registro. |
| `extracted_at` | `timestamp with time zone` | Não | Instante da extração consistente. |
| `ingested_at` | `timestamp with time zone` | Não | Instante de gravação Raw. |
| `payload` | `jsonb` | Não | Objeto JSONB original (Raw) ou normalizado (Curada). |

**Chaves e restrições:**

- `FOREIGN KEY (batch_id) REFERENCES metadata.batches(batch_id)`
- `PRIMARY KEY (raw_id)`
- `UNIQUE (batch_id, entity, ordinal)`
- `CREATE UNIQUE INDEX records_pkey ON raw.records USING btree (raw_id)`
- `CREATE UNIQUE INDEX records_batch_id_entity_ordinal_key ON raw.records USING btree (batch_id, entity, ordinal)`

### curated.categories

Cadastro de categorias **Grão:** Uma categoria. **Origem e transformação:** View tipada de curated.records, entidade categories; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `name` | `text` | Derivada¹ | Descrição ou nome sintético. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.customers

Cadastro de clientes sintéticos **Grão:** Um cliente. **Origem e transformação:** View tipada de curated.records, entidade customers; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `name` | `text` | Derivada¹ | Descrição ou nome sintético. |
| `email` | `text` | Derivada¹ | Email sintético example.test; não disponibilizado no DW. |
| `city` | `text` | Derivada¹ | Cidade sintética. |
| `state` | `text` | Derivada¹ | Sigla da UF. |
| `created_at` | `timestamp with time zone` | Derivada¹ | Instante de cadastro em UTC. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.inventory_movements

Entradas e saídas físicas **Grão:** Um movimento. **Origem e transformação:** View tipada de curated.records, entidade inventory_movements; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `order_item_id` | `bigint` | Derivada¹ | ID do item; em movimento pode ser nulo. |
| `kind` | `text` | Derivada¹ | in para entrada, out para saída. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `occurred_at` | `timestamp with time zone` | Derivada¹ | Instante do movimento físico. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.order_items

Itens, preços e descontos **Grão:** Um item de pedido. **Origem e transformação:** View tipada de curated.records, entidade order_items; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `order_id` | `bigint` | Derivada¹ | ID de pedido; contar distintamente para medir pedidos. |
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `unit_price` | `numeric(14,2)` | Derivada¹ | Preço efetivo por unidade, BRL. |
| `discount` | `numeric(14,2)` | Derivada¹ | Desconto total do item, BRL. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.orders

Cabeçalho de pedidos **Grão:** Um pedido. **Origem e transformação:** View tipada de curated.records, entidade orders; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `customer_id` | `bigint` | Derivada¹ | ID do cliente na origem. |
| `status` | `text` | Derivada¹ | Estado: depende da entidade; domínios descritos nas constraints. |
| `ordered_at` | `timestamp with time zone` | Derivada¹ | Instante de criação do pedido. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.payments

Tentativas de pagamento **Grão:** Uma tentativa. **Origem e transformação:** View tipada de curated.records, entidade payments; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `order_id` | `bigint` | Derivada¹ | ID de pedido; contar distintamente para medir pedidos. |
| `method` | `text` | Derivada¹ | Método de pagamento. |
| `status` | `text` | Derivada¹ | Estado: depende da entidade; domínios descritos nas constraints. |
| `amount` | `numeric(14,2)` | Derivada¹ | Valor da tentativa de pagamento, BRL. |
| `paid_at` | `timestamp with time zone` | Derivada¹ | Instante de confirmação; pode ser nulo se não confirmado. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.product_versions

Versões observadas de produto **Grão:** Um produto e timestamp. **Origem e transformação:** Raw aceita; conserva alterações para SCD2. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Não | ID do produto na origem; reúne suas versões dimensionais. |
| `valid_from` | `timestamp with time zone` | Não | Início inclusivo da vigência. |
| `payload` | `jsonb` | Não | Objeto JSONB original (Raw) ou normalizado (Curada). |
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

- `FOREIGN KEY (raw_id) REFERENCES raw.records(raw_id)`
- `PRIMARY KEY (product_id, valid_from)`
- `CREATE UNIQUE INDEX product_versions_pkey ON curated.product_versions USING btree (product_id, valid_from)`

### curated.products

Catálogo e parâmetros de reposição **Grão:** Um produto. **Origem e transformação:** View tipada de curated.records, entidade products; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `category_id` | `bigint` | Derivada¹ | ID de categoria da origem. |
| `name` | `text` | Derivada¹ | Descrição ou nome sintético. |
| `price` | `numeric(14,2)` | Derivada¹ | Preço de catálogo em BRL; não substitui o preço efetivo do item. |
| `min_stock` | `integer` | Derivada¹ | Limiar mínimo de unidades em estoque. |
| `created_at` | `timestamp with time zone` | Derivada¹ | Instante de cadastro em UTC. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### curated.quarantine

Rejeições e causas **Grão:** Uma ocorrência Raw rejeitada. **Origem e transformação:** Raw; validação de campo, referência ou negócio. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |
| `batch_id` | `uuid` | Não | UUID do lote de ingestão/processamento. |
| `entity` | `text` | Não | Tabela/entidade de origem. |
| `payload` | `jsonb` | Não | Objeto JSONB original (Raw) ou normalizado (Curada). |
| `reason` | `text` | Não | Motivo explícito da rejeição. |
| `rejected_at` | `timestamp with time zone` | Não | Instante do registro da rejeição. |

**Chaves e restrições:**

- `FOREIGN KEY (batch_id) REFERENCES metadata.batches(batch_id)`
- `FOREIGN KEY (raw_id) REFERENCES raw.records(raw_id)`
- `PRIMARY KEY (raw_id)`
- `CREATE UNIQUE INDEX quarantine_pkey ON curated.quarantine USING btree (raw_id)`

### curated.records

Estado corrente normalizado **Grão:** Uma entidade e ID. **Origem e transformação:** Raw; contrato, deduplicação, atualização mais recente e FK lógica. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `entity` | `text` | Não | Tabela/entidade de origem. |
| `source_id` | `bigint` | Não | Chave original do registro. |
| `payload` | `jsonb` | Não | Objeto JSONB original (Raw) ou normalizado (Curada). |
| `source_updated_at` | `timestamp with time zone` | Não | Atualização normalizada usada no upsert corrente. |
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

- `FOREIGN KEY (raw_id) REFERENCES raw.records(raw_id)`
- `PRIMARY KEY (entity, source_id)`
- `CREATE UNIQUE INDEX records_pkey ON curated.records USING btree (entity, source_id)`

### curated.stock

Posição atual do depósito **Grão:** Um produto. **Origem e transformação:** View tipada de curated.records, entidade stock; campos normalizados pelo contrato Python.. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `id` | `bigint` | Derivada¹ | Chave de negócio da entidade; em stock é também FK de produto. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `reference_at` | `timestamp with time zone` | Derivada¹ | Instante até o qual a posição operacional foi apurada. |
| `updated_at` | `timestamp with time zone` | Derivada¹ | Instante de atualização da origem; trigger em UPDATE. |
| `raw_id` | `bigint` | Derivada¹ | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### dw.dim_category

Contexto de categoria **Grão:** Uma categoria. **Origem e transformação:** curated.categories; Type 1. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `category_key` | `bigint` | Não | Chave substituta de categoria. |
| `category_id` | `bigint` | Não | ID de categoria da origem. |
| `name` | `text` | Não | Descrição ou nome sintético. |

**Chaves e restrições:**

- `PRIMARY KEY (category_key)`
- `UNIQUE (category_id)`
- `CREATE UNIQUE INDEX dim_category_pkey ON dw.dim_category USING btree (category_key)`
- `CREATE UNIQUE INDEX dim_category_category_id_key ON dw.dim_category USING btree (category_id)`

### dw.dim_customer

Contexto de cliente **Grão:** Um cliente. **Origem e transformação:** curated.customers; Type 1, sem email. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `customer_key` | `bigint` | Não | Chave substituta da dimensão cliente. |
| `customer_id` | `bigint` | Não | ID do cliente na origem. |
| `name` | `text` | Não | Descrição ou nome sintético. |
| `city` | `text` | Não | Cidade sintética. |
| `state` | `character(2)` | Não | Sigla da UF. |

**Chaves e restrições:**

- `PRIMARY KEY (customer_key)`
- `UNIQUE (customer_id)`
- `CREATE UNIQUE INDEX dim_customer_pkey ON dw.dim_customer USING btree (customer_key)`
- `CREATE UNIQUE INDEX dim_customer_customer_id_key ON dw.dim_customer USING btree (customer_id)`

### dw.dim_date

Calendário UTC **Grão:** Um dia. **Origem e transformação:** Datas da Curada; chave YYYYMMDD. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `date_key` | `integer` | Não | Chave determinística YYYYMMDD, FK do calendário nas fatos. |
| `full_date` | `date` | Não | Dia civil em UTC. |
| `year` | `integer` | Não | Ano. |
| `month` | `integer` | Não | Mês numérico na dimensão; início do mês na view mensal. |
| `day` | `integer` | Não | Dia do mês. |
| `quarter` | `integer` | Não | Trimestre de 1 a 4. |

**Chaves e restrições:**

- `PRIMARY KEY (date_key)`
- `UNIQUE (full_date)`
- `CREATE UNIQUE INDEX dim_date_pkey ON dw.dim_date USING btree (date_key)`
- `CREATE UNIQUE INDEX dim_date_full_date_key ON dw.dim_date USING btree (full_date)`

### dw.dim_payment_method

Contexto do pagamento **Grão:** Um método consolidado. **Origem e transformação:** Lista pix, credit_card, boleto, mixed, unconfirmed. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `payment_method_key` | `bigint` | Não | Chave substituta do método consolidado. |
| `method` | `text` | Não | Método de pagamento. |

**Chaves e restrições:**

- `PRIMARY KEY (payment_method_key)`
- `UNIQUE (method)`
- `CREATE UNIQUE INDEX dim_payment_method_pkey ON dw.dim_payment_method USING btree (payment_method_key)`
- `CREATE UNIQUE INDEX dim_payment_method_method_key ON dw.dim_payment_method USING btree (method)`

### dw.dim_product

Histórico descritivo de produto **Grão:** Uma versão de produto. **Origem e transformação:** curated.product_versions; SCD2 com intervalos semiabertos. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_key` | `bigint` | Não | Chave substituta de uma versão do produto. |
| `product_id` | `bigint` | Não | ID do produto na origem; reúne suas versões dimensionais. |
| `name` | `text` | Não | Descrição ou nome sintético. |
| `category_id` | `bigint` | Não | ID de categoria da origem. |
| `category_name` | `text` | Não | Nome da categoria. |
| `price` | `numeric(14,2)` | Não | Preço de catálogo em BRL; não substitui o preço efetivo do item. |
| `min_stock` | `integer` | Não | Limiar mínimo de unidades em estoque. |
| `valid_from` | `timestamp with time zone` | Não | Início inclusivo da vigência. |
| `valid_to` | `timestamp with time zone` | Não | Fim exclusivo da vigência; infinity na versão atual. |
| `is_current` | `boolean` | Não | Indica versão atual do produto. |

**Chaves e restrições:**

- `CHECK ((valid_to > valid_from))`
- `PRIMARY KEY (product_key)`
- `UNIQUE (product_id, valid_from)`
- `CREATE UNIQUE INDEX dim_product_pkey ON dw.dim_product USING btree (product_key)`
- `CREATE UNIQUE INDEX dim_product_product_id_valid_from_key ON dw.dim_product USING btree (product_id, valid_from)`
- `CREATE UNIQUE INDEX product_current ON dw.dim_product USING btree (product_id) WHERE is_current`

### dw.fact_inventory_movement

Medições de movimentação **Grão:** Um movimento. **Origem e transformação:** Curada; quantidade com sinal e dimensões pelo evento. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `movement_id` | `bigint` | Não | ID do movimento na origem. |
| `date_key` | `integer` | Não | Chave determinística YYYYMMDD, FK do calendário nas fatos. |
| `product_key` | `bigint` | Não | Chave substituta de uma versão do produto. |
| `category_key` | `bigint` | Não | Chave substituta de categoria. |
| `order_item_id` | `bigint` | Sim | ID do item; em movimento pode ser nulo. |
| `kind` | `text` | Não | in para entrada, out para saída. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `signed_quantity` | `integer` | Não | Quantidade positiva na entrada e negativa na saída. |
| `occurred_at` | `timestamp with time zone` | Não | Instante do movimento físico. |
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

- `CHECK ((quantity > 0))`
- `FOREIGN KEY (category_key) REFERENCES dw.dim_category(category_key)`
- `FOREIGN KEY (date_key) REFERENCES dw.dim_date(date_key)`
- `FOREIGN KEY (product_key) REFERENCES dw.dim_product(product_key)`
- `FOREIGN KEY (raw_id) REFERENCES raw.records(raw_id)`
- `PRIMARY KEY (movement_id)`
- `CREATE UNIQUE INDEX fact_inventory_movement_pkey ON dw.fact_inventory_movement USING btree (movement_id)`

### dw.fact_inventory_snapshot

Posição diária reconstruída **Grão:** Um produto e dia. **Origem e transformação:** Soma acumulada dos movimentos; versão de produto no fechamento. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Não | ID do produto na origem; reúne suas versões dimensionais. |
| `date_key` | `integer` | Não | Chave determinística YYYYMMDD, FK do calendário nas fatos. |
| `product_key` | `bigint` | Não | Chave substituta de uma versão do produto. |
| `category_key` | `bigint` | Não | Chave substituta de categoria. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `min_stock` | `integer` | Não | Limiar mínimo de unidades em estoque. |

**Chaves e restrições:**

- `CHECK ((quantity >= 0))`
- `FOREIGN KEY (category_key) REFERENCES dw.dim_category(category_key)`
- `FOREIGN KEY (date_key) REFERENCES dw.dim_date(date_key)`
- `FOREIGN KEY (product_key) REFERENCES dw.dim_product(product_key)`
- `PRIMARY KEY (product_id, date_key)`
- `CREATE UNIQUE INDEX fact_inventory_snapshot_pkey ON dw.fact_inventory_snapshot USING btree (product_id, date_key)`

### dw.fact_sales

Medições de vendas **Grão:** Um item de pedido. **Origem e transformação:** Itens + pedidos + pagamentos agrupados; dimensões pelo evento. Tipo: BASE TABLE.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `order_item_id` | `bigint` | Não | ID do item; em movimento pode ser nulo. |
| `order_id` | `bigint` | Não | ID de pedido; contar distintamente para medir pedidos. |
| `date_key` | `integer` | Não | Chave determinística YYYYMMDD, FK do calendário nas fatos. |
| `customer_key` | `bigint` | Não | Chave substituta da dimensão cliente. |
| `product_key` | `bigint` | Não | Chave substituta de uma versão do produto. |
| `category_key` | `bigint` | Não | Chave substituta de categoria. |
| `payment_method_key` | `bigint` | Não | Chave substituta do método consolidado. |
| `quantity` | `integer` | Não | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `gross_amount` | `numeric(16,2)` | Não | Quantidade vezes preço unitário do item, BRL. |
| `discount_amount` | `numeric(16,2)` | Não | Desconto total do item, BRL. |
| `net_amount` | `numeric(16,2)` | Não | Bruto menos desconto, BRL. |
| `eligible` | `boolean` | Não | Pedido pago e total líquido coberto por pagamentos confirmados. |
| `ordered_at` | `timestamp with time zone` | Não | Instante de criação do pedido. |
| `raw_id` | `bigint` | Não | FK de linhagem para a ocorrência Raw. |

**Chaves e restrições:**

- `CHECK ((net_amount = (gross_amount - discount_amount)))`
- `CHECK ((quantity > 0))`
- `FOREIGN KEY (category_key) REFERENCES dw.dim_category(category_key)`
- `FOREIGN KEY (customer_key) REFERENCES dw.dim_customer(customer_key)`
- `FOREIGN KEY (date_key) REFERENCES dw.dim_date(date_key)`
- `FOREIGN KEY (payment_method_key) REFERENCES dw.dim_payment_method(payment_method_key)`
- `FOREIGN KEY (product_key) REFERENCES dw.dim_product(product_key)`
- `FOREIGN KEY (raw_id) REFERENCES raw.records(raw_id)`
- `PRIMARY KEY (order_item_id)`
- `CREATE UNIQUE INDEX fact_sales_pkey ON dw.fact_sales USING btree (order_item_id)`

### mart_sales.by_category

Resultado por categoria **Grão:** Uma categoria. **Origem e transformação:** sales; somas e pedidos distintos. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `category_id` | `bigint` | Derivada¹ | ID de categoria da origem. |
| `category_name` | `text` | Derivada¹ | Nome da categoria. |
| `gross_revenue` | `numeric` | Derivada¹ | Soma de valores brutos elegíveis. |
| `net_revenue` | `numeric` | Derivada¹ | Soma de valores líquidos elegíveis. |
| `units` | `bigint` | Derivada¹ | Soma das unidades vendidas. |
| `orders` | `bigint` | Derivada¹ | Quantidade de pedidos distintos no grupo. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_sales.by_customer

Volume por cliente **Grão:** Um cliente. **Origem e transformação:** sales; somas e pedidos distintos. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `customer_id` | `bigint` | Derivada¹ | ID do cliente na origem. |
| `customer_name` | `text` | Derivada¹ | Nome sintético do cliente. |
| `orders` | `bigint` | Derivada¹ | Quantidade de pedidos distintos no grupo. |
| `units` | `bigint` | Derivada¹ | Soma das unidades vendidas. |
| `net_revenue` | `numeric` | Derivada¹ | Soma de valores líquidos elegíveis. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_sales.by_payment_method

Distribuição de pagamento **Grão:** Um método. **Origem e transformação:** sales; grupos mistos não são rateados. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `payment_method` | `text` | Derivada¹ | Método consolidado; mixed para múltiplos métodos confirmados. |
| `orders` | `bigint` | Derivada¹ | Quantidade de pedidos distintos no grupo. |
| `net_revenue` | `numeric` | Derivada¹ | Soma de valores líquidos elegíveis. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_sales.by_product

Ranking de produtos **Grão:** Um ID de produto. **Origem e transformação:** sales; agrega todas as versões SCD2. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `units` | `bigint` | Derivada¹ | Soma das unidades vendidas. |
| `net_revenue` | `numeric` | Derivada¹ | Soma de valores líquidos elegíveis. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_sales.monthly

Indicadores mensais **Grão:** Um mês. **Origem e transformação:** sales; somas, count distinct e razão de ticket. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `month` | `date` | Derivada¹ | Mês numérico na dimensão; início do mês na view mensal. |
| `gross_revenue` | `numeric` | Derivada¹ | Soma de valores brutos elegíveis. |
| `discounts` | `numeric` | Derivada¹ | Soma de descontos elegíveis. |
| `net_revenue` | `numeric` | Derivada¹ | Soma de valores líquidos elegíveis. |
| `orders` | `bigint` | Derivada¹ | Quantidade de pedidos distintos no grupo. |
| `units` | `bigint` | Derivada¹ | Soma das unidades vendidas. |
| `average_ticket` | `numeric` | Derivada¹ | Receita líquida dividida por pedidos distintos. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_sales.sales

Detalhe comercial elegível **Grão:** Um item elegível. **Origem e transformação:** fact_sales e dimensões; filtro eligible. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `order_item_id` | `bigint` | Derivada¹ | ID do item; em movimento pode ser nulo. |
| `order_id` | `bigint` | Derivada¹ | ID de pedido; contar distintamente para medir pedidos. |
| `sale_date` | `date` | Derivada¹ | Dia UTC do pedido. |
| `year` | `integer` | Derivada¹ | Ano. |
| `month` | `integer` | Derivada¹ | Mês numérico na dimensão; início do mês na view mensal. |
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `product_name` | `text` | Derivada¹ | Nome descritivo do produto. |
| `category_id` | `bigint` | Derivada¹ | ID de categoria da origem. |
| `category_name` | `text` | Derivada¹ | Nome da categoria. |
| `customer_id` | `bigint` | Derivada¹ | ID do cliente na origem. |
| `customer_name` | `text` | Derivada¹ | Nome sintético do cliente. |
| `city` | `text` | Derivada¹ | Cidade sintética. |
| `state` | `character(2)` | Derivada¹ | Sigla da UF. |
| `payment_method` | `text` | Derivada¹ | Método consolidado; mixed para múltiplos métodos confirmados. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `gross_amount` | `numeric(16,2)` | Derivada¹ | Quantidade vezes preço unitário do item, BRL. |
| `discount_amount` | `numeric(16,2)` | Derivada¹ | Desconto total do item, BRL. |
| `net_amount` | `numeric(16,2)` | Derivada¹ | Bruto menos desconto, BRL. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_inventory.current_stock

Posição e reposição **Grão:** Um produto na última data global. **Origem e transformação:** Histórico e movimentos; janela até 30 dias para giro/cobertura. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `product_name` | `text` | Derivada¹ | Nome descritivo do produto. |
| `category_name` | `text` | Derivada¹ | Nome da categoria. |
| `reference_date` | `date` | Derivada¹ | Data do fechamento do snapshot. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `min_stock` | `integer` | Derivada¹ | Limiar mínimo de unidades em estoque. |
| `is_critical` | `boolean` | Derivada¹ | Saldo abaixo do mínimo. |
| `is_out_of_stock` | `boolean` | Derivada¹ | Saldo igual a zero. |
| `outbound_30d` | `numeric` | Derivada¹ | Saídas até 30 dias encerrados na data de referência. |
| `average_stock_30d` | `numeric` | Derivada¹ | Média dos saldos diários observados na janela. |
| `observed_days` | `bigint` | Derivada¹ | Número de dias observados, até 30. |
| `turnover_30d` | `numeric` | Derivada¹ | Saídas da janela / saldo médio; NULL se denominador zero. |
| `coverage_days` | `numeric` | Derivada¹ | Saldo / demanda média diária; NULL sem demanda. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_inventory.history

Histórico diário **Grão:** Um produto e dia. **Origem e transformação:** Snapshot + dimensões; saldo semi-aditivo. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `product_name` | `text` | Derivada¹ | Nome descritivo do produto. |
| `category_name` | `text` | Derivada¹ | Nome da categoria. |
| `reference_date` | `date` | Derivada¹ | Data do fechamento do snapshot. |
| `quantity` | `integer` | Derivada¹ | Unidades; em snapshot/posição representa saldo, em fato de evento representa fluxo. |
| `min_stock` | `integer` | Derivada¹ | Limiar mínimo de unidades em estoque. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

### mart_inventory.movements

Fluxos diários **Grão:** Um produto e dia com movimento. **Origem e transformação:** Movimentos + dimensões; somas por sinal. Tipo: VIEW.

| Campo | Tipo | Nulo | Significado |
|---|---|---|---|
| `product_id` | `bigint` | Derivada¹ | ID do produto na origem; reúne suas versões dimensionais. |
| `movement_date` | `date` | Derivada¹ | Dia UTC do movimento. |
| `inbound_units` | `bigint` | Derivada¹ | Unidades de entrada no grupo. |
| `outbound_units` | `bigint` | Derivada¹ | Unidades de saída no grupo. |
| `net_units` | `bigint` | Derivada¹ | Entradas menos saídas. |

**Chaves e restrições:**

Sem constraint própria (view); chave lógica conforme grão, herdada das tabelas de origem.

¹ Views não declaram NOT NULL no catálogo. A nulabilidade efetiva depende das tabelas de base, joins e divisões protegidas com NULLIF. Campos de data e moeda da Curada são convertidos por casts SQL após validação Python.

