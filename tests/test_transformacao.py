from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from organizador.extracao import ler_pasta
from organizador.transformacao import (
    carregar_regras,
    categorizar,
    definir_tipo,
    gastos_por_categoria,
    normalizar_texto,
    remover_duplicadas,
    transformar,
)

PASTA_EXEMPLO = Path(__file__).parent.parent / "dados" / "exemplo"
REGRAS = carregar_regras()


def tabela(linhas):
    """Monta uma tabela no formato da extração: (data, descricao, valor, origem, arquivo)."""
    return pd.DataFrame(linhas, columns=["data", "descricao", "valor", "origem", "arquivo"])


# --------------------------------------------------------------- normalização

@pytest.mark.parametrize("texto, esperado", [
    ("Supermercado Central", "supermercado central"),
    ("  SUPERMERCADO   central ", "supermercado central"),
    ("Conta de Água", "conta de agua"),
    ("Farmácia Saúde Já", "farmacia saude ja"),
])
def test_normaliza_texto(texto, esperado):
    assert normalizar_texto(texto) == esperado


# ------------------------------------------------------------- categorização

@pytest.mark.parametrize("descricao, valor, esperada", [
    ("Supermercado Central", -287.43, "Alimentação"),
    ("SUPERMERCADO CENTRAL", -10.00, "Alimentação"),
    ("Conta de Água", -58.40, "Moradia"),
    ("Aplicativo de Transporte", -18.75, "Transporte"),
    ("Streaming Filmes Plus", -39.90, "Assinaturas"),
    ("Salário Empresa Exemplo Ltda", 2850.00, "Salário"),
    ("Pagamento Fatura Cartão", -1012.37, "Transferência"),
])
def test_categoriza_pelas_regras(descricao, valor, esperada):
    assert categorizar(descricao, valor, REGRAS) == esperada


def test_vale_a_primeira_regra_que_combinar():
    regras = [("academia", "Saúde"), ("loja", "Compras")]
    assert categorizar("Loja da Academia", -50.0, regras) == "Saúde"


def test_sem_regra_saida_vira_outros_e_entrada_vira_outras_entradas():
    assert categorizar("Algo Desconhecido", -10.0, REGRAS) == "Outros"
    assert categorizar("Algo Desconhecido", 10.0, REGRAS) == "Outras entradas"


def test_estorno_fica_na_categoria_da_compra():
    assert categorizar("Estorno Loja de Roupas Estilo", 159.90, REGRAS) == "Compras"


@pytest.mark.parametrize("categoria, tipo", [
    ("Salário", "receita"),
    ("Outras entradas", "receita"),
    ("Transferência", "transferencia"),
    ("Alimentação", "despesa"),
    ("Outros", "despesa"),
])
def test_define_o_tipo_pela_categoria(categoria, tipo):
    assert definir_tipo(categoria) == tipo


# ----------------------------------------------------------- duplicidades

def test_remove_transacao_repetida_em_outro_arquivo():
    linhas = tabela([
        (date(2026, 12, 3), "Supermercado Central", -312.80, "conta", "extrato_dez.csv"),
        (date(2026, 12, 3), "SUPERMERCADO  CENTRAL", -312.80, "conta", "extrato_dez_copia.csv"),
    ])
    assert len(remover_duplicadas(linhas)) == 1


def test_mantem_compras_iguais_no_mesmo_arquivo():
    linhas = tabela([
        (date(2026, 12, 3), "Padaria Pão Quente", -5.00, "conta", "extrato.csv"),
        (date(2026, 12, 3), "Padaria Pão Quente", -5.00, "conta", "extrato.csv"),
    ])
    assert len(remover_duplicadas(linhas)) == 2


def test_mesma_compra_na_conta_e_no_cartao_nao_e_duplicada():
    linhas = tabela([
        (date(2026, 12, 3), "Farmácia Saúde Já", -27.65, "conta", "extrato.csv"),
        (date(2026, 12, 3), "Farmácia Saúde Já", -27.65, "cartao", "fatura.csv"),
    ])
    assert len(remover_duplicadas(linhas)) == 2


# ------------------------------------------------------------ pipeline inteiro

def test_transforma_os_dados_de_exemplo():
    resultado = transformar(ler_pasta(PASTA_EXEMPLO))

    assert list(resultado.columns) == ["data", "mes", "descricao", "valor", "categoria",
                                       "tipo", "origem", "arquivo"]
    assert set(resultado["mes"]) == {"2026-11", "2026-12"}
    # todos os gastos dos dados de exemplo têm uma regra
    assert "Outros" not in set(resultado["categoria"])
    # pagamentos de fatura e envios para a poupança: 2 de cada
    assert (resultado["tipo"] == "transferencia").sum() == 4


def test_pagamento_da_fatura_nao_entra_nos_gastos():
    linhas = tabela([
        (date(2026, 12, 6), "Loja de Eletrônicos TecMais", -349.00, "cartao", "fatura.csv"),
        (date(2026, 12, 20), "Pagamento Fatura Cartão", -349.00, "conta", "extrato.csv"),
    ])
    gastos = gastos_por_categoria(transformar(linhas, REGRAS))
    assert gastos.sum() == pytest.approx(349.00)  # e não 698,00


def test_estorno_reduz_o_gasto_da_categoria():
    linhas = tabela([
        (date(2026, 11, 14), "Loja de Roupas Estilo", -159.90, "cartao", "fatura.csv"),
        (date(2026, 11, 20), "Livraria Página Nova", -89.90, "cartao", "fatura.csv"),
        (date(2026, 11, 26), "Estorno Loja de Roupas Estilo", 159.90, "cartao", "fatura.csv"),
    ])
    gastos = gastos_por_categoria(transformar(linhas, REGRAS))
    assert gastos["Compras"] == pytest.approx(0.0)
    assert gastos["Educação"] == pytest.approx(89.90)


def test_gastos_por_categoria_ordenados_do_maior_para_o_menor():
    gastos = gastos_por_categoria(transformar(ler_pasta(PASTA_EXEMPLO)))
    assert list(gastos.values) == sorted(gastos.values, reverse=True)
    assert gastos.index[0] == "Moradia"
