from datetime import date
from pathlib import Path

import pytest

from organizador.extracao import (
    ErroDeFormato,
    converter_valor_brasileiro,
    ler_arquivo,
    ler_extrato_conta,
    ler_fatura_cartao,
    ler_pasta,
)

PASTA_EXEMPLO = Path(__file__).parent.parent / "dados" / "exemplo"


def criar_arquivo(pasta, nome, conteudo):
    caminho = pasta / nome
    caminho.write_text(conteudo, encoding="utf-8")
    return caminho


# --------------------------------------------------------- valores brasileiros

@pytest.mark.parametrize("texto, esperado", [
    ("-950,00", -950.00),
    ("2.850,00", 2850.00),
    ("-1.234,56", -1234.56),
    ("R$ 10,50", 10.50),
    ("0,99", 0.99),
])
def test_converte_valor_no_padrao_brasileiro(texto, esperado):
    assert converter_valor_brasileiro(texto) == esperado


def test_valor_invalido_gera_erro():
    with pytest.raises(ErroDeFormato):
        converter_valor_brasileiro("abc")


# ------------------------------------------------------------ extrato da conta

def test_le_extrato_da_conta(tmp_path):
    caminho = criar_arquivo(tmp_path, "extrato.csv",
                            "Data;Descrição;Valor\n"
                            "03/11/2026; Aluguel Novembro ;-950,00\n"
                            "02/11/2026;Salário;2.850,00\n")
    tabela = ler_extrato_conta(caminho)

    assert len(tabela) == 2
    primeira = tabela.iloc[0]
    assert primeira["data"] == date(2026, 11, 3)
    assert primeira["descricao"] == "Aluguel Novembro"  # espaços removidos
    assert primeira["valor"] == -950.00
    assert primeira["origem"] == "conta"
    assert primeira["arquivo"] == "extrato.csv"
    assert tabela.iloc[1]["valor"] == 2850.00


# ----------------------------------------------------------- fatura do cartão

def test_fatura_inverte_o_sinal_compra_vira_saida_e_estorno_vira_entrada(tmp_path):
    caminho = criar_arquivo(tmp_path, "fatura.csv",
                            "date,title,amount\n"
                            "2026-11-05,Restaurante,74.50\n"
                            "2026-11-26,Estorno Loja,-159.90\n")
    tabela = ler_fatura_cartao(caminho)

    assert list(tabela["valor"]) == [-74.50, 159.90]
    assert tabela.iloc[0]["data"] == date(2026, 11, 5)
    assert set(tabela["origem"]) == {"cartao"}


# ------------------------------------------------------- detecção do formato

def test_detecta_o_formato_pelo_cabecalho(tmp_path):
    conta = criar_arquivo(tmp_path, "a.csv", "Data;Descrição;Valor\n01/12/2026;X;-1,00\n")
    cartao = criar_arquivo(tmp_path, "b.csv", "date,title,amount\n2026-12-01,Y,1.00\n")

    assert ler_arquivo(conta).iloc[0]["origem"] == "conta"
    assert ler_arquivo(cartao).iloc[0]["origem"] == "cartao"


def test_aceita_arquivo_salvo_com_bom_do_excel(tmp_path):
    caminho = criar_arquivo(tmp_path, "excel.csv", "\ufeffData;Descrição;Valor\n01/12/2026;X;-1,00\n")
    assert len(ler_arquivo(caminho)) == 1


def test_formato_desconhecido_gera_erro(tmp_path):
    caminho = criar_arquivo(tmp_path, "outro.csv", "dia,coisa,quanto\n1,2,3\n")
    with pytest.raises(ErroDeFormato, match="Formato não reconhecido"):
        ler_arquivo(caminho)


def test_data_invalida_gera_erro(tmp_path):
    caminho = criar_arquivo(tmp_path, "extrato.csv", "Data;Descrição;Valor\n2026-11-03;X;-1,00\n")
    with pytest.raises(ErroDeFormato, match="Data em formato inválido"):
        ler_extrato_conta(caminho)


def test_valor_invalido_na_fatura_gera_erro(tmp_path):
    caminho = criar_arquivo(tmp_path, "fatura.csv", "date,title,amount\n2026-11-05,X,abc\n")
    with pytest.raises(ErroDeFormato, match="Valor inválido"):
        ler_fatura_cartao(caminho)


# --------------------------------------------------------------- pasta inteira

def test_le_a_pasta_de_exemplo_e_junta_as_duas_origens():
    tabela = ler_pasta(PASTA_EXEMPLO)

    assert list(tabela.columns) == ["data", "descricao", "valor", "origem", "arquivo"]
    assert set(tabela["origem"]) == {"conta", "cartao"}
    assert len(tabela) == 28 + 26
    # ordenada por data
    assert list(tabela["data"]) == sorted(tabela["data"])


def test_pasta_sem_csv_gera_erro(tmp_path):
    with pytest.raises(FileNotFoundError):
        ler_pasta(tmp_path)
