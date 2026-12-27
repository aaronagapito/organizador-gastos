"""
Etapa de CARGA do pipeline (o "L" de ETL, do inglês "load").

Grava as transações transformadas em um banco de dados relacional e permite
importar novos arquivos sem duplicar o que já foi gravado (carga incremental).

O mesmo código funciona com dois bancos, escolhidos pela variável de ambiente
DATABASE_URL:

    SQLite (padrão, um arquivo local, sem instalação):
        sqlite:///dados/organizador.db

    PostgreSQL:
        postgresql+psycopg://usuario:senha@localhost:5432/organizador

Como a carga é incremental:
    Cada transação recebe uma "chave", calculada a partir da data, da descrição
    normalizada, do valor, da origem e do número de ocorrência (para diferenciar
    duas compras iguais no mesmo dia). A chave é única no banco: se o mesmo
    extrato for importado de novo, as transações já gravadas são ignoradas.
"""

import hashlib
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy import (
    Column, Date, DateTime, Integer, MetaData, Numeric, String, Table,
    create_engine, select,
)

from organizador.transformacao import normalizar_texto

URL_PADRAO = "sqlite:///dados/organizador.db"

metadata = MetaData()

transacoes = Table(
    "transacoes",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("chave", String(64), nullable=False, unique=True),
    Column("data", Date, nullable=False, index=True),
    Column("mes", String(7), nullable=False, index=True),
    Column("descricao", String(200), nullable=False),
    Column("valor", Numeric(12, 2), nullable=False),
    Column("categoria", String(50), nullable=False),
    Column("tipo", String(20), nullable=False),
    Column("origem", String(10), nullable=False),
    Column("arquivo", String(200), nullable=False),
    Column("importado_em", DateTime, nullable=False),
)


def conectar(url=None):
    """
    Cria a conexão com o banco. Ordem de prioridade da URL:
    o parâmetro, a variável de ambiente DATABASE_URL e, por fim, o SQLite padrão.
    """
    if url is None:
        url = os.environ.get("DATABASE_URL", URL_PADRAO)
    if url.startswith("sqlite:///"):
        # cria a pasta do arquivo SQLite, se ainda não existir
        Path(url.replace("sqlite:///", "")).parent.mkdir(parents=True, exist_ok=True)
    motor = create_engine(url)
    metadata.create_all(motor)  # cria a tabela, se ainda não existir
    return motor


def gerar_chaves(tabela):
    """Calcula a chave única de cada transação (um código de 64 caracteres)."""
    tabela = tabela.copy()
    tabela["texto"] = tabela["descricao"].apply(normalizar_texto)
    campos = ["data", "texto", "valor", "origem"]
    tabela["ocorrencia"] = tabela.groupby(campos).cumcount()

    chaves = []
    for _, linha in tabela.iterrows():
        partes = [str(linha["data"]), linha["texto"], f"{linha['valor']:.2f}",
                  linha["origem"], str(linha["ocorrencia"])]
        chaves.append(hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest())
    return chaves


def carregar(motor, tabela):
    """
    Grava no banco as transações que ainda não existem.
    Devolve um par (inseridas, ignoradas).
    """
    tabela = tabela.copy()
    tabela["chave"] = gerar_chaves(tabela)

    with motor.begin() as conexao:
        existentes = set(conexao.execute(select(transacoes.c.chave)).scalars())
        novas = tabela[~tabela["chave"].isin(existentes)]

        agora = datetime.now()
        registros = []
        for _, linha in novas.iterrows():
            registros.append({
                "chave": linha["chave"],
                "data": linha["data"],
                "mes": linha["mes"],
                "descricao": linha["descricao"],
                "valor": Decimal(f"{linha['valor']:.2f}"),
                "categoria": linha["categoria"],
                "tipo": linha["tipo"],
                "origem": linha["origem"],
                "arquivo": linha["arquivo"],
                "importado_em": agora,
            })
        if registros:
            conexao.execute(transacoes.insert(), registros)

    return len(novas), len(tabela) - len(novas)


def ler_transacoes(motor):
    """Lê todas as transações gravadas, ordenadas por data, em uma tabela do pandas."""
    consulta = select(
        transacoes.c.data, transacoes.c.mes, transacoes.c.descricao, transacoes.c.valor,
        transacoes.c.categoria, transacoes.c.tipo, transacoes.c.origem, transacoes.c.arquivo,
    ).order_by(transacoes.c.data, transacoes.c.id)

    with motor.connect() as conexao:
        linhas = conexao.execute(consulta).mappings().all()

    tabela = pd.DataFrame(linhas, columns=["data", "mes", "descricao", "valor",
                                           "categoria", "tipo", "origem", "arquivo"])
    tabela["valor"] = tabela["valor"].astype(float)
    return tabela
