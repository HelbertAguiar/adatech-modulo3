# Data Warehouse dimensional

O [modelo dimensional](diagrams/dimensional-model.mmd) contém cinco dimensões conformadas e três fatos. As chaves de cliente, produto, categoria e método são substitutas (`bigint identity`); data usa chave determinística `YYYYMMDD`. IDs operacionais permanecem como chaves de negócio e permitem reconciliação.

| Dimensão | Conteúdo | Histórico |
|---|---|---|
| `dim_date` | Data civil UTC, ano, mês, dia, trimestre | Calendário imutável |
| `dim_customer` | ID, nome sintético, cidade e UF; sem e-mail | Type 1, substitui descrições atuais |
| `dim_category` | ID e nome | Type 1 |
| `dim_product` | ID, nome, preço de catálogo, mínimo, categoria e nome da categoria | Type 2, intervalo `[valid_from, valid_to)` |
| `dim_payment_method` | pix, credit_card, boleto, mixed, unconfirmed | Membros estáveis |

## Fatos e granularidades

| Fato / processo | Grão e chave | Dimensões | Medidas e agregação | Atualização |
|---|---|---|---|---|
| `fact_sales` / venda | Uma linha por item de pedido; `order_item_id` PK; `order_id` degenerada | Data do pedido, cliente, produto histórico, categoria, método consolidado | Quantidade, bruto, desconto total do item e líquido são aditivos; pedidos são `count(distinct order_id)`; ticket é razão recalculada | Rebuild transacional da Curada; mantém itens inelegíveis com flag, Gold filtra elegíveis |
| `fact_inventory_movement` / movimentação | Uma linha por movimento; `movement_id` PK | Data, produto histórico e categoria | Quantidade positiva, quantidade com sinal; somar entradas ou saídas por tipo; saldo = soma com sinal | Rebuild transacional, preservando os eventos armazenados na Curada |
| `fact_inventory_snapshot` / posição diária | Uma linha por produto e dia; PK `(product_id,date_key)` | Data de fechamento, produto válido no fechamento e categoria | Saldo e estoque mínimo; semi-aditivos: somáveis entre produtos no mesmo dia, nunca como saldo através de dias | Reconstituição diária desde a abertura até `stock.reference_at` |

O preço efetivo de venda é `order_items.unit_price`, não o preço atual do catálogo. Não há soma de preços unitários nem média simples de tickets mensais. Estoque mínimo é um limiar, não movimentação. Giro e cobertura são razões recalculadas a partir das medidas básicas.

## SCD Type 2

Cada alteração observada de nome, preço, categoria ou estoque mínimo cria uma versão de produto. A validade começa no `updated_at` da origem; a versão anterior termina exatamente nesse instante. A versão atual termina em `infinity`. A primeira carga sintética define criação e atualização dos produtos no início da janela, antes de todos os eventos.

Exemplo: produto 1 começa com preço 100 e chave substituta 1. Uma alteração em `2026-11-27T12:00:00Z` cria chave 501 com preço 101. Uma venda às 11h59 referencia a chave 1; às 12h00 referencia a chave 501. Atualizar somente `updated_at`, sem alterar atributos, não cria outra versão. As chaves existentes são preservadas em reexecuções.

O carregamento associa vendas pela hora do pedido e movimentos pela hora do evento. Snapshot usa o estado imediatamente anterior à meia-noite seguinte. Se uma alteração ocorre exatamente à meia-noite, o fechamento do dia anterior ainda usa a versão anterior. Não se usa simplesmente `is_current` para fatos históricos.

As fatos são reconstruídas para poder associar versões recebidas tardiamente. Contagens de itens e movimentos são comparadas com a Curada, impedindo publicação silenciosa de fatos sem dimensão. A transação falha se houver saldo negativo, estoque divergente ou movimento posterior à posição declarada.

## Limites históricos

A origem fornece estado atual, não CDC. Alterações nunca observadas não podem ser recuperadas. Para carregar uma origem real cujos produtos foram alterados antes da primeira extração, fornecer versões históricas ou uma regra explícita de versão desconhecida; o pipeline rejeita associação temporal sem cobertura. Categorias e clientes Type 1 não preservam histórico descritivo. A categoria atribuída a cada venda vem da versão do produto na época do evento.

A posição do último dia pode ser provisória quando a extração acontece antes do fechamento. Os dias anteriores representam fechamentos reconstruídos; a referência mais recente representa o último estado operacional conhecido.
