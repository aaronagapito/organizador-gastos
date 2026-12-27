"""
Linha de comando do organizador.

    python -m organizador importar dados/exemplo   # extrai, transforma e grava no banco
    python -m organizador resumo                   # mostra o resumo do que está no banco

O banco usado é o da variável de ambiente DATABASE_URL
(padrão: arquivo SQLite em dados/organizador.db).
"""

import argparse

from organizador.carga import carregar, conectar, ler_transacoes
from organizador.extracao import ler_pasta
from organizador.transformacao import gastos_por_categoria, transformar


def formatar_reais(valor):
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def mostrar_resumo(transacoes):
    if transacoes.empty:
        print("Nenhuma transação no banco. Use: python -m organizador importar <pasta>")
        return

    receitas = transacoes[transacoes["tipo"] == "receita"]["valor"].sum()
    despesas = -transacoes[transacoes["tipo"] == "despesa"]["valor"].sum()
    transferencias = (transacoes["tipo"] == "transferencia").sum()

    print(f"Transações: {len(transacoes)}")
    print(f"Período: {transacoes['data'].min()} a {transacoes['data'].max()}")
    print(f"Receitas: {formatar_reais(receitas)}")
    print(f"Despesas: {formatar_reais(despesas)}")
    print(f"Saldo:    {formatar_reais(receitas - despesas)}")
    print(f"Transferências (fora do cálculo): {transferencias}")
    print()
    print("Gastos por categoria:")
    for categoria, valor in gastos_por_categoria(transacoes).items():
        print(f"  {categoria:<14} {formatar_reais(valor):>14}")


def comando_importar(pasta):
    motor = conectar()
    tabela = transformar(ler_pasta(pasta))
    inseridas, ignoradas = carregar(motor, tabela)
    print(f"Importação concluída: {inseridas} transações novas, {ignoradas} já existentes.")
    print()
    mostrar_resumo(ler_transacoes(motor))


def comando_resumo():
    mostrar_resumo(ler_transacoes(conectar()))


def main():
    parser = argparse.ArgumentParser(prog="python -m organizador",
                                     description="Organizador de gastos (pipeline ETL).")
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    importar = subcomandos.add_parser("importar", help="importa os arquivos .csv de uma pasta")
    importar.add_argument("pasta", help="pasta com os extratos e faturas")
    subcomandos.add_parser("resumo", help="mostra o resumo das transações do banco")

    argumentos = parser.parse_args()
    if argumentos.comando == "importar":
        comando_importar(argumentos.pasta)
    else:
        comando_resumo()


if __name__ == "__main__":
    main()
