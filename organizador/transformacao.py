"""
Etapa de TRANSFORMAÇÃO do pipeline (o "T" de ETL).

Recebe a tabela padronizada pela extração e:

1. normaliza as descrições (minúsculas, sem acentos e sem espaços repetidos),
   para que "SUPERMERCADO  Central" e "Supermercado Central" sejam iguais;
2. remove transações duplicadas, que aparecem quando a mesma transação
   está em mais de um arquivo (por exemplo, um extrato importado duas vezes);
3. classifica cada transação em uma categoria, usando as regras do arquivo
   regras/categorias.csv;
4. define o tipo da transação: receita, despesa ou transferência.

Transferências (pagamento da fatura, envio para a poupança) não são gastos:
o dinheiro só mudou de lugar. Se o pagamento da fatura fosse contado como
despesa, as compras do cartão seriam contadas duas vezes.
"""

import unicodedata
from pathlib import Path

import pandas as pd

ARQUIVO_REGRAS = Path(__file__).parent.parent / "regras" / "categorias.csv"

CATEGORIAS_DE_RECEITA = ["Salário", "Outras entradas"]
CATEGORIA_TRANSFERENCIA = "Transferência"
CATEGORIA_PADRAO_SAIDA = "Outros"
CATEGORIA_PADRAO_ENTRADA = "Outras entradas"

COLUNAS = ["data", "mes", "descricao", "valor", "categoria", "tipo", "origem", "arquivo"]


def normalizar_texto(texto):
    """
    Deixa o texto em minúsculas, sem acentos e sem espaços repetidos.
    Ex.: "  Conta de  ÁGUA " -> "conta de agua"
    """
    texto = str(texto).strip().lower()
    sem_acentos = unicodedata.normalize("NFKD", texto)
    sem_acentos = "".join(letra for letra in sem_acentos if not unicodedata.combining(letra))
    return " ".join(sem_acentos.split())


def carregar_regras(caminho=ARQUIVO_REGRAS):
    """
    Lê o arquivo de regras (padrao;categoria) e devolve uma lista de pares.
    A ordem do arquivo importa: vale a primeira regra que combinar.
    """
    tabela = pd.read_csv(caminho, sep=";", dtype=str, encoding="utf-8")
    regras = []
    for _, linha in tabela.iterrows():
        regras.append((normalizar_texto(linha["padrao"]), linha["categoria"].strip()))
    return regras


def categorizar(descricao, valor, regras):
    """Devolve a categoria da primeira regra cujo padrão aparece na descrição."""
    texto = normalizar_texto(descricao)
    for padrao, categoria in regras:
        if padrao in texto:
            return categoria
    if valor > 0:
        return CATEGORIA_PADRAO_ENTRADA
    return CATEGORIA_PADRAO_SAIDA


def definir_tipo(categoria):
    """
    Receita, transferência ou despesa.
    Estornos ficam na categoria da compra (ex.: Compras) com valor positivo
    e, por isso, reduzem a despesa daquela categoria.
    """
    if categoria in CATEGORIAS_DE_RECEITA:
        return "receita"
    if categoria == CATEGORIA_TRANSFERENCIA:
        return "transferencia"
    return "despesa"


def remover_duplicadas(tabela):
    """
    Remove transações repetidas entre arquivos diferentes.

    Duas compras iguais no mesmo dia e no mesmo arquivo são legítimas
    (ex.: dois cafés de R$ 5,00) e são mantidas. Por isso, cada transação
    recebe um número de ocorrência dentro do seu arquivo, e só se descarta
    a repetição que tiver a mesma ocorrência vinda de outro arquivo.
    """
    tabela = tabela.copy()
    tabela["chave"] = tabela["descricao"].apply(normalizar_texto)
    campos = ["data", "chave", "valor", "origem"]
    tabela["ocorrencia"] = tabela.groupby(campos + ["arquivo"]).cumcount()
    tabela = tabela.drop_duplicates(subset=campos + ["ocorrencia"], keep="first")
    return tabela.drop(columns=["chave", "ocorrencia"]).reset_index(drop=True)


def transformar(tabela, regras=None):
    """Executa toda a transformação e devolve a tabela pronta para análise."""
    if regras is None:
        regras = carregar_regras()

    resultado = remover_duplicadas(tabela)
    resultado["descricao"] = resultado["descricao"].apply(lambda texto: " ".join(str(texto).split()))

    categorias = []
    for _, linha in resultado.iterrows():
        categorias.append(categorizar(linha["descricao"], linha["valor"], regras))
    resultado["categoria"] = categorias
    resultado["tipo"] = resultado["categoria"].apply(definir_tipo)
    resultado["mes"] = resultado["data"].apply(lambda data: data.strftime("%Y-%m"))

    return resultado[COLUNAS]


def gastos_por_categoria(tabela):
    """
    Soma as despesas de cada categoria (em valores positivos), da maior para a menor.
    Receitas e transferências não entram.
    """
    despesas = tabela[tabela["tipo"] == "despesa"]
    soma = -despesas.groupby("categoria")["valor"].sum()
    return soma.round(2).sort_values(ascending=False)
