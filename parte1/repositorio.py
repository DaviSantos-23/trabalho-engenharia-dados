"""SQL do CRUD de usuario, professor, turma e leciona."""
from db import consultar, executar

# ---------------------------------------------------------------- consultas
SEL_USUARIO = """
SELECT cpf::text AS cpf, nome, data_nascimento,
       array_to_string(email, ', ') AS email,
       array_to_string(telefone, ', ') AS telefone,
       login
FROM universidade.usuario
"""
SEL_PROFESSOR = """
SELECT p.mat_professor, p.cpf::text AS cpf, u.nome, p.departamento,
       p.formacao::text AS formacao, p.data_admissao,
       p.tipo_jornada_trabalho::text AS tipo_jornada_trabalho, p.salario
FROM universidade.professor p
LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
"""
SEL_TURMA = """
SELECT t.id_turma, t.cod_disc, d.nome AS disciplina, t.numero, t.ano, t.semestre
FROM universidade.turma t
JOIN universidade.disciplina d ON d.cod_disc = t.cod_disc
"""
SEL_LECIONA = """
SELECT l.id_turma, t.cod_disc, t.numero, t.ano, t.semestre,
       l.mat_professor, u.nome AS professor
FROM universidade.leciona l
JOIN universidade.turma t ON t.id_turma = l.id_turma
JOIN universidade.professor p ON p.mat_professor = l.mat_professor
LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
"""


def listar_usuarios(conn):
    return consultar(conn, SEL_USUARIO + " ORDER BY nome, cpf")


def listar_professores(conn):
    return consultar(conn, SEL_PROFESSOR + " ORDER BY u.nome, p.mat_professor")


def listar_turmas(conn):
    return consultar(conn, SEL_TURMA + " ORDER BY t.id_turma")


def listar_leciona(conn):
    return consultar(conn, SEL_LECIONA + " ORDER BY l.id_turma, l.mat_professor")


def valores_enum(conn, tipo):
    linhas = consultar(
        conn, f"SELECT unnest(enum_range(NULL::universidade.{tipo}))::text AS v")
    return [linha["v"] for linha in linhas]


def listar_departamentos(conn):
    return consultar(
        conn, "SELECT cod_depto, nome FROM universidade.departamento ORDER BY cod_depto")


def listar_disciplinas(conn):
    return consultar(
        conn, "SELECT cod_disc, nome FROM universidade.disciplina ORDER BY cod_disc")


def listar_semestres(conn):
    return consultar(
        conn, "SELECT ano, semestre FROM universidade.semestre ORDER BY ano, semestre")


def usuarios_sem_professor(conn):
    return consultar(conn, SEL_USUARIO + """
        WHERE cpf NOT IN (SELECT cpf FROM universidade.professor WHERE cpf IS NOT NULL)
        ORDER BY nome, cpf""")


# ---------------------------------------------------------------- usuario
def _ver_usuario(cpf):
    return ("usuario", SEL_USUARIO + " WHERE cpf = %(cpf)s::numeric", {"cpf": cpf})


def inserir_usuario(conn, d):
    sql = """
INSERT INTO universidade.usuario
    (cpf, nome, data_nascimento, email, telefone, login, senha)
VALUES
    (%(cpf)s::numeric, %(nome)s, %(data_nascimento)s, %(email)s::varchar[],
     %(telefone)s::varchar[], %(login)s, md5(%(senha)s::text))
"""
    return executar(conn, (sql, d), [_ver_usuario(d["cpf"])])


def atualizar_usuario(conn, d):
    # Senha em branco mantem a atual
    sql = """
UPDATE universidade.usuario
SET nome = %(nome)s,
    data_nascimento = %(data_nascimento)s,
    email = %(email)s::varchar[],
    telefone = %(telefone)s::varchar[],
    login = %(login)s,
    senha = COALESCE(md5(%(senha)s::text), senha)
WHERE cpf = %(cpf)s::numeric
"""
    return executar(conn, (sql, d), [_ver_usuario(d["cpf"])])


def remover_usuario(conn, cpf):
    # As chaves abaixo sao lidas antes, pois o cpf dos dependentes vira NULL
    profs = [r["m"] for r in consultar(
        conn, "SELECT mat_professor::text AS m FROM universidade.professor "
              "WHERE cpf = %s::numeric", [cpf])]
    alunos = [r["m"] for r in consultar(
        conn, "SELECT mat_estudante::text AS m FROM universidade.estudante "
              "WHERE cpf = %s::numeric", [cpf])]
    sql = "DELETE FROM universidade.usuario WHERE cpf = %(cpf)s::numeric"
    return executar(conn, (sql, {"cpf": cpf}), [
        _ver_usuario(cpf),
        ("professor (ON DELETE SET NULL)",
         "SELECT mat_professor, cpf::text AS cpf FROM universidade.professor "
         "WHERE mat_professor = ANY(%s::text[])", [profs]),
        ("estudante (ON DELETE SET NULL)",
         "SELECT mat_estudante, cpf::text AS cpf FROM universidade.estudante "
         "WHERE mat_estudante = ANY(%s::text[])", [alunos]),
    ])


# ---------------------------------------------------------------- professor
def _ver_professor(mat):
    return ("professor", SEL_PROFESSOR + " WHERE p.mat_professor = %(m)s", {"m": mat})


