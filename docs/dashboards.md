# Metabase — provisionamento e roteiro reproduzível

O serviço fica em [http://localhost:3000](http://localhost:3000). A base de configuração é PostgreSQL persistente, portanto contas, perguntas e dashboards sobrevivem à recriação do container. O projeto fornece todas as consultas SQL; não exige cadastro em serviço externo.

## Provisionamento automático

Depois da carga full, execute:

```bash
docker compose run --rm etl python scripts/provision_metabase.py
```

O script usa a API da versão fixada 0.51.6, espera a saúde do serviço, cria a conta local definida em `METABASE_ADMIN_EMAIL` e `METABASE_ADMIN_PASSWORD`, conecta o DW usando `BI_USER`/`BI_PASSWORD` e cria a coleção NovaCommerce. A senha é lida do ambiente e não é registrada nos logs. Se o Metabase já foi configurado manualmente, informe as credenciais da conta existente; não haverá reset de senha.

São criados os dashboards Comercial (6 cartões) e Estoque (5 cartões). Todos os cartões são executados pela API e o script falha caso alguma consulta não complete. A saída contém os caminhos dos dashboards; os IDs podem variar entre instalações. A execução repetida reutiliza nomes na mesma coleção, preserva cartões existentes e adiciona somente os ausentes. Para aplicar alterações de SQL a cartões editados manualmente, edite a pergunta existente no Metabase; o provisionador não sobrescreve personalizações.

O procedimento abaixo é uma alternativa manual e também documenta como cada gráfico foi configurado.

## Conectar ao Data Warehouse

1. Inicie os serviços e execute a carga full descrita no [README](../README.md).
2. Abra o Metabase, escolha português e crie uma conta administradora local (email fictício é suficiente). Guarde a senha fora do repositório. Dispense compartilhamento de telemetria se preferir.
3. Adicione um banco PostgreSQL chamado **NovaCommerce — Data Marts**. Host: `warehouse`; porta: `5432`; banco: valor de `DW_DB` (padrão `novacommerce_dw`); usuário: valor de `BI_USER` (padrão `nova_bi`); senha: `BI_PASSWORD` do arquivo local `.env`. SSL desabilitado somente nesta rede local.
4. Não use `localhost` como host do banco: a conexão parte de outro container. Não use o usuário administrativo do DW no Metabase.
5. Após sincronização, confirme a disponibilidade de `mart_sales` e `mart_inventory`. O papel de BI não possui acesso a Raw e Curada.
6. Em **Nova → Consulta SQL**, escolha o banco, cole a consulta indicada abaixo e execute. Configure BRL para valores monetários, duas casas para ticket/giro/cobertura e datas em UTC.
7. Salve cada pergunta em uma coleção **NovaCommerce**, crie os dois dashboards e adicione os cartões. As consultas são independentes de filtros opcionais e funcionam como publicadas.

## Dashboard Comercial

| Cartão | SQL | Visualização e configuração |
|---|---|---|
| Faturamento mensal | [monthly.sql](../queries/sales/monthly.sql) | Barras: eixo X `month`, Y `net_revenue`; opcional série `gross_revenue` |
| Ticket médio | [kpis.sql](../queries/sales/kpis.sql) | Número: coluna `ticket_medio`, BRL |
| Quantidade de pedidos | [kpis.sql](../queries/sales/kpis.sql) | Número: coluna `pedidos` |
| Ranking de produtos | [top_products.sql](../queries/sales/top_products.sql) | Barras horizontais: `product_id`, `units` |
| Vendas por categoria | [categories.sql](../queries/sales/categories.sql) | Barras: `category_name`, `net_revenue` |
| Evolução temporal | [daily.sql](../queries/sales/daily.sql) | Linha: `sale_date`, `net_revenue` |
| Clientes de maior volume (opcional) | [top_customers.sql](../queries/sales/top_customers.sql) | Tabela ordenada por `net_revenue` |
| Distribuição de pagamento (opcional) | [payment_methods.sql](../queries/sales/payment_methods.sql) | Barras ou pizza: `payment_method`, `net_revenue` |

Layout sugerido: KPIs no topo, receita mensal e série diária na segunda linha, rankings/categorias abaixo. Se a opção Número não permitir escolher a coluna, utilize a consulta de uma coluna abaixo:

```sql
SELECT sum(net_amount)/NULLIF(count(DISTINCT order_id),0) AS ticket_medio FROM mart_sales.sales;
```

```sql
SELECT count(DISTINCT order_id) AS pedidos FROM mart_sales.sales;
```

## Dashboard de Estoque

| Cartão | SQL | Visualização e configuração |
|---|---|---|
| Produtos críticos | [critical.sql](../queries/inventory/critical.sql) | Tabela: produto, quantidade e mínimo |
| Sem estoque | [out_of_stock.sql](../queries/inventory/out_of_stock.sql) | Tabela de produtos; opcional número com `count(*)` |
| Evolução de posição | [history.sql](../queries/inventory/history.sql) | Linha: `reference_date`, `quantity`; exemplo produto 1 |
| Entradas e saídas | [movements.sql](../queries/inventory/movements.sql) | Duas séries: `movement_date`, `inbound_units` e `outbound_units` |
| Cobertura estimada | [coverage.sql](../queries/inventory/coverage.sql) | Tabela ordenada por cobertura; exibir giro e dias observados |

Datas refletem o período sintético; evite filtro padrão “últimos 30 dias de hoje”, que esconderia a carga de 2025. A cobertura usa os últimos 30 dias da posição de referência. Não somar saldos ao longo do tempo. Para adicionar filtro de produto no Metabase, substituir a chave fixa do histórico por `{{product_id}}`, variável numérica obrigatória com padrão 1.

## Conferência

Compare os KPIs com a saída SQL do README. Execute `demo-increment` e `run --mode incremental`, atualize o dashboard e confirme o pedido adicional. Um cartão vazio de rupturas é resultado possível, não falha; o conjunto de produtos críticos pode variar conforme seed. O [relatório de validação](validation-report.md) registra a execução do provisionamento, das consultas e a conferência dos dashboards.
