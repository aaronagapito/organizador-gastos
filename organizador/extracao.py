"""
Etapa de EXTRAÇÃO do pipeline (o "E" de ETL).

Lê os arquivos exportados pelo banco e coloca todas as transações
em uma única tabela, sempre com as mesmas colunas:

    data       -> data da transação
    descricao  -> texto que aparece no extrato
    valor      -> negativo para saídas (gastos) e positivo para entradas
    origem     -> "conta" (extrato da conta) ou "cartao" (fatura do cartão)
    arquivo    -> nome do arquivo de onde a transação veio

Formatos aceitos:

1. Extrato da conta (separado por ponto e vírgula, padrão brasileiro):
       Data;Descrição;Valor
       03/11/2026;Aluguel Novembro;-950,00

2. Fatura do cartão (separado por vírgula, padrão internacional):
       date,title,amount
       2026-11-05,Restaurante Sabor Mineiro,74.50
   Na fatura, compras vêm POSITIVAS e estornos NEGATIVOS. Aqui o sinal é
   invertido, para que um gasto seja sempre negativo em qualquer origem.
"""

from pathlib import Path

import pandas as pd

COLUNAS = ["data", "descricao", "valor", "origem", "arquivo"]

CABECALHO_CONTA = ["Data", "Descrição", "Valor"]
CABECALHO_CARTAO = ["date", "title", "amount"]


class ErroDeFormato(Exception):
    """O arquivo não está em nenhum dos formatos aceitos."""


def converter_valor_brasileiro(texto):
    """
    Converte um valor escrito no padrão brasileiro para número.
    Ex.: "-1.234,56" -> -1234.56
    """
    limpo = str(texto).strip().replace("R$", "").replace(" ", "")
    limpo = limpo.replace(".", "")   # tira o separador de milhar
    limpo = limpo.replace(",", ".")  # troca a vírgula decimal por ponto
    try:
        return round(float(limpo), 2)
    except ValueError:
        raise ErroDeFormato(f"Valor inválido: '{texto}'")


def ler_extrato_conta(caminho):
    """Lê um extrato da conta no formato brasileiro (Data;Descrição;Valor)."""
    caminho = Path(caminho)
    tabela = pd.read_csv(caminho, sep=";", dtype=str, encoding="utf-8")
    verificar_cabecalho(tabela, CABECALHO_CONTA, caminho)

    resultado = pd.DataFrame()
    resultado["data"] = converter_datas(tabela["Data"], "%d/%m/%Y", caminho)
    resultado["descricao"] = tabela["Descrição"].str.strip()
    resultado["valor"] = tabela["Valor"].apply(converter_valor_brasileiro)
    resultado["origem"] = "conta"
    resultado["arquivo"] = caminho.name
    return resultado


def ler_fatura_cartao(caminho):
    """Lê uma fatura do cartão (date,title,amount) e inverte o sinal dos valores."""
    caminho = Path(caminho)
    tabela = pd.read_csv(caminho, sep=",", dtype=str, encoding="utf-8")
    verificar_cabecalho(tabela, CABECALHO_CARTAO, caminho)

    valores = []
    for texto in tabela["amount"]:
        try:
            valor = round(float(texto), 2)
        except ValueError:
            raise ErroDeFormato(f"Valor inválido em {caminho.name}: '{texto}'")
        valores.append(-valor)  # compra (positiva na fatura) vira saída (negativa)

    resultado = pd.DataFrame()
    resultado["data"] = converter_datas(tabela["date"], "%Y-%m-%d", caminho)
    resultado["descricao"] = tabela["title"].str.strip()
    resultado["valor"] = valores
    resultado["origem"] = "cartao"
    resultado["arquivo"] = caminho.name
    return resultado


def ler_arquivo(caminho):
    """Descobre o formato pelo cabeçalho do arquivo e usa a leitura certa."""
    caminho = Path(caminho)
    with open(caminho, encoding="utf-8") as arquivo:
        primeira_linha = arquivo.readline().strip().lstrip("\ufeff")

    if primeira_linha == ";".join(CABECALHO_CONTA):
        return ler_extrato_conta(caminho)
    if primeira_linha == ",".join(CABECALHO_CARTAO):
        return ler_fatura_cartao(caminho)
    raise ErroDeFormato(f"Formato não reconhecido em {caminho.name}: '{primeira_linha}'")


def ler_pasta(pasta):
    """Lê todos os arquivos .csv de uma pasta e junta as transações em uma tabela."""
    pasta = Path(pasta)
    arquivos = sorted(pasta.glob("*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo .csv encontrado em {pasta}")

    tabelas = []
    for caminho in arquivos:
        tabelas.append(ler_arquivo(caminho))

    todas = pd.concat(tabelas, ignore_index=True)
    todas = todas.sort_values(["data", "origem", "descricao"]).reset_index(drop=True)
    return todas[COLUNAS]


# ----------------------------------------------------------------- auxiliares

def verificar_cabecalho(tabela, esperado, caminho):
    colunas = [str(coluna).strip().lstrip("\ufeff") for coluna in tabela.columns]
    if colunas != esperado:
        raise ErroDeFormato(
            f"Cabeçalho inesperado em {Path(caminho).name}: {colunas} (esperado: {esperado})")
    tabela.columns = colunas


def converter_datas(textos, formato, caminho):
    try:
        return pd.to_datetime(textos.str.strip(), format=formato).dt.date
    except ValueError:
        raise ErroDeFormato(f"Data em formato inválido em {Path(caminho).name}")
