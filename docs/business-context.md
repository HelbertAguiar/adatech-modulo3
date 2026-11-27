# Contexto de negócio — NovaCommerce

A NovaCommerce é uma empresa fictícia de comércio eletrônico, com catálogo de 500 produtos em dez categorias. Clientes realizam pedidos, o sistema de pagamentos registra tentativas e confirmações, e operadores recebem e expedem mercadorias. Todos os nomes e transações deste projeto são sintéticos.

O cadastro, os pedidos, os pagamentos e o estoque estão em um sistema transacional. Seus registros atendem à operação cotidiana, mas consultar diretamente milhares de itens e tentativas de pagamento torna relatórios sujeitos a duplicidade de receita e disputa de recursos com o checkout. O cadastro atual também não explica como era um produto no momento de uma venda antiga.

| Problema | Necessidade analítica | Decisão apoiada |
|---|---|---|
| Receita fragmentada e pagamentos com tentativas | Receita confirmada por mês, categoria e cliente | Planejar metas e campanhas |
| Falta de visibilidade de consumo | Ranking de unidades e série diária/mensal | Ajustar mix de produtos |
| Ticket médio inconsistente entre relatórios | Receita líquida / pedidos distintos elegíveis | Avaliar promoções |
| Rupturas e excesso de mercadorias | Saldo, mínimo, giro e cobertura | Priorizar reposição |
| Ausência de histórico de posições | Snapshots diários e movimentos individuais | Investigar sazonalidade e perdas |
| Relatórios competem com transações | Ambiente OLAP separado fisicamente | Preservar capacidade do checkout |

O escopo contempla vendas nacionais em BRL, um depósito, descontos por item e quantidades inteiras. A janela inicial corresponde aos 12 meses de 2025, configurável pelo gerador. O processamento é diário sob demanda: a defasagem máxima esperada é um dia quando executado diariamente. O projeto não instala agendamento automático.

Benefícios esperados: uma definição compartilhada de faturamento, rastreabilidade até o lote de origem, isolamento das consultas gerenciais e identificação de estoque crítico. Não são prometidos ganhos percentuais sem medição em operação real.
