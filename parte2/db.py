"""Conexao com o MongoDB e execucao de operacoes em transacao."""
import json
import os
from datetime import datetime

from bson import ObjectId
from pymongo import MongoClient


def conectar():
    cliente = MongoClient(
        host=os.environ["MONGO_HOST"],
        port=int(os.environ.get("MONGO_PORT", "27017")),
        username=os.environ["MONGO_USER"],
        password=os.environ["MONGO_PASSWORD"],
        authSource="admin",
        directConnection=True,
        serverSelectionTimeoutMS=10000,
        tz_aware=True,
    )
    cliente.admin.command("ping")
    return cliente, cliente[os.environ.get("MONGO_DB", "universidade")]


def legivel(valor):
    """Converte tipos do BSON para exibicao."""
    if isinstance(valor, dict):
        return {k: legivel(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [legivel(v) for v in valor]
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, ObjectId):
        return str(valor)
    if isinstance(valor, int) and not isinstance(valor, bool):
        return int(valor)
    return valor


class Operacao:
    """Executa comandos dentro de uma sessao e registra o que foi enviado."""

    def __init__(self, db, sessao):
        self.db, self.sessao, self.comandos = db, sessao, []

    def _registrar(self, colecao, comando, *argumentos):
        partes = []
        for a in argumentos:
            a = legivel(a)
            if isinstance(a, dict):
                a = {k: ("***" if k == "senha" else v) for k, v in a.items()}
                if "$set" in a and "senha" in a["$set"]:
                    a["$set"]["senha"] = "***"
            partes.append(json.dumps(a, ensure_ascii=False))
        self.comandos.append(f"db.{colecao}.{comando}({', '.join(partes)})")

    def inserir(self, colecao, documento):
        self._registrar(colecao, "insertOne", documento)
        self.db[colecao].insert_one(dict(documento), session=self.sessao)
        return 1

    def atualizar(self, colecao, filtro, mudanca):
        self._registrar(colecao, "updateMany", filtro, mudanca)
        return self.db[colecao].update_many(
            filtro, mudanca, session=self.sessao).matched_count

    def remover(self, colecao, filtro):
        self._registrar(colecao, "deleteOne", filtro)
        return self.db[colecao].delete_one(filtro, session=self.sessao).deleted_count


def executar(cliente, db, acao):
    """Roda acao(op) em uma transacao.

    acao devolve (observar, principal): observar e uma lista de tuplas
    (colecao, filtro) e principal e a funcao que altera o banco. As consultas
    sao feitas antes e depois, na mesma transacao.
    """
    def transacao(sessao):
        op = Operacao(db, sessao)
        observar, principal = acao(op)

        def fotografar():
            return [(colecao, [legivel(d) for d in db[colecao].find(
                filtro, {"senha": 0} if colecao == "usuario" else None,
                session=sessao)]) for colecao, filtro in observar]

        antes = fotografar()
        afetados = principal()
        return {"comandos": op.comandos, "afetados": afetados,
                "antes": antes, "depois": fotografar()}

    with cliente.start_session() as sessao:
        return sessao.with_transaction(transacao)
