"""Conexao com o PostgreSQL e execucao de operacoes com registro do efeito."""
import os

import psycopg
from psycopg.rows import dict_row


def conectar():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("DB_NAME", "universidade"),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode=os.environ.get("DB_SSLMODE", "require"),
        connect_timeout=10,
        autocommit=True,
        row_factory=dict_row,
    )


def consultar(conn, sql, params=None):
    return conn.execute(sql, params).fetchall()


def executar(conn, operacao, observar):
    """Executa a operacao em uma transacao, lendo o banco antes e depois.

    operacao: tupla (sql, params)
    observar: lista de tuplas (titulo, sql, params) com as consultas do efeito
    """
    def fotografar():
        return [(titulo, consultar(conn, sql, params)) for titulo, sql, params in observar]

    sql, params = operacao
    with conn.transaction():
        antes = fotografar()
        linhas = conn.execute(sql, params).rowcount
        depois = fotografar()
    return {"sql": sql, "linhas": linhas, "antes": antes, "depois": depois}
