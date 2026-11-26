"""CRUD de usuario, estudante, vinculo e curso.

O MongoDB nao tem chave estrangeira: as verificacoes de referencia e as acoes
ON DELETE do esquema relacional sao feitas aqui, dentro de transacoes.
"""
import hashlib
from datetime import datetime, timezone

from bson.int64 import Int64
from pymongo import ReturnDocument

from db import executar, legivel


class ViolacaoReferencial(Exception):
    pass


def data(valor):
    return None if valor is None else datetime(
        valor.year, valor.month, valor.day, tzinfo=timezone.utc)


def cpf_bson(valor):
    return None if valor is None else Int64(valor)


def md5(senha):
    return hashlib.md5(senha.encode()).hexdigest() if senha else None


def exigir(op, colecao, chave):
    """Integridade referencial: o documento referenciado precisa existir."""
    if chave is not None and not op.db[colecao].find_one({"_id": chave}, session=op.sessao):
        raise ViolacaoReferencial(f"Não existe documento em {colecao} com _id = {chave}.")


def proximo_id(op, nome):
    contador = op.db.contadores.find_one_and_update(
        {"_id": nome}, {"$inc": {"valor": 1}}, upsert=True,
        return_document=ReturnDocument.AFTER, session=op.sessao)
    return contador["valor"]


def ids(op, colecao, filtro):
    return [d["_id"] for d in op.db[colecao].find(filtro, {"_id": 1}, session=op.sessao)]


def listar(db, colecao):
    projecao = {"senha": 0} if colecao == "usuario" else None
    return [legivel(d) for d in db[colecao].find({}, projecao).sort("_id", 1)]


# ---------------------------------------------------------------- usuario
def _usuario(d):
    return {"nome": d["nome"], "data_nascimento": data(d["data_nascimento"]),
            "email": d["email"], "telefone": d["telefone"], "login": d["login"]}


def inserir_usuario(cliente, db, d):
    def acao(op):
        doc = {"_id": cpf_bson(d["cpf"]), **_usuario(d), "senha": md5(d["senha"])}
        return [("usuario", {"_id": doc["_id"]})], lambda: op.inserir("usuario", doc)
    return executar(cliente, db, acao)


def atualizar_usuario(cliente, db, d):
    def acao(op):
        filtro = {"_id": cpf_bson(d["cpf"])}
        novos = _usuario(d)
        if d["senha"]:
            novos["senha"] = md5(d["senha"])
        return [("usuario", filtro)], lambda: op.atualizar("usuario", filtro, {"$set": novos})
    return executar(cliente, db, acao)


def remover_usuario(cliente, db, cpf):
    def acao(op):
        cpf_ = cpf_bson(cpf)
        profs = ids(op, "professor", {"cpf": cpf_})
        alunos = ids(op, "estudante", {"cpf": cpf_})

        def principal():
            # ON DELETE SET NULL
            op.atualizar("professor", {"cpf": cpf_}, {"$set": {"cpf": None}})
            op.atualizar("estudante", {"cpf": cpf_}, {"$set": {"cpf": None}})
            return op.remover("usuario", {"_id": cpf_})

        return [("usuario", {"_id": cpf_}),
                ("professor", {"_id": {"$in": profs}}),
                ("estudante", {"_id": {"$in": alunos}})], principal
    return executar(cliente, db, acao)


# ---------------------------------------------------------------- estudante
def _estudante(d):
    return {"cpf": cpf_bson(d["cpf"]), "mc": d["mc"], "ano_ingresso": d["ano_ingresso"]}


def inserir_estudante(cliente, db, d):
    def acao(op):
        doc = {"_id": d["mat_estudante"], **_estudante(d)}

        def principal():
            exigir(op, "usuario", doc["cpf"])
            return op.inserir("estudante", doc)

        return [("estudante", {"_id": doc["_id"]})], principal
    return executar(cliente, db, acao)


def atualizar_estudante(cliente, db, d):
    def acao(op):
        filtro = {"_id": d["mat_estudante"]}
        novos = _estudante(d)

        def principal():
            exigir(op, "usuario", novos["cpf"])
            return op.atualizar("estudante", filtro, {"$set": novos})

        return [("estudante", filtro)], principal
    return executar(cliente, db, acao)


def remover_estudante(cliente, db, mat):
    def acao(op):
        vinculos = ids(op, "vinculo", {"mat_estudante": mat})
        turmas = ids(op, "turma", {"matriculas.mat_estudante": mat})

        def principal():
            # plano.mat_estudante faz parte da chave primaria e nao aceita nulo
            if op.db.plano.find_one({"mat_estudante": mat}, session=op.sessao):
                raise ViolacaoReferencial(
                    f"O estudante {mat} tem plano. Como mat_estudante é parte da chave "
                    "de plano, a remoção é recusada (como no PostgreSQL).")
            op.atualizar("vinculo", {"mat_estudante": mat},
                         {"$set": {"mat_estudante": None}})          # SET NULL
            op.atualizar("turma", {"matriculas.mat_estudante": mat},
                         {"$pull": {"matriculas": {"mat_estudante": mat}}})  # CASCADE
            return op.remover("estudante", {"_id": mat})

        return [("estudante", {"_id": mat}), ("vinculo", {"_id": {"$in": vinculos}}),
                ("turma", {"_id": {"$in": turmas}})], principal
    return executar(cliente, db, acao)


# ---------------------------------------------------------------- curso
def inserir_curso(cliente, db, d):
    def acao(op):
        novo = proximo_id(op, "curso")
        return [("curso", {"_id": novo})], lambda: op.inserir("curso", {"_id": novo, **d})
    return executar(cliente, db, acao)


def atualizar_curso(cliente, db, ident, d):
    def acao(op):
        filtro = {"_id": ident}
        return [("curso", filtro)], lambda: op.atualizar("curso", filtro, {"$set": d})
    return executar(cliente, db, acao)


def remover_curso(cliente, db, ident):
    def acao(op):
        vinculos = ids(op, "vinculo", {"curso": ident})

        def principal():
            op.atualizar("vinculo", {"curso": ident}, {"$set": {"curso": None}})  # SET NULL
            return op.remover("curso", {"_id": ident})

        return [("curso", {"_id": ident}), ("vinculo", {"_id": {"$in": vinculos}})], principal
    return executar(cliente, db, acao)


# ---------------------------------------------------------------- vinculo
def _vinculo(d):
    return {**d, "data_entrada": data(d["data_entrada"]),
            "data_saida": data(d["data_saida"])}


def _referencias_vinculo(op, d):
    exigir(op, "estudante", d["mat_estudante"])
    exigir(op, "curso", d["curso"])


def inserir_vinculo(cliente, db, d):
    def acao(op):
        novo = proximo_id(op, "vinculo")
        doc = {"_id": novo, **_vinculo(d)}

        def principal():
            _referencias_vinculo(op, doc)
            return op.inserir("vinculo", doc)

        return [("vinculo", {"_id": novo})], principal
    return executar(cliente, db, acao)


def atualizar_vinculo(cliente, db, ident, d):
    def acao(op):
        filtro = {"_id": ident}
        novos = _vinculo(d)

        def principal():
            _referencias_vinculo(op, novos)
            return op.atualizar("vinculo", filtro, {"$set": novos})

        return [("vinculo", filtro)], principal
    return executar(cliente, db, acao)


def remover_vinculo(cliente, db, ident):
    def acao(op):
        filtro = {"_id": ident}
        return [("vinculo", filtro)], lambda: op.remover("vinculo", filtro)
    return executar(cliente, db, acao)
