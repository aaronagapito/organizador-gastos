"""
Permite rodar o organizador pela linha de comando:

    python -m organizador dados/exemplo
"""

import sys

from organizador.extracao import ler_pasta


def main():
    pasta = sys.argv[1] if len(sys.argv) > 1 else "dados/exemplo"
    transacoes = ler_pasta(pasta)

    entradas = transacoes[transacoes["valor"] > 0]["valor"].sum()
    saidas = transacoes[transacoes["valor"] < 0]["valor"].sum()

    print(f"Transações lidas: {len(transacoes)}")
    print(f"Período: {transacoes['data'].min()} a {transacoes['data'].max()}")
    print(f"Por origem: {transacoes['origem'].value_counts().to_dict()}")
    print(f"Entradas: R$ {entradas:,.2f}")
    print(f"Saídas:   R$ {saidas:,.2f}")
    print()
    print(transacoes.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
