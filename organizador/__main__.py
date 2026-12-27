"""
Permite rodar o organizador pela linha de comando:

    python -m organizador dados/exemplo
"""

import sys

from organizador.extracao import ler_pasta
from organizador.transformacao import gastos_por_categoria, transformar


def formatar_reais(valor):
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def main():
    pasta = sys.argv[1] if len(sys.argv) > 1 else "dados/exemplo"
    transacoes = transformar(ler_pasta(pasta))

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


if __name__ == "__main__":
    main()
