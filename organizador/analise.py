"""
Cálculos usados pelo dashboard.

Ficam separados da interface para que possam ser testados
sem abrir o navegador.
"""

import pandas as pd


def formatar_reais(valor):
    """Ex.: 1234.5 -> 'R$ 1.234,50'"""
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def filtrar(tabela, meses=None, categorias=None, origens=None):
    """Mantém só as transações dos meses, categorias e origens escolhidos (None = todos)."""
    resultado = tabela
    if meses:
        resultado = resultado[resultado["mes"].isin(meses)]
    if categorias:
        resultado = resultado[resultado["categoria"].isin(categorias)]
    if origens:
        resultado = resultado[resultado["origem"].isin(origens)]
    return resultado


def indicadores(tabela):
    """Receitas, despesas, saldo e quantidade de transações. Transferências não entram."""
    receitas = tabela[tabela["tipo"] == "receita"]["valor"].sum()
    despesas = -tabela[tabela["tipo"] == "despesa"]["valor"].sum()
    return {
        "receitas": round(float(receitas), 2),
        "despesas": round(float(despesas), 2),
        "saldo": round(float(receitas - despesas), 2),
        "transacoes": int(len(tabela)),
    }


def resumo_mensal(tabela):
    """Uma linha por mês, com receitas, despesas e saldo."""
    linhas = []
    for mes in sorted(tabela["mes"].unique()):
        valores = indicadores(tabela[tabela["mes"] == mes])
        linhas.append({"mes": mes, "receitas": valores["receitas"],
                       "despesas": valores["despesas"], "saldo": valores["saldo"]})
    return pd.DataFrame(linhas, columns=["mes", "receitas", "despesas", "saldo"])


def despesas_por_categoria(tabela):
    """Total gasto em cada categoria (valores positivos), do maior para o menor."""
    despesas = tabela[tabela["tipo"] == "despesa"]
    soma = -despesas.groupby("categoria")["valor"].sum()
    soma = soma.round(2).sort_values(ascending=False)
    return soma.reset_index().rename(columns={"valor": "total"})


def despesas_por_mes_e_categoria(tabela):
    """Total gasto por mês e categoria, para o gráfico de barras empilhadas."""
    despesas = tabela[tabela["tipo"] == "despesa"]
    soma = -despesas.groupby(["mes", "categoria"])["valor"].sum()
    return soma.round(2).reset_index().rename(columns={"valor": "total"})


def maiores_despesas(tabela, quantidade=10):
    """As despesas de maior valor, da maior para a menor."""
    despesas = tabela[tabela["tipo"] == "despesa"].copy()
    despesas["gasto"] = -despesas["valor"]
    despesas = despesas.sort_values("gasto", ascending=False).head(quantidade)
    return despesas[["data", "descricao", "categoria", "origem", "gasto"]].reset_index(drop=True)
