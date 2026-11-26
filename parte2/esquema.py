"""Projeto logico no MongoDB: validadores e indices de cada colecao.

leciona, cursa e alocacao sao vetores dentro de turma
(professores, matriculas e alocacoes).
"""


def texto(tamanho, nulo=True):
    return {"bsonType": ["string", "null"] if nulo else "string", "maxLength": tamanho}


def tipo(nome, nulo=True, **regras):
    return {"bsonType": [nome, "null"] if nulo else nome, **regras}


def enum(*valores, nulo=True):
    return {"enum": list(valores) + ([None] if nulo else [])}


def lista(item):
    return {"bsonType": ["array", "null"], "items": item}


def objeto(propriedades, obrigatorios):
    return {"bsonType": "object", "additionalProperties": False,
            "required": obrigatorios, "properties": propriedades}


def sem_repeticao(campo):
    return {"$eq": [{"$size": campo}, {"$size": {"$setUnion": [campo, []]}}]}


def validador(propriedades, obrigatorios=(), expressao=None):
    esquema = {"$jsonSchema": objeto(propriedades, ["_id", *obrigatorios])}
    return {"$and": [esquema, {"$expr": expressao}]} if expressao else esquema


FORMACOES = ("Graduação", "Especialização", "Mestrado", "Doutorado")
JORNADAS = ("20h", "40h", "DE")
GRAUS = ("Bacharelado", "Licenciatura Plena")
NIVEIS = ("Graduação", "Mestrado", "Doutorado", "Lato")
TURNOS = ("Matutino", "Vespertino", "Noturno", "Turno Indefinido")
STATUS = ("Ativo", "Cancelada", "Formando", "Graduado")

MAT = texto(7)
MAT_OBRIGATORIA = texto(7, nulo=False)
INTEIRO = tipo("int")
CHAVE_INT = tipo("int", nulo=False)
CPF = tipo("long", minimum=0, maximum=9999999999999)

VALIDADORES = {
    "usuario": validador({
        "_id": tipo("long", False, minimum=0, maximum=9999999999999),
        "nome": texto(100, nulo=False), "data_nascimento": tipo("date"),
        "email": lista({"bsonType": "string"}), "telefone": lista({"bsonType": "string"}),
        "login": texto(45), "senha": texto(32)}, ["nome"]),
    "departamento": validador({
        "_id": texto(5, nulo=False), "nome": texto(50, nulo=False), "chefe": MAT,
        "orcamento": tipo("double", minimum=0, exclusiveMinimum=True),
        "comissal": tipo("double")}, ["nome"]),
    "professor": validador({
        "_id": MAT_OBRIGATORIA, "cpf": CPF, "departamento": texto(5),
        "formacao": enum(*FORMACOES), "data_admissao": tipo("date"),
        "tipo_jornada_trabalho": enum(*JORNADAS), "salario": tipo("double")}),
    "curso": validador({
        "_id": CHAVE_INT, "nome": texto(100, nulo=False), "grau": enum(*GRAUS),
        "turno": enum(*TURNOS, nulo=False), "campus": texto(100),
        "nivel": enum(*NIVEIS)}, ["nome", "turno"]),
    "estudante": validador({
        "_id": MAT_OBRIGATORIA, "cpf": CPF,
        "mc": tipo("int", minimum=-99, maximum=99), "ano_ingresso": INTEIRO}),
    "vinculo": validador({
        "_id": CHAVE_INT, "mat_estudante": MAT, "curso": INTEIRO,
        "data_entrada": tipo("date"), "status": enum(*STATUS),
        "data_saida": tipo("date")}),
    "projeto": validador({"_id": CHAVE_INT, "descricao": tipo("string")}),
    "plano": validador({
        "_id": {"bsonType": "objectId"}, "id_projeto": INTEIRO, "mat_professor": MAT,
        "mat_estudante": MAT_OBRIGATORIA, "ano": CHAVE_INT}, ["mat_estudante", "ano"]),
    "disciplina": validador({
        "_id": texto(8, nulo=False), "nome": texto(40, nulo=False), "pre_req": texto(8),
        "creditos": tipo("int", minimum=1, maximum=11),
        "depto_responsavel": texto(5)}, ["nome"]),
    "semestre": validador({
        "_id": {"bsonType": "objectId"}, "ano": CHAVE_INT, "semestre": CHAVE_INT,
        "data_inicio": tipo("date"), "data_fom": tipo("date")}, ["ano", "semestre"]),
    "sala": validador({"_id": CHAVE_INT, "descricao": tipo("string")}),
    "horario": validador({
        "_id": CHAVE_INT, "dia": texto(15, nulo=False),
        "slot": CHAVE_INT}, ["dia", "slot"]),
    "turma": validador(
        {"_id": CHAVE_INT, "cod_disc": texto(8, nulo=False), "numero": INTEIRO,
         "ano": INTEIRO, "semestre": INTEIRO,
         "professores": {"bsonType": "array", "items": MAT_OBRIGATORIA},
         "matriculas": {"bsonType": "array", "items": objeto(
             {"mat_estudante": MAT_OBRIGATORIA, "nota": tipo("double")},
             ["mat_estudante"])},
         "alocacoes": {"bsonType": "array", "items": objeto(
             {"id_horario": CHAVE_INT, "id_sala": INTEIRO}, ["id_horario"])}},
        ["cod_disc", "professores", "matriculas", "alocacoes"],
        {"$and": [sem_repeticao("$professores"),
                  sem_repeticao("$matriculas.mat_estudante"),
                  sem_repeticao("$alocacoes.id_horario")]}),
}


def _tipos(**campos):
    return {campo: {"$type": t} for campo, t in campos.items()}


# (colecao, campos, filtro parcial). O filtro imita o UNIQUE do SQL, que ignora nulos.
INDICES_UNICOS = [
    ("usuario", ["login"], _tipos(login="string")),
    ("professor", ["cpf"], _tipos(cpf="long")),
    ("estudante", ["cpf"], _tipos(cpf="long")),
    ("curso", ["nome", "turno", "campus", "nivel"], _tipos(campus="string", nivel="string")),
    ("plano", ["mat_estudante", "ano"], None),
    ("semestre", ["ano", "semestre"], None),
    ("turma", ["cod_disc", "numero", "semestre", "ano"],
     _tipos(numero="int", semestre="int", ano="int")),
    ("turma", ["alocacoes.id_horario", "alocacoes.id_sala"],
     {"alocacoes.id_sala": {"$type": "int"}}),
]


def criar_estrutura(db):
    for nome, regra in VALIDADORES.items():
        db.create_collection(nome, validator=regra,
                             validationLevel="strict", validationAction="error")
    for colecao, campos, filtro in INDICES_UNICOS:
        opcoes = {"partialFilterExpression": filtro} if filtro else {}
        db[colecao].create_index([(c, 1) for c in campos], unique=True, **opcoes)
    db.create_collection("contadores")  # substitui as colunas SERIAL
