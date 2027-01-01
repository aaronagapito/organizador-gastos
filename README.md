# Organizador de Gastos

[![CI](https://github.com/aaronagapito/organizador-gastos/actions/workflows/ci.yml/badge.svg)](https://github.com/aaronagapito/organizador-gastos/actions/workflows/ci.yml)
[![Dashboard online](https://img.shields.io/badge/Dashboard-online-FF4B4B?logo=streamlit&logoColor=white)](https://organizador-gastos-aaron.streamlit.app)

Pipeline de dados (ETL) em Python que reúne extratos bancários e faturas de cartão de crédito, padroniza e categoriza as transações, armazena o histórico em um banco PostgreSQL e apresenta os resultados em um dashboard interativo construído com Streamlit.

**Status:** as cinco etapas do roteiro estão concluídas: extração, transformação e categorização, carga em banco de dados, dashboard e execução com Docker.

**Demonstração online:** [organizador-gastos-aaron.streamlit.app](https://organizador-gastos-aaron.streamlit.app), publicada no Streamlit Community Cloud com os dados de exemplo.

![Dashboard do Organizador de Gastos](docs/dashboard.png)

## Sumário

1. [Contexto](#contexto)
2. [Objetivos](#objetivos)
3. [Arquitetura do pipeline](#arquitetura-do-pipeline)
4. [Tecnologias](#tecnologias)
5. [Formatos de entrada](#formatos-de-entrada)
6. [Transformação](#transformação)
7. [Regras de categorização](#regras-de-categorização)
8. [Carga e banco de dados](#carga-e-banco-de-dados)
9. [Dashboard](#dashboard)
10. [Estrutura do projeto](#estrutura-do-projeto)
11. [Executando com Docker](#executando-com-docker)
12. [Como executar sem Docker](#como-executar-sem-docker)
13. [Testes automatizados](#testes-automatizados)
14. [Integração contínua](#integração-contínua)
15. [Privacidade dos dados](#privacidade-dos-dados)
16. [Roteiro de desenvolvimento](#roteiro-de-desenvolvimento)
17. [Autor](#autor)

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
| Banco de dados | SQLAlchemy, com SQLite (local) e PostgreSQL |
| Dashboard | Streamlit e Plotly |
| Integração contínua | GitHub Actions |
| Contêineres | Docker e Docker Compose |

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

## Carga e banco de dados

As transações transformadas são gravadas na tabela `transacoes` por meio do SQLAlchemy. O mesmo código funciona com dois bancos, escolhidos pela variável de ambiente `DATABASE_URL`:

| Banco | Uso | Valor de `DATABASE_URL` |
|---|---|---|
| SQLite | Padrão; um arquivo local, sem instalação | `sqlite:///dados/organizador.db` (usado quando a variável não está definida) |
| PostgreSQL | Integração contínua e implantação | `postgresql+psycopg://usuario:senha@host:5432/organizador` |

### Estrutura da tabela

| Coluna | Tipo | Descrição |
|---|---|---|
| `id` | inteiro | Identificador gerado pelo banco |
| `chave` | texto (64), único | Identidade da transação, usada na carga incremental |
| `data` | data | Data da transação |
| `mes` | texto (7) | Mês no formato `AAAA-MM` |
| `descricao` | texto | Descrição original, sem espaços repetidos |
| `valor` | decimal (12, 2) | Valor exato em reais, sem erros de arredondamento |
| `categoria` | texto | Categoria atribuída pelas regras |
| `tipo` | texto | `receita`, `despesa` ou `transferencia` |
| `origem` | texto | `conta` ou `cartao` |
| `arquivo` | texto | Arquivo de onde a transação foi importada |
| `importado_em` | data e hora | Momento da importação |

As colunas `data` e `mes` são indexadas, pois são os filtros mais usados nas consultas do dashboard.

### Carga incremental

Cada transação recebe uma chave calculada (SHA-256) a partir da data, da descrição normalizada, do valor, da origem e do número de ocorrência, que diferencia compras idênticas no mesmo dia. Como a chave é única no banco, importar novamente um arquivo, ou um extrato que se sobrepõe a outro já importado, grava apenas as transações inéditas:

```
$ python -m organizador importar dados/exemplo
Importação concluída: 54 transações novas, 0 já existentes.

$ python -m organizador importar dados/exemplo
Importação concluída: 0 transações novas, 54 já existentes.
```

## Dashboard

O dashboard, construído com Streamlit e Plotly, lê as transações diretamente do banco de dados e apresenta:

| Elemento | Conteúdo |
|---|---|
| Indicadores | Receitas, despesas, saldo e quantidade de transações do período filtrado |
| Receitas e despesas por mês | Barras agrupadas que comparam entradas e saídas em cada mês |
| Despesas por categoria | Ranking das categorias com maior gasto, com valores em reais |
| Evolução das despesas por categoria | Barras empilhadas que mostram a composição dos gastos ao longo dos meses |
| Maiores despesas | Tabela com os dez maiores gastos do período |

A barra lateral permite filtrar por mês, categoria e origem (conta ou cartão). Transferências não entram nos totais, pelo mesmo critério da transformação.

Se o banco estiver vazio na primeira execução, o dashboard importa automaticamente os dados de exemplo, de modo que possa ser avaliado imediatamente após a instalação. É esse comportamento que permite a [versão publicada](https://organizador-gastos-aaron.streamlit.app) funcionar sem configuração adicional: sem a variável `DATABASE_URL`, o dashboard usa SQLite e carrega os dados de exemplo ao iniciar.

Os cálculos exibidos (indicadores, agrupamentos e rankings) ficam no módulo `organizador/analise.py`, separados da interface, o que permite testá-los de forma independente.

## Estrutura do projeto

```
organizador-gastos/
├── organizador/
│   ├── __init__.py
│   ├── __main__.py        # execução pela linha de comando
│   ├── extracao.py        # leitura e padronização dos arquivos
│   ├── transformacao.py   # limpeza, duplicidades e categorização
│   ├── carga.py           # gravação incremental no banco de dados
│   └── analise.py         # cálculos exibidos no dashboard
├── dashboard.py           # interface em Streamlit
├── Dockerfile             # imagem da aplicação
├── docker-compose.yml     # aplicação e PostgreSQL
├── .env.example           # modelo das variáveis de ambiente
├── dados/
│   └── exemplo/           # dados fictícios para demonstração
│       ├── extrato_conta.csv
│       └── fatura_cartao.csv
├── regras/
│   └── categorias.csv     # regras de categorização editáveis
├── tests/
│   ├── test_extracao.py
│   ├── test_transformacao.py
│   ├── test_carga.py
│   ├── test_analise.py
│   └── test_dashboard.py
├── docs/
│   └── dashboard.png
├── .github/workflows/
│   └── ci.yml             # integração contínua
├── requirements.txt
└── pytest.ini
```

## Executando com Docker

Com o [Docker](https://docs.docker.com/get-docker/) instalado, o dashboard e o banco PostgreSQL sobem com um único comando, sem instalar Python nem PostgreSQL:

```bash
git clone https://github.com/aaronagapito/organizador-gastos.git
cd organizador-gastos
docker compose up --build
```

O dashboard fica disponível em `http://localhost:8501`. Ao iniciar, o contêiner executa o pipeline sobre a pasta configurada (por padrão, os dados de exemplo) e grava o resultado no PostgreSQL; como a carga é incremental, reiniciar o contêiner não duplica transações. Para desligar, use `docker compose down` (os dados do banco são mantidos em um volume; `docker compose down -v` os apaga).

| Arquivo | Função |
|---|---|
| [`Dockerfile`](Dockerfile) | Imagem baseada em `python:3.13-slim`, com as dependências em uma camada separada do código, execução por um usuário sem privilégios de administrador e verificação de saúde do Streamlit |
| [`docker-compose.yml`](docker-compose.yml) | Sobe o PostgreSQL 17 e a aplicação; a aplicação só inicia quando o banco responde à verificação de saúde |
| [`.env.example`](.env.example) | Modelo das variáveis de ambiente: credenciais do banco e pasta a importar |

Para importar os seus próprios extratos, coloque os arquivos em `dados/pessoais/`, descomente o volume indicado no `docker-compose.yml` e defina `PASTA_IMPORTACAO=dados/pessoais` em um arquivo `.env` (copiado de `.env.example`).

## Como executar sem Docker

Pré-requisito: Python 3.11 ou superior.

```bash
git clone https://github.com/aaronagapito/organizador-gastos.git
cd organizador-gastos
python -m venv .venv
.venv\Scripts\activate        # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m organizador importar dados/exemplo
```

O comando executa o pipeline completo (extração, transformação e carga) e mostra o resumo do banco. Para consultar o resumo sem importar novos arquivos:

```bash
python -m organizador resumo
```

Para abrir o dashboard no navegador (endereço `http://localhost:8501`):

```bash
streamlit run dashboard.py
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

O projeto possui 60 testes automatizados, organizados por etapa:

| Arquivo | O que verifica |
|---|---|
| `test_extracao.py` | Conversão de valores no padrão brasileiro, leitura de cada formato, inversão de sinal da fatura, detecção automática do formato (inclusive arquivos salvos pelo Excel com marca BOM) e rejeição de arquivos inválidos |
| `test_transformacao.py` | Normalização de textos, categorização e prioridade das regras, remoção de duplicidades entre arquivos sem descartar compras legítimas, exclusão das transferências dos gastos e efeito dos estornos |
| `test_carga.py` | Geração das chaves, primeira importação, reimportação sem duplicidades, carga incremental, preservação de valores com centavos e leitura dos dados gravados |
| `test_analise.py` | Formatação em reais, filtros, indicadores, resumo mensal, agrupamentos por categoria e ranking das maiores despesas |
| `test_dashboard.py` | Execução do dashboard sem navegador (`AppTest` do Streamlit), verificando a importação automática dos dados de exemplo e os valores exibidos nos indicadores |

Os testes de carga usam um banco SQLite temporário. Para executá-los com PostgreSQL, basta definir a variável `TEST_DATABASE_URL`.

## Integração contínua

A cada push na branch `main` e a cada pull request, o [GitHub Actions](.github/workflows/ci.yml) executa três jobs:

| Job | O que faz |
|---|---|
| Testes (Python 3.11 a 3.14) | Executa a suíte com SQLite em quatro versões do Python e roda o pipeline com os dados de exemplo |
| Testes com PostgreSQL | Sobe um PostgreSQL 17 em contêiner, executa a suíte contra ele e importa os dados de exemplo duas vezes, verificando que a segunda importação não grava nenhuma transação duplicada |
| Testar com Docker Compose | Monta a imagem, sobe a aplicação e o banco, aguarda o dashboard responder, confere as 54 transações gravadas no PostgreSQL e reinicia a aplicação para verificar que a nova importação não duplica dados |

## Privacidade dos dados

Os arquivos em `dados/exemplo/` são **inteiramente fictícios**. Extratos e faturas reais devem ser colocados em `dados/pessoais/`, pasta incluída no `.gitignore` e que, portanto, nunca é enviada ao repositório. O banco SQLite local (`*.db`) também é ignorado pelo Git.

## Roteiro de desenvolvimento

| Etapa | Escopo | Situação |
|---|---|---|
| 1 | Estrutura do projeto, dados de exemplo e extração dos arquivos | Concluída |
| 2 | Transformação: limpeza, remoção de duplicidades, categorização por regras e integração contínua | Concluída |
| 3 | Carga em banco de dados (SQLite e PostgreSQL) com importação incremental | Concluída |
| 4 | Dashboard interativo com Streamlit | Concluída |
| 5 | Execução com Docker Compose, validada no CI | Concluída |

## Autor

**Aaron Araújo Agapito Guedes**
Estudante de Sistemas de Informação na Universidade Federal dos Vales do Jequitinhonha e Mucuri (UFVJM).

- GitHub: [aaronagapito](https://github.com/aaronagapito)
- LinkedIn: [linkedin.com/in/aaronagapito](https://www.linkedin.com/in/aaronagapito)
