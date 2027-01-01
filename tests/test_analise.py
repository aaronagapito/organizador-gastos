from pathlib import Path

import pytest

from organizador.analise import (
    despesas_por_categoria,
    despesas_por_mes_e_categoria,
    filtrar,
    formatar_reais,
    indicadores,
    maiores_despesas,
    resumo_mensal,
)
from organizador.extracao import ler_pasta
from organizador.transformacao import carregar_regras, transformar

PASTA_EXEMPLO = Path(__file__).parent.parent / "dados" / "exemplo"


@pytest.fixture(scope="module")
def dados():
    return transformar(ler_pasta(PASTA_EXEMPLO), carregar_regras())


@pytest.mark.parametrize("valor, esperado", [
    (1234.5, "R$ 1.234,50"),
    (0, "R$ 0,00"),
    (2850, "R$ 2.850,00"),
    (-133.53, "R$ -133,53"),
])
def test_formata_reais(valor, esperado):
    assert formatar_reais(valor) == esperado


def test_indicadores_dos_dados_de_exemplo(dados):
    valores = indicadores(dados)
    assert valores["receitas"] == pytest.approx(5930.00)
    assert valores["despesas"] == pytest.approx(5796.47)
    assert valores["saldo"] == pytest.approx(133.53)
    assert valores["transacoes"] == 54


def test_filtro_por_mes_categoria_e_origem(dados):
    assert set(filtrar(dados, meses=["2026-12"])["mes"]) == {"2026-12"}
    assert set(filtrar(dados, categorias=["Moradia"])["categoria"]) == {"Moradia"}
    assert set(filtrar(dados, origens=["cartao"])["origem"]) == {"cartao"}
    # sem filtro, nada é removido
    assert len(filtrar(dados)) == len(dados)


def test_resumo_mensal_soma_o_mesmo_que_o_periodo_todo(dados):
    mensal = resumo_mensal(dados)
    assert list(mensal["mes"]) == ["2026-11", "2026-12"]
    assert mensal["receitas"].sum() == pytest.approx(indicadores(dados)["receitas"])
    assert mensal["despesas"].sum() == pytest.approx(indicadores(dados)["despesas"])


def test_despesas_por_categoria_ordenadas(dados):
    categorias = despesas_por_categoria(dados)
    assert categorias.iloc[0]["categoria"] == "Moradia"
    assert list(categorias["total"]) == sorted(categorias["total"], reverse=True)
    assert categorias["total"].sum() == pytest.approx(5796.47)


def test_despesas_por_mes_e_categoria_batem_com_o_total(dados):
    tabela = despesas_por_mes_e_categoria(dados)
    assert tabela["total"].sum() == pytest.approx(5796.47)
    assert set(tabela["mes"]) == {"2026-11", "2026-12"}


def test_maiores_despesas_sem_transferencias(dados):
    maiores = maiores_despesas(dados, 5)
    assert len(maiores) == 5
    assert maiores.iloc[0]["descricao"].startswith("Aluguel")
    assert list(maiores["gasto"]) == sorted(maiores["gasto"], reverse=True)
    assert not maiores["descricao"].str.contains("Pagamento Fatura").any()
