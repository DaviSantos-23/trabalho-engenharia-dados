"""Copia todas as tabelas do PostgreSQL para o MongoDB.

Uso: python migrar.py             (banco MongoDB vazio)
     python migrar.py --recriar   (APAGA as colecoes e copia de novo)
"""
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
from bson.int64 import Int64
from psycopg.rows import dict_row

from db import conectar
from esquema import VALIDADORES, criar_estrutura

CONSULTAS = {
    "usuario": "SELECT cpf AS _id, nome, data_nascimento, email, telefone, login, senha "
               "FROM universidade.usuario",
    "departamento": "SELECT cod_depto AS _id, nome, chefe::text, orcamento, comissal "
                    "FROM universidade.departamento",
    "professor": "SELECT mat_professor::text AS _id, cpf, departamento, formacao::text, "
                 "data_admissao, tipo_jornada_trabalho::text, salario "
                 "FROM universidade.professor",
    "curso": "SELECT idcurso AS _id, nome, grau::text, turno::text, campus, nivel::text "
             "FROM universidade.curso",
    "estudante": "SELECT mat_estudante::text AS _id, cpf, mc, ano_ingresso "
                 "FROM universidade.estudante",
    "vinculo": "SELECT idvinculo AS _id, mat_estudante::text, curso, data_entrada, "
               "status::text, data_saida FROM universidade.vinculo",
    "projeto": "SELECT id_projeto AS _id, descricao FROM universidade.projeto",
    "plano": "SELECT id_projeto, mat_professor::text, mat_estudante::text, ano "
             "FROM universidade.plano",
    "disciplina": "SELECT cod_disc AS _id, nome, pre_req, creditos, depto_responsavel "
                  "FROM universidade.disciplina",
    "semestre": "SELECT ano, semestre, data_inicio, data_fom FROM universidade.semestre",
    "sala": "SELECT id_sala AS _id, descricao FROM universidade.sala",
    "horario": "SELECT id_horario AS _id, dia, slot FROM universidade.horario",
    "turma": "SELECT id_turma AS _id, cod_disc, numero, ano, semestre FROM universidade.turma",
}
EMBUTIDAS = {
    "leciona": "SELECT id_turma, mat_professor::text FROM universidade.leciona",
    "cursa": "SELECT id_turma, mat_estudante::text, nota FROM universidade.cursa",
    "alocacao": "SELECT id_turma, id_horario, id_sala FROM universidade.alocacao",
}


def converter(colecao, linha):
    doc = {}
    for campo, valor in linha.items():
        if campo == "cpf" or (colecao == "usuario" and campo == "_id"):
            valor = None if valor is None else Int64(int(valor))
        elif isinstance(valor, Decimal):
            valor = int(valor)
        elif hasattr(valor, "year"):
            valor = datetime(valor.year, valor.month, valor.day, tzinfo=timezone.utc)
        doc[campo] = valor
    return doc


def ler_postgres():
    with psycopg.connect(
            host=os.environ["DB_HOST"], port=os.environ.get("DB_PORT", "5432"),
            dbname=os.environ.get("DB_NAME", "universidade"),
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
            sslmode=os.environ.get("DB_SSLMODE", "require"),
            row_factory=dict_row) as conn:
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ  # foto consistente
        dados = {n: [converter(n, l) for l in conn.execute(sql)]
                 for n, sql in CONSULTAS.items()}
        embutidas = {n: conn.execute(sql).fetchall() for n, sql in EMBUTIDAS.items()}
    return dados, embutidas


def embutir(turmas, embutidas):
    por_id = {t["_id"]: t for t in turmas}
    for t in turmas:
        t.update(professores=[], matriculas=[], alocacoes=[])
    for l in embutidas["leciona"]:
        por_id[l["id_turma"]]["professores"].append(l["mat_professor"])
    for l in embutidas["cursa"]:
        por_id[l["id_turma"]]["matriculas"].append(
            {"mat_estudante": l["mat_estudante"], "nota": l["nota"]})
    for l in embutidas["alocacao"]:
        if l["id_turma"] not in por_id:  # alocacao nao tem chave estrangeira no SQL
            raise SystemExit(f"alocacao aponta para turma inexistente: {l['id_turma']}")
        por_id[l["id_turma"]]["alocacoes"].append(
            {"id_horario": l["id_horario"], "id_sala": l["id_sala"]})


def main():
    dados, embutidas = ler_postgres()
    embutir(dados["turma"], embutidas)
    _, db = conectar()

    existentes = set(db.list_collection_names()) & (set(VALIDADORES) | {"contadores"})
    if existentes:
        if "--recriar" not in sys.argv:
            raise SystemExit("O MongoDB já tem dados. Use --recriar para APAGAR e copiar de novo.")
        for nome in existentes:
            db.drop_collection(nome)

    criar_estrutura(db)
    for nome, documentos in dados.items():
        if documentos:
            db[nome].insert_many(documentos)
    for nome in ("curso", "vinculo"):
        maior = max((d["_id"] for d in dados[nome]), default=0)
        db.contadores.insert_one({"_id": nome, "valor": maior})

    # Conferencia
    campos = {"leciona": "professores", "cursa": "matriculas", "alocacao": "alocacoes"}
    print(f"{'tabela':14}{'PostgreSQL':>12}{'MongoDB':>10}  destino")
    certo = True
    for nome in sorted([*dados, *embutidas]):
        if nome in campos:
            origem = len(embutidas[nome])
            total = list(db.turma.aggregate([{"$group": {
                "_id": None, "n": {"$sum": {"$size": f"${campos[nome]}"}}}}]))
            destino, onde = (total[0]["n"] if total else 0), f"turma.{campos[nome]}"
        else:
            origem, destino, onde = len(dados[nome]), db[nome].count_documents({}), nome
        certo &= origem == destino
        print(f"{nome:14}{origem:>12}{destino:>10}  {onde}")
    print("Migração concluída sem diferenças." if certo else "ATENÇÃO: há diferenças.")


if __name__ == "__main__":
    main()
