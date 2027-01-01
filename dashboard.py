"""
Dashboard do organizador de gastos.

Para abrir no navegador:

    streamlit run dashboard.py

Os dados vêm do banco configurado em DATABASE_URL (padrão: SQLite em
dados/organizador.db). Se o banco estiver vazio, os dados de exemplo são
importados automaticamente, para que o dashboard já abra com informações.
"""

import plotly.express as px
import streamlit as st

from organizador.analise import (
    despesas_por_categoria,
    despesas_por_mes_e_categoria,
    filtrar,
    formatar_reais,
    indicadores,
    maiores_despesas,
    resumo_mensal,
)
from organizador.carga import carregar, conectar, ler_transacoes
from organizador.extracao import ler_pasta
from organizador.transformacao import transformar

PASTA_EXEMPLO = "dados/exemplo"
NOMES_DAS_ORIGENS = {"conta": "Conta", "cartao": "Cartão"}
COR_RECEITA = "#2e9d5b"
COR_DESPESA = "#d1495b"

st.set_page_config(page_title="Organizador de Gastos", layout="wide")


@st.cache_data(ttl=60)
def carregar_dados():
    motor = conectar()
    transacoes = ler_transacoes(motor)
    if transacoes.empty:
        carregar(motor, transformar(ler_pasta(PASTA_EXEMPLO)))
        transacoes = ler_transacoes(motor)
    return transacoes


transacoes = carregar_dados()

# ------------------------------------------------------------------ filtros
st.sidebar.header("Filtros")
meses_disponiveis = sorted(transacoes["mes"].unique())
meses = st.sidebar.multiselect("Meses", meses_disponiveis, default=meses_disponiveis)
categorias = st.sidebar.multiselect("Categorias", sorted(transacoes["categoria"].unique()),
                                    placeholder="Todas")
origens = st.sidebar.multiselect("Origem", ["conta", "cartao"], placeholder="Todas",
                                 format_func=lambda origem: NOMES_DAS_ORIGENS[origem])
st.sidebar.caption("Transferências (pagamento da fatura e poupança) não entram nos totais.")

dados = filtrar(transacoes, meses, categorias, origens)

# ----------------------------------------------------------------- cabeçalho
st.title("Organizador de Gastos")
st.caption("Extratos e faturas consolidados pelo pipeline ETL "
           "(extração, transformação e carga).")

if dados.empty:
    st.warning("Nenhuma transação encontrada para os filtros escolhidos.")
    st.stop()

# --------------------------------------------------------------- indicadores
valores = indicadores(dados)
coluna1, coluna2, coluna3, coluna4 = st.columns(4)
coluna1.metric("Receitas", formatar_reais(valores["receitas"]))
coluna2.metric("Despesas", formatar_reais(valores["despesas"]))
coluna3.metric("Saldo", formatar_reais(valores["saldo"]))
coluna4.metric("Transações", valores["transacoes"])

# ------------------------------------------------------------------ gráficos
esquerda, direita = st.columns(2)

with esquerda:
    st.subheader("Receitas e despesas por mês")
    mensal = resumo_mensal(dados).rename(columns={"receitas": "Receitas", "despesas": "Despesas"})
    grafico = px.bar(mensal, x="mes", y=["Receitas", "Despesas"], barmode="group",
                     labels={"mes": "Mês", "value": "R$", "variable": ""},
                     color_discrete_map={"Receitas": COR_RECEITA, "Despesas": COR_DESPESA})
    grafico.update_layout(legend_orientation="h", margin=dict(t=10, b=10))
    grafico.update_xaxes(type="category")
    st.plotly_chart(grafico, width="stretch")

with direita:
    st.subheader("Despesas por categoria")
    por_categoria = despesas_por_categoria(dados)
    por_categoria["rotulo"] = por_categoria["total"].apply(formatar_reais)
    grafico = px.bar(por_categoria, x="total", y="categoria", orientation="h",
                     labels={"total": "R$", "categoria": ""}, text="rotulo")
    grafico.update_layout(yaxis={"categoryorder": "total ascending"}, margin=dict(t=10, b=10))
    grafico.update_traces(marker_color=COR_DESPESA)
    st.plotly_chart(grafico, width="stretch")

st.subheader("Evolução das despesas por categoria")
empilhado = despesas_por_mes_e_categoria(dados)
grafico = px.bar(empilhado, x="mes", y="total", color="categoria",
                 labels={"mes": "Mês", "total": "R$", "categoria": "Categoria"})
grafico.update_layout(margin=dict(t=10, b=10))
grafico.update_xaxes(type="category")
st.plotly_chart(grafico, width="stretch")

# ---------------------------------------------------------- maiores despesas
st.subheader("Maiores despesas")
tabela = maiores_despesas(dados, 10)
tabela["origem"] = tabela["origem"].map(NOMES_DAS_ORIGENS)
tabela["data"] = tabela["data"].apply(lambda data: data.strftime("%d/%m/%Y"))
tabela["gasto"] = tabela["gasto"].apply(formatar_reais)
tabela.columns = ["Data", "Descrição", "Categoria", "Origem", "Valor"]
st.dataframe(tabela, hide_index=True, width="stretch")
