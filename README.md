# Organizador de Gastos

[![CI](https://github.com/aaronagapito/organizador-gastos/actions/workflows/ci.yml/badge.svg)](https://github.com/aaronagapito/organizador-gastos/actions/workflows/ci.yml)

Pipeline de dados (ETL) em Python que reúne extratos bancários e faturas de cartão de crédito, padroniza e categoriza as transações, armazena o histórico em um banco PostgreSQL e apresenta os resultados em um dashboard interativo construído com Streamlit.

**Status:** em desenvolvimento. As Etapas 1 (extração) e 2 (transformação e categorização) estão concluídas.

## Sumário

1. [Contexto](#contexto)
2. [Objetivos](#objetivos)
3. [Arquitetura do pipeline](#arquitetura-do-pipeline)
4. [Tecnologias](#tecnologias)
5. [Formatos de entrada](#formatos-de-entrada)
6. [Transformação](#transformação)
7. [Regras de categorização](#regras-de-categorização)
8. [Estrutura do projeto](#estrutura-do-projeto)
9. [Como executar](#como-executar)
10. [Testes automatizados](#testes-automatizados)
11. [Integração contínua](#integração-contínua)
12. [Privacidade dos dados](#privacidade-dos-dados)
13. [Roteiro de desenvolvimento](#roteiro-de-desenvolvimento)
14. [Autor](#autor)

## Contexto

Quem usa mais de uma conta ou cartão recebe as transações em arquivos separados, cada um com seu próprio formato: o extrato da conta segue o padrão brasileiro (datas `dd/mm/aaaa`, vírgula decimal, separador `;`), enquanto a fatura do cartão segue o padrão internacional (datas ISO, ponto decimal, separador `,`) e ainda inverte o sinal dos valores. Consolidar essas informações manualmente em planilhas é trabalhoso e sujeito a erros.

Este projeto automatiza esse processo com um pipeline ETL:

- **Extração (E):** leitura dos arquivos exportados pelas instituições financeiras.
- **Transformação (T):** padronização, remoção de duplicidades e categorização das transações.
- **Carga (L):** gravação do histórico consolidado em um banco de dados relacional.

## Objetivos

- Reunir transações de diferentes origens em uma única tabela com estrutura padronizada.
- Classificar automaticamente cada transação em categorias de gasto (alimentação, moradia, transporte, assinaturas, entre outras).
- Evitar a contagem em dobro de valores, como o pagamento da fatura registrado no extrato da conta.
- Manter um histórico consultável em PostgreSQL, permitindo importar novos arquivos sem duplicar registros.
- Oferecer um dashboard com a evolução mensal, a distribuição por categoria e os maiores gastos.

## Arquitetura do pipeline

```
 Arquivos CSV                 Pipeline em Python                       Saída
 ─────────────               ─────────────────────                   ─────────
 extrato_conta.csv ─┐
                    ├─▶  Extração  ─▶  Transformação  ─▶  Carga  ─▶  PostgreSQL ─▶  Dashboard
 fatura_cartao.csv ─┘   (pandas)       (limpeza e        (SQL)                     (Streamlit)
                                        categorização)
```

Cada etapa é implementada em um módulo independente e coberta por testes automatizados.

## Tecnologias

| Categoria | Tecnologia |
|---|---|
| Linguagem | Python 3.11 ou superior |
| Manipulação de dados | pandas |
| Testes | pytest |
| Banco de dados | PostgreSQL (Etapa 3) |
| Dashboard | Streamlit (Etapa 4) |
| Integração contínua | GitHub Actions |
| Contêineres | Docker (Etapa 5) |

## Formatos de entrada

O formato de cada arquivo é identificado automaticamente pelo cabeçalho.

**Extrato da conta** (padrão brasileiro):

```csv
Data;Descrição;Valor
03/11/2026;Aluguel Novembro;-950,00
02/11/2026;Salário Empresa Exemplo Ltda;2.850,00
```

**Fatura do cartão** (padrão internacional; compras positivas e estornos negativos):

```csv
date,title,amount
2026-11-05,Restaurante Sabor Mineiro,74.50
2026-11-26,Estorno Loja de Roupas Estilo,-159.90
```

Após a extração, todas as transações passam a ter a mesma estrutura:

| Coluna | Descrição |
|---|---|
| `data` | Data da transação |
| `descricao` | Texto da transação, sem espaços nas extremidades |
| `valor` | Negativo para saídas e positivo para entradas, em qualquer origem |
| `origem` | `conta` ou `cartao` |
| `arquivo` | Nome do arquivo de onde a transação foi lida |

O sinal dos valores da fatura é invertido na extração, de modo que um gasto seja sempre negativo, independentemente da origem. Arquivos com cabeçalho desconhecido, datas ou valores inválidos são rejeitados com uma mensagem que identifica o arquivo e o problema.

## Transformação

A transformação recebe a tabela da extração e executa quatro passos:

1. **Normalização das descrições.** Para comparação, os textos são convertidos para minúsculas, sem acentos e sem espaços repetidos: `"  SUPERMERCADO   Central "` e `"Supermercado Central"` passam a ser equivalentes.
2. **Remoção de duplicidades.** Uma transação que aparece em mais de um arquivo (por exemplo, um extrato importado duas vezes) é mantida uma única vez. Transações idênticas dentro do mesmo arquivo, como duas compras de mesmo valor no mesmo dia, são preservadas, pois representam gastos reais. Uma mesma compra na conta e no cartão também é preservada, por se tratar de origens distintas.
3. **Categorização.** Cada transação recebe uma categoria conforme as regras descritas na próxima seção.
4. **Classificação do tipo.** Cada transação é classificada como `receita`, `despesa` ou `transferencia`.

Ao final, a tabela ganha as colunas `mes` (no formato `AAAA-MM`), `categoria` e `tipo`.

### Transferências e contagem em dobro

O pagamento da fatura aparece no extrato da conta como uma saída, mas as compras correspondentes já estão na fatura do cartão. Se o pagamento fosse tratado como despesa, os mesmos gastos seriam contados duas vezes. Por isso, pagamentos de fatura e envios para a poupança são classificados como **transferências**: o dinheiro apenas mudou de lugar, e esses valores ficam fora do cálculo de receitas e despesas.

### Estornos

Um estorno é mantido na categoria da compra original, com valor positivo. Assim, ele reduz a despesa daquela categoria em vez de ser contado como receita: uma compra de R$ 159,90 seguida do seu estorno resulta em gasto zero na categoria Compras.

## Regras de categorização

As regras ficam no arquivo [`regras/categorias.csv`](regras/categorias.csv) e podem ser editadas sem alterar o código:

```csv
padrao;categoria
salario;Salário
pagamento fatura;Transferência
aluguel;Moradia
supermercado;Alimentação
aplicativo de transporte;Transporte
streaming;Assinaturas
```

- Uma transação recebe a categoria da **primeira** regra cujo padrão aparece na sua descrição normalizada; por isso, regras mais específicas devem vir antes das mais genéricas.
- Transações sem regra correspondente recebem `Outros` (saídas) ou `Outras entradas` (entradas).
- As categorias `Salário` e `Outras entradas` geram o tipo `receita`; `Transferência` gera o tipo `transferencia`; as demais geram o tipo `despesa`.

## Estrutura do projeto

```
organizador-gastos/
├── organizador/
│   ├── __init__.py
│   ├── __main__.py        # execução pela linha de comando
│   ├── extracao.py        # leitura e padronização dos arquivos
│   └── transformacao.py   # limpeza, duplicidades e categorização
├── dados/
│   └── exemplo/           # dados fictícios para demonstração
│       ├── extrato_conta.csv
│       └── fatura_cartao.csv
├── regras/
│   └── categorias.csv     # regras de categorização editáveis
├── tests/
│   ├── test_extracao.py
│   └── test_transformacao.py
├── .github/workflows/
│   └── ci.yml             # integração contínua
├── requirements.txt
└── pytest.ini
```

## Como executar

Pré-requisito: Python 3.11 ou superior.

```bash
git clone https://github.com/aaronagapito/organizador-gastos.git
cd organizador-gastos
python -m venv .venv
.venv\Scripts\activate        # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m organizador dados/exemplo
```

Saída esperada:

```
Transações: 54
Período: 2026-11-01 a 2026-12-26
Receitas: R$ 5.930,00
Despesas: R$ 5.796,47
Saldo:    R$ 133,53
Transferências (fora do cálculo): 4

Gastos por categoria:
  Moradia           R$ 2.493,00
  Alimentação       R$ 1.468,52
  Compras             R$ 668,80
  Transporte          R$ 506,60
  Saúde               R$ 310,05
  Lazer               R$ 136,00
  Assinaturas         R$ 123,60
  Educação             R$ 89,90
```

## Testes automatizados

```bash
python -m pytest
```

O projeto possui 41 testes automatizados, organizados por etapa:

| Arquivo | O que verifica |
|---|---|
| `test_extracao.py` | Conversão de valores no padrão brasileiro, leitura de cada formato, inversão de sinal da fatura, detecção automática do formato (inclusive arquivos salvos pelo Excel com marca BOM) e rejeição de arquivos inválidos |
| `test_transformacao.py` | Normalização de textos, categorização e prioridade das regras, remoção de duplicidades entre arquivos sem descartar compras legítimas, exclusão das transferências dos gastos e efeito dos estornos |

## Integração contínua

A cada push na branch `main` e a cada pull request, o [GitHub Actions](.github/workflows/ci.yml) executa a suíte de testes em quatro versões do Python (3.11, 3.12, 3.13 e 3.14) e roda o pipeline completo com os dados de exemplo.

## Privacidade dos dados

Os arquivos em `dados/exemplo/` são **inteiramente fictícios**. Extratos e faturas reais devem ser colocados em `dados/pessoais/`, pasta incluída no `.gitignore` e que, portanto, nunca é enviada ao repositório.

## Roteiro de desenvolvimento

| Etapa | Escopo | Situação |
|---|---|---|
| 1 | Estrutura do projeto, dados de exemplo e extração dos arquivos | Concluída |
| 2 | Transformação: limpeza, remoção de duplicidades, categorização por regras e integração contínua | Concluída |
| 3 | Carga em PostgreSQL com importação incremental | Planejada |
| 4 | Dashboard interativo com Streamlit | Planejada |
| 5 | Execução com Docker Compose | Planejada |

## Autor

**Aaron Araújo Agapito Guedes**
Estudante de Sistemas de Informação na Universidade Federal dos Vales do Jequitinhonha e Mucuri (UFVJM).

- GitHub: [aaronagapito](https://github.com/aaronagapito)
- LinkedIn: [linkedin.com/in/aaronagapito](https://www.linkedin.com/in/aaronagapito)
