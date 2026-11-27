# Ciclo de vida de um pedido

O [diagrama de ciclo de vida](diagrams/data-lifecycle.mmd) acompanha o pedido pelas camadas. Exemplo didático: pedido 42 do cliente 7, item 101 do produto 3, quantidade 2, preço 50, desconto total 5. O bruto é R$ 100 e o líquido R$ 95.

1. O cliente confirma a compra na plataforma. O sistema cria pedido e item; pagamentos podem registrar uma tentativa falha e uma confirmação de R$ 95.
2. O PostgreSQL operacional verifica PK, FK e valores. O pedido recebe estado `paid`. A expedição registra uma saída de duas unidades e atualiza a posição no mesmo processo transacional (simulado pelo gerador).
3. A coleta obtém uma fronteira temporal consistente e seleciona atualizações desde o checkpoint. O lote recebe UUID, origem `novacommerce_oltp` e hora de extração.
4. Raw recebe cada linha original em JSONB e seu envelope. Tentativas de pagamento continuam sendo registros distintos; nenhuma regra de elegibilidade foi aplicada.
5. O validador verifica campos obrigatórios, tipos, datas com fuso, quantidades, valores e referências. Duplicatas exatas são contabilizadas. Erros seguem para a quarentena com o payload e o motivo.
6. A Curada armazena os dados normalizados e expõe views com tipos SQL. A chave entidade + ID evita duplicar o estado corrente. Produtos preservam versões observadas separadamente.
7. O item é associado à data do pedido, ao cliente, à categoria, ao método consolidado e à versão de produto válida na hora da compra.
8. `fact_sales` recebe **uma** linha para o item 101. A tentativa de pagamento falha não duplica o item. O bruto é 100, desconto 5, líquido 95; a elegibilidade depende da confirmação integral do pedido.
9. As views comerciais incorporam R$ 95 na receita do mês e uma ocorrência do pedido. As views de estoque refletem a saída e o saldo diário reconstruído.
10. Metabase consulta os Data Marts e apresenta a receita mensal e a cobertura estimada de estoque. A publicação só fica visível após commit de todas as etapas.
11. O gestor comercial compara crescimento e ticket; o gestor de estoque identifica necessidade de reposição. Um analista pode seguir `fact_sales.raw_id → raw.records.batch_id → metadata.batches` para explicar o valor.

## Antes e depois do tratamento

Exemplo de fixture de normalização (a extração PostgreSQL já fornece números com tipos coerentes):

```json
{"id":101,"order_id":42,"product_id":3,"quantity":"2","unit_price":"50.0","discount":"5","updated_at":"2025-03-10T10:00:00-03:00"}
```

A Raw conserva o conteúdo. A Curada converte quantidade para inteiro, valores monetários para representação decimal de duas casas e horário para UTC:

```json
{"id":101,"order_id":42,"product_id":3,"quantity":2,"unit_price":"50.00","discount":"5.00","updated_at":"2025-03-10T13:00:00+00:00"}
```

Na view tipada, preços são `numeric(14,2)` e atualização é `timestamptz`. Na fato, `gross_amount=100.00`, `discount_amount=5.00`, `net_amount=95.00`. No mart mensal, esses valores são somados aos demais itens elegíveis. Se a quantidade fosse −2, o registro iria para quarentena, sem “corrigir” silenciosamente o significado da venda.

## Falha e recuperação

Se o processo falhar após Raw, o lote fica `failed`, com erro, duração e conteúdo durável. Executar `run --batch-id UUID` reaproveita a extração; não insere o mesmo lote novamente. Se já estiver `success`, a chamada é um no-op. Para aplicar novas regras a dados já publicados, criar uma nova execução full; para registros malformados, fornecer um novo lote corrigido e preservar o lote rejeitado para auditoria. O checkpoint de produção nunca é avançado por fixtures.
