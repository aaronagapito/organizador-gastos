# Organizador de Gastos

Pipeline de dados (ETL) em Python que reúne extratos bancários e faturas de cartão de crédito, padroniza e categoriza as transações, armazena o histórico em um banco PostgreSQL e apresenta os resultados em um dashboard interativo construído com Streamlit.

**Status:** em desenvolvimento. A Etapa 1 (estrutura do projeto e extração) está concluída.

## Sumário

1. [Contexto](#contexto)
2. [Objetivos](#objetivos)
3. [Arquitetura do pipeline](#arquitetura-do-pipeline)
4. [Tecnologias](#tecnologias)
5. [Formatos de entrada](#formatos-de-entrada)
6. [Estrutura do projeto](#estrutura-do-projeto)
7. [Como executar](#como-executar)
8. [Testes automatizados](#testes-automatizados)
9. [Privacidade dos dados](#privacidade-dos-dados)
10. [Roteiro de desenvolvimento](#roteiro-de-desenvolvimento)
11. [Autor](#autor)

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
| Linguagem | Python 3 |
| Manipulação de dados | pandas |
| Testes | pytest |
| Banco de dados | PostgreSQL (Etapa 3) |
| Dashboard | Streamlit (Etapa 4) |
| Contêineres e CI | Docker e GitHub Actions (Etapa 5) |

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

## Estrutura do projeto

```
organizador-gastos/
├── organizador/
│   ├── __init__.py
│   ├── __main__.py        # execução pela linha de comando
│   └── extracao.py        # leitura e padronização dos arquivos
├── dados/
│   └── exemplo/           # dados fictícios para demonstração
│       ├── extrato_conta.csv
│       └── fatura_cartao.csv
├── tests/
│   └── test_extracao.py
├── requirements.txt
└── pytest.ini
```

## Como executar

Pré-requisito: Python 3.10 ou superior.

```bash
git clone https://github.com/aaronagapito/organizador-gastos.git
cd organizador-gastos
python -m venv .venv
.venv\Scripts\activate        # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m organizador dados/exemplo
```

Saída esperada (resumida):

```
Transações lidas: 54
Período: 2026-11-01 a 2026-12-26
Por origem: {'conta': 28, 'cartao': 26}
```

## Testes automatizados

```bash
python -m pytest
```

A suíte cobre a conversão de valores no padrão brasileiro, a leitura de cada formato, a inversão de sinal da fatura, a detecção automática do formato (inclusive arquivos salvos pelo Excel com marca BOM) e a rejeição de arquivos inválidos.

## Privacidade dos dados

Os arquivos em `dados/exemplo/` são **inteiramente fictícios**. Extratos e faturas reais devem ser colocados em `dados/pessoais/`, pasta incluída no `.gitignore` e que, portanto, nunca é enviada ao repositório.

## Roteiro de desenvolvimento

| Etapa | Escopo | Situação |
|---|---|---|
| 1 | Estrutura do projeto, dados de exemplo e extração dos arquivos | Concluída |
| 2 | Transformação: limpeza, remoção de duplicidades e categorização por regras | Planejada |
| 3 | Carga em PostgreSQL com importação incremental | Planejada |
| 4 | Dashboard interativo com Streamlit | Planejada |
| 5 | Integração contínua com GitHub Actions e execução com Docker Compose | Planejada |

## Autor

**Aaron Araújo Agapito Guedes**
Estudante de Sistemas de Informação na Universidade Federal dos Vales do Jequitinhonha e Mucuri (UFVJM).

- GitHub: [aaronagapito](https://github.com/aaronagapito)
- LinkedIn: [linkedin.com/in/aaronagapito](https://www.linkedin.com/in/aaronagapito)
