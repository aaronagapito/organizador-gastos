"""
Testes da carga no banco de dados.

Por padrão usam um arquivo SQLite temporário. Para rodar com PostgreSQL,
defina a variável TEST_DATABASE_URL (é o que o GitHub Actions faz).
"""

import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from organizador.carga import carregar, conectar, gerar_chaves, ler_transacoes, metadata
from organizador.extracao import ler_pasta
from organizador.transformacao import carregar_regras, transformar

PASTA_EXEMPLO = Path(__file__).parent.parent / "dados" / "exemplo"
REGRAS = carregar_regras()


@pytest.fixture
def motor(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'teste.db'}")
    motor = conectar(url)
    yield motor
    metadata.drop_all(motor)  # deixa o banco limpo para o próximo teste
    motor.dispose()


def transacoes_de_exemplo():
    return transformar(ler_pasta(PASTA_EXEMPLO), REGRAS)


def tabela(linhas):
    return pd.DataFrame(linhas, columns=["data", "descricao", "valor", "origem", "arquivo"])


# -------------------------------------------------------------------- chaves

def test_chave_ignora_maiusculas_acentos_e_espacos():
    a = tabela([(date(2026, 12, 3), "Farmácia Saúde Já", -27.65, "conta", "a.csv")])
    b = tabela([(date(2026, 12, 3), "  FARMACIA  saude ja ", -27.65, "conta", "b.csv")])
    assert gerar_chaves(a) == gerar_chaves(b)


def test_compras_iguais_no_mesmo_dia_recebem_chaves_diferentes():
    linhas = tabela([
        (date(2026, 12, 3), "Padaria Pão Quente", -5.00, "conta", "extrato.csv"),
        (date(2026, 12, 3), "Padaria Pão Quente", -5.00, "conta", "extrato.csv"),
    ])
    chaves = gerar_chaves(linhas)
    assert chaves[0] != chaves[1]


# --------------------------------------------------------------------- carga

def test_grava_todas_as_transacoes_na_primeira_importacao(motor):
    inseridas, ignoradas = carregar(motor, transacoes_de_exemplo())

    assert (inseridas, ignoradas) == (54, 0)
    assert len(ler_transacoes(motor)) == 54


def test_importar_de_novo_nao_duplica(motor):
    carregar(motor, transacoes_de_exemplo())
    inseridas, ignoradas = carregar(motor, transacoes_de_exemplo())

    assert (inseridas, ignoradas) == (0, 54)
    assert len(ler_transacoes(motor)) == 54


def test_importacao_incremental_grava_so_as_novas(motor):
    todas = transacoes_de_exemplo()
    novembro = todas[todas["mes"] == "2026-11"]

    assert carregar(motor, novembro) == (len(novembro), 0)
    inseridas, ignoradas = carregar(motor, todas)

    assert inseridas == len(todas) - len(novembro)
    assert ignoradas == len(novembro)
    assert len(ler_transacoes(motor)) == len(todas)


def test_le_os_dados_com_os_mesmos_valores_e_tipos(motor):
    original = transacoes_de_exemplo()
    carregar(motor, original)
    lida = ler_transacoes(motor)

    assert list(lida.columns) == ["data", "mes", "descricao", "valor",
                                  "categoria", "tipo", "origem", "arquivo"]
    assert isinstance(lida.iloc[0]["data"], date)
    assert lida["valor"].sum() == pytest.approx(original["valor"].sum())
    assert sorted(lida["categoria"]) == sorted(original["categoria"])


def test_valores_com_centavos_sao_preservados(motor):
    linhas = transformar(tabela([
        (date(2026, 12, 3), "Supermercado Central", -312.80, "conta", "a.csv"),
        (date(2026, 12, 4), "Padaria Pão Quente", -0.10, "conta", "a.csv"),
    ]), REGRAS)
    carregar(motor, linhas)
    assert sorted(ler_transacoes(motor)["valor"]) == [-312.80, -0.10]


def test_banco_vazio_devolve_tabela_vazia(motor):
    assert ler_transacoes(motor).empty