def inserir_professor(conn, d):
    sql = """
INSERT INTO universidade.professor
    (mat_professor, cpf, departamento, formacao, data_admissao,
     tipo_jornada_trabalho, salario)
VALUES
    (%(mat_professor)s, %(cpf)s::numeric, %(departamento)s,
     %(formacao)s::universidade.tipo_formacao, %(data_admissao)s,
     %(jornada)s::universidade.tipo_jornada, %(salario)s)
"""
    return executar(conn, (sql, d), [_ver_professor(d["mat_professor"])])


def atualizar_professor(conn, d):
    sql = """
UPDATE universidade.professor
SET departamento = %(departamento)s,
    formacao = %(formacao)s::universidade.tipo_formacao,
    data_admissao = %(data_admissao)s,
    tipo_jornada_trabalho = %(jornada)s::universidade.tipo_jornada,
    salario = %(salario)s
WHERE mat_professor = %(mat_professor)s
"""
    return executar(conn, (sql, d), [_ver_professor(d["mat_professor"])])


def remover_professor(conn, mat):
    deptos = [r["c"] for r in consultar(
        conn, "SELECT cod_depto AS c FROM universidade.departamento WHERE chefe = %s", [mat])]
    planos = consultar(
        conn, "SELECT mat_estudante::text AS m, ano FROM universidade.plano "
              "WHERE mat_professor = %s", [mat])
    sql = "DELETE FROM universidade.professor WHERE mat_professor = %(m)s"
    return executar(conn, (sql, {"m": mat}), [
        _ver_professor(mat),
        ("leciona (ON DELETE CASCADE)",
         "SELECT id_turma, mat_professor FROM universidade.leciona "
         "WHERE mat_professor = %s ORDER BY id_turma", [mat]),
        ("departamento chefiado (ON DELETE SET NULL)",
         "SELECT cod_depto, chefe FROM universidade.departamento "
         "WHERE cod_depto = ANY(%s::text[])", [deptos]),
        ("plano orientado (ON DELETE SET NULL)",
         "SELECT id_projeto, mat_professor, mat_estudante, ano FROM universidade.plano "
         "WHERE (mat_estudante::text, ano) IN "
         "(SELECT * FROM unnest(%s::text[], %s::int[])) ORDER BY mat_estudante",
         [[p["m"] for p in planos], [p["ano"] for p in planos]]),
    ])


# ---------------------------------------------------------------- turma
def _ver_turma_id(id_turma):
    return ("turma", SEL_TURMA + " WHERE t.id_turma = %(id)s", {"id": id_turma})


def inserir_turma(conn, d):
    # id_turma vem da sequencia universidade.seq_turma
    sql = """
INSERT INTO universidade.turma (cod_disc, numero, ano, semestre)
VALUES (%(cod_disc)s, %(numero)s, %(ano)s, %(semestre)s)
"""
    ver = ("turma", SEL_TURMA + """
        WHERE t.cod_disc = %(cod_disc)s AND t.numero = %(numero)s
          AND t.ano = %(ano)s AND t.semestre = %(semestre)s""", d)
    return executar(conn, (sql, d), [ver])


def atualizar_turma(conn, d):
    sql = """
UPDATE universidade.turma
SET cod_disc = %(cod_disc)s, numero = %(numero)s,
    ano = %(ano)s, semestre = %(semestre)s
WHERE id_turma = %(id_turma)s
"""
    return executar(conn, (sql, d), [_ver_turma_id(d["id_turma"])])


def remover_turma(conn, id_turma):
    sql = "DELETE FROM universidade.turma WHERE id_turma = %(id)s"
    return executar(conn, (sql, {"id": id_turma}), [
        _ver_turma_id(id_turma),
        ("leciona (ON DELETE CASCADE)",
         "SELECT id_turma, mat_professor FROM universidade.leciona WHERE id_turma = %s",
         [id_turma]),
        ("cursa (ON DELETE CASCADE)",
         "SELECT mat_estudante, id_turma, nota FROM universidade.cursa "
         "WHERE id_turma = %s ORDER BY mat_estudante", [id_turma]),
    ])


# ---------------------------------------------------------------- leciona
def _ver_leciona(*pares):
    return ("leciona", SEL_LECIONA + """
        WHERE (l.id_turma, l.mat_professor::text) IN
              (SELECT * FROM unnest(%s::int[], %s::text[]))
        ORDER BY l.id_turma, l.mat_professor""",
            [[p[0] for p in pares], [p[1] for p in pares]])


def inserir_leciona(conn, id_turma, mat):
    sql = """
INSERT INTO universidade.leciona (id_turma, mat_professor)
VALUES (%(id_turma)s, %(mat)s)
"""
    return executar(conn, (sql, {"id_turma": id_turma, "mat": mat}),
                    [_ver_leciona((id_turma, mat))])


def atualizar_leciona(conn, antigo, novo):
    sql = """
UPDATE universidade.leciona
SET id_turma = %(nova_turma)s, mat_professor = %(nova_mat)s
WHERE id_turma = %(turma)s AND mat_professor = %(mat)s
"""
    params = {"turma": antigo[0], "mat": antigo[1],
              "nova_turma": novo[0], "nova_mat": novo[1]}
    return executar(conn, (sql, params), [_ver_leciona(antigo, novo)])


def remover_leciona(conn, id_turma, mat):
    sql = """
DELETE FROM universidade.leciona
WHERE id_turma = %(id_turma)s AND mat_professor = %(mat)s
"""
    return executar(conn, (sql, {"id_turma": id_turma, "mat": mat}),
                    [_ver_leciona((id_turma, mat))])
