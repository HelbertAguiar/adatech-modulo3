# Data Marts e regras dos indicadores

As views são definidas em [Comercial](../database/warehouse/mart_sales/01-views.sql) e [Estoque](../database/warehouse/mart_inventory/01-views.sql). Todas derivam das fatos e dimensões do DW; a publicação ocorre ao concluir o ETL (uso recomendado diário). Views não armazenam outra cópia dos dados. A hora de atualização pode ser consultada no último lote `success` em `metadata.batches` pelo operador técnico.

## Comercial — mart_sales

Um pedido é elegível quando `status='paid'`, possui pagamento confirmado e a soma dos valores confirmados cobre o total líquido dos itens. Pedidos pendentes, cancelados e pagos sem confirmação suficiente permanecem na fato, mas não entram nos indicadores Gold. Tentativas falhas/pendentes não entram na soma. A soma de pagamentos é agrupada por pedido antes do join com itens. Valores recebidos a maior não elevam receita.

Desconto é um valor monetário **total do item**, não percentual nem desconto unitário. Líquido = bruto − descontos; neste escopo não representa lucro, resultado contábil nem valor após impostos. Frete, tributos, custos, chargebacks, devoluções e estornos não são modelados. Um cancelamento elimina a elegibilidade comercial; eventual retorno físico precisa de entrada de estoque separada.

| Indicador | Cálculo e estrutura | Consulta |
|---|---|---|
| Bruto | `sum(quantity * unit_price)` dos itens elegíveis | [KPIs](../queries/sales/kpis.sql) |
| Líquido | `sum(gross_amount-discount_amount)` | [KPIs](../queries/sales/kpis.sql) |
| Pedidos | Contagem distinta de pedido elegível | [KPIs](../queries/sales/kpis.sql) |
| Produtos vendidos | Soma de unidades, não número de SKUs distintos | [KPIs](../queries/sales/kpis.sql) |
| Ticket médio | Líquido / pedidos distintos; NULL sem pedidos | [KPIs](../queries/sales/kpis.sql) |
| Receita por categoria | Soma por categoria válida no evento | [Categorias](../queries/sales/categories.sql) |
| Receita por período | Datas dos pedidos em UTC; soma por mês/dia | [Mensal](../queries/sales/monthly.sql), [Diária](../queries/sales/daily.sql) |
| Mais vendidos | Soma de unidades por ID de produto, reunindo versões SCD2 | [Ranking](../queries/sales/top_products.sql) |
| Clientes de maior volume | Soma líquida e unidades por cliente | [Clientes](../queries/sales/top_customers.sql) |
| Distribuição por pagamento | Receita e pedidos pelo método confirmado; `mixed` se houver vários métodos | [Métodos](../queries/sales/payment_methods.sql) |

`mart_sales.sales` conserva o grão item para filtros e novas consultas; as demais views oferecem agregações. Pedidos por categoria não são aditivos entre categorias, pois o mesmo pedido pode conter várias. Nunca somar tickets médios; sempre recalcular a razão. `mixed` atribui toda a receita do pedido ao grupo misto, sem alegar rateio do fluxo de caixa por método. Vendas não confirmadas usam `unconfirmed` no DW e não aparecem no mart.

## Estoque — mart_inventory

| Indicador | Cálculo | Consulta |
|---|---|---|
| Estoque atual | Snapshot de fechamento da data de referência mais recente do conjunto | [Posição](../queries/inventory/current.sql) |
| Abaixo do mínimo | `quantity < min_stock` (igual ao mínimo não é crítico) | [Críticos](../queries/inventory/critical.sql) |
| Sem estoque | `quantity=0` | [Rupturas](../queries/inventory/out_of_stock.sql) |
| Entradas e saídas | Soma de quantidade positiva segregada por `kind` | [Movimentos](../queries/inventory/movements.sql) |
| Maior saída | Soma de unidades de saída por ID de produto | [Ranking](../queries/inventory/top_outbound.sql) |
| Histórico de posição | Soma acumulada dos movimentos incluindo a entrada inicial, diária | [Histórico](../queries/inventory/history.sql) |
| Giro de estoque | Saídas dos últimos 30 dias / média dos saldos diários observados nessa janela | [Giro e cobertura](../queries/inventory/coverage.sql) |
| Cobertura estimada | Saldo atual / (saídas na janela / dias observados) | [Giro e cobertura](../queries/inventory/coverage.sql) |

A janela termina na data dos dados, não em `current_date`, para que a amostra histórica seja analisável. Produtos novos usam menos de 30 dias e expõem `observed_days`. O giro é em unidades por janela, não CMV/estoque a custo e não anualizado. Divisão por zero retorna NULL: ausência de demanda não significa cobertura zero. Cobertura supõe demanda média constante, não inclui lead time e não é previsão probabilística.

Movimentos são eventos aditivos no tempo; snapshots são posições semi-aditivas. Somar snapshots de vários dias contaria repetidamente a mesma mercadoria. A abertura entra como movimento `in`; saídas estão vinculadas a vendas no gerador. A posição operacional é reconciliada com os movimentos antes de publicar. Todos os produtos da amostra têm a mesma data de posição; a view atual considera a última data global, portanto cadastros com posições defasadas não devem ser tratados como atuais.

Os marts reduzem o esforço dos gestores e centralizam regras, mas agregações perdem detalhes. Para análises de item, usar `mart_sales.sales`; para auditoria técnica, usar fatos e Raw com perfil de engenharia. Não conectar relatórios ao OLTP.
