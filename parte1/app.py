"""Parte 1 - CRUD relacional (usuario, professor, turma, leciona)."""
from datetime import date

import psycopg
import streamlit as st

import repositorio as repo
from db import conectar

DATA_MIN, DATA_MAX = date(1900, 1, 1), date(2100, 12, 31)
ABAS = ["Listar", "Inserir", "Atualizar", "Remover"]

MENSAGENS = {
    "23505": "Restrição de chave/unicidade: já existe um registro com esse valor.",
    "23503": "Restrição de integridade referencial.",
    "23502": "Restrição NOT NULL: há um campo obrigatório vazio.",
    "23514": "Restrição de verificação (CHECK) violada.",
    "22001": "Texto maior que o permitido pela coluna.",
}


# ---------------------------------------------------------------- apoio
def texto(valor):
    valor = (valor or "").strip()
    return valor or None


def lista(valor):
    itens = [v.strip() for v in (valor or "").split(",") if v.strip()]
    return itens or None


def indice(opcoes, valor):
    return opcoes.index(valor) if valor in opcoes else None


def tabela(linhas):
    if linhas:
        st.dataframe(linhas, hide_index=True)
    else:
        st.info("Nenhuma linha.")


def rodar(funcao, *args):
    """Executa uma operacao do repositorio e guarda o efeito para exibicao."""
    try:
        resultado = funcao(*args)
    except psycopg.Error as erro:
        st.error(MENSAGENS.get(erro.sqlstate, "O banco recusou a operação."))
        st.code(f"{erro.diag.message_primary}\n{erro.diag.message_detail or ''}")
        return
    st.session_state["efeito"] = resultado
    st.rerun()


def mostrar_efeito():
    efeito = st.session_state.get("efeito")
    if not efeito:
        return
    with st.container(border=True):
        st.subheader("Efeito da última operação")
        if efeito["linhas"]:
            st.success(f"Linhas afetadas diretamente: {efeito['linhas']}")
        else:
            st.warning("Nenhuma linha foi afetada.")
        st.code(efeito["sql"].strip(), language="sql")
        for nome, fotos in (("Antes", efeito["antes"]), ("Depois", efeito["depois"])):
            st.markdown(f"**{nome}**")
            for titulo, linhas in fotos:
                st.caption(titulo)
                tabela(linhas)
        if st.button("Fechar resultado"):
            del st.session_state["efeito"]
            st.rerun()


def escolher(rotulo, linhas, descrever, chave):
    """Selectbox sobre linhas do banco; devolve a linha escolhida ou None."""
    mapa = {descrever(linha): linha for linha in linhas}
    opcao = st.selectbox(rotulo, list(mapa), index=None, key=chave,
                         placeholder="Selecione")
    return mapa.get(opcao)


def confirmar_remocao(chave, aviso):
    st.warning(aviso)
    confirmado = st.checkbox("Confirmo a remoção", key=f"ok_{chave}")
    return st.button("Remover", type="primary", disabled=not confirmado, key=f"btn_{chave}")


def d_usuario(u):
    return f"{u['cpf']} - {u['nome']}"


def d_professor(p):
    return f"{p['mat_professor']} - {p['nome'] or '(sem usuário)'}"


def d_turma(t):
    return (f"{t['id_turma']} - {t['cod_disc']} turma {t['numero']} "
            f"({t['ano']}.{t['semestre']})")


def d_leciona(l):
    return (f"Turma {l['id_turma']} ({l['cod_disc']}) - "
            f"{l['mat_professor']} {l['professor'] or ''}")


# ---------------------------------------------------------------- usuario
def campos_usuario(u, chave):
    nome = st.text_input("Nome *", u.get("nome") or "", max_chars=100, key=f"{chave}n")
    nasc = st.date_input("Data de nascimento", u.get("data_nascimento"),
                         min_value=DATA_MIN, max_value=DATA_MAX,
                         format="DD/MM/YYYY", key=f"{chave}d")
    email = st.text_input("E-mails (separados por vírgula)", u.get("email") or "",
                          key=f"{chave}e")
    fone = st.text_input("Telefones (separados por vírgula)", u.get("telefone") or "",
                         key=f"{chave}t")
    login = st.text_input("Login (único)", u.get("login") or "", max_chars=45,
                          key=f"{chave}l")
    senha = st.text_input("Senha", type="password", key=f"{chave}s",
                          help="Gravada como MD5. Na atualização, vazio mantém a atual.")
    return {"nome": texto(nome), "data_nascimento": nasc, "email": lista(email),
            "telefone": lista(fone), "login": texto(login), "senha": senha or None}


def cpf_valido(cpf):
    return cpf.isascii() and cpf.isdigit() and len(cpf) <= 13


def tela_usuario(conn):
    usuarios = repo.listar_usuarios(conn)
    listar, inserir, atualizar, remover = st.tabs(ABAS)
    with listar:
        tabela(usuarios)
    with inserir, st.form("ins_usuario"):
        cpf = st.text_input("CPF (somente números) *", max_chars=13).strip()
        dados = campos_usuario({}, "iu")
        if st.form_submit_button("Inserir"):
            if cpf_valido(cpf):
                rodar(repo.inserir_usuario, conn, {"cpf": cpf, **dados})
            else:
                st.error("Informe um CPF numérico com até 13 dígitos.")
    with atualizar:
        u = escolher("Usuário", usuarios, d_usuario, "su")
        if u:
            with st.form(f"upd_usuario_{u['cpf']}"):
                dados = campos_usuario(u, f"uu{u['cpf']}")
                if st.form_submit_button("Salvar"):
                    rodar(repo.atualizar_usuario, conn, {"cpf": u["cpf"], **dados})
    with remover:
        u = escolher("Usuário", usuarios, d_usuario, "ru")
        if u and confirmar_remocao(
                f"u{u['cpf']}",
                "Professor e estudante ligados a este usuário ficam com CPF nulo."):
            rodar(repo.remover_usuario, conn, u["cpf"])


# ---------------------------------------------------------------- professor
def campos_professor(p, chave, deptos, formacoes, jornadas):
    codigos = [d["cod_depto"] for d in deptos]
    nomes = {d["cod_depto"]: f"{d['cod_depto']} - {d['nome']}" for d in deptos}
    depto = st.selectbox("Departamento", codigos, indice(codigos, p.get("departamento")),
                         format_func=nomes.get, placeholder="Nenhum", key=f"{chave}d")
    formacao = st.selectbox("Formação", formacoes, indice(formacoes, p.get("formacao")),
                            placeholder="Não informada", key=f"{chave}f")
    admissao = st.date_input("Data de admissão", p.get("data_admissao"),
                             min_value=DATA_MIN, max_value=DATA_MAX,
                             format="DD/MM/YYYY", key=f"{chave}a")
    jornada = st.selectbox("Jornada de trabalho", jornadas,
                           indice(jornadas, p.get("tipo_jornada_trabalho")),
                           placeholder="Não informada", key=f"{chave}j")
    salario = st.number_input("Salário", min_value=0.0, value=p.get("salario"),
                              step=100.0, key=f"{chave}s")
    return {"departamento": depto, "formacao": formacao, "data_admissao": admissao,
            "jornada": jornada, "salario": salario}


def tela_professor(conn):
    professores = repo.listar_professores(conn)
    opcoes = (repo.listar_departamentos(conn),
              repo.valores_enum(conn, "tipo_formacao"),
              repo.valores_enum(conn, "tipo_jornada"))
    listar, inserir, atualizar, remover = st.tabs(ABAS)
    with listar:
        tabela(professores)
    with inserir:
        st.caption("O usuário precisa estar cadastrado antes.")
        with st.form("ins_professor"):
            mat = st.text_input("Matrícula *", max_chars=7, placeholder="P1600")
            u = escolher("Usuário (CPF) *", repo.usuarios_sem_professor(conn),
                         d_usuario, "ipu")
            dados = campos_professor({}, "ip", *opcoes)
            if st.form_submit_button("Inserir"):
                if texto(mat) and u:
                    rodar(repo.inserir_professor, conn,
                          {"mat_professor": texto(mat), "cpf": u["cpf"], **dados})
                else:
                    st.error("Informe a matrícula e o usuário.")
    with atualizar:
        p = escolher("Professor", professores, d_professor, "sp")
        if p:
            mat = p["mat_professor"]
            with st.form(f"upd_professor_{mat}"):
                dados = campos_professor(p, f"up{mat}", *opcoes)
                if st.form_submit_button("Salvar"):
                    rodar(repo.atualizar_professor, conn, {"mat_professor": mat, **dados})
    with remover:
        p = escolher("Professor", professores, d_professor, "rp")
        if p and confirmar_remocao(
                f"p{p['mat_professor']}",
                "Os vínculos em leciona serão apagados; chefia e planos ficam nulos."):
            rodar(repo.remover_professor, conn, p["mat_professor"])


# ---------------------------------------------------------------- turma
def campos_turma(t, chave, disciplinas, semestres):
    codigos = [d["cod_disc"] for d in disciplinas]
    nomes = {d["cod_disc"]: f"{d['cod_disc']} - {d['nome']}" for d in disciplinas}
    periodos = [(s["ano"], s["semestre"]) for s in semestres]
    disc = st.selectbox("Disciplina *", codigos, indice(codigos, t.get("cod_disc")),
                        format_func=nomes.get, placeholder="Selecione", key=f"{chave}c")
    numero = st.number_input("Número da turma *", min_value=1, max_value=999,
                             value=t.get("numero") or 1, step=1, key=f"{chave}n")
    periodo = st.selectbox(
        "Semestre *", periodos,
        indice(periodos, (t.get("ano"), t.get("semestre"))),
        format_func=lambda s: f"{s[0]}.{s[1]}", placeholder="Selecione", key=f"{chave}s")
    if not disc or not periodo:
        return None
    return {"cod_disc": disc, "numero": numero, "ano": periodo[0], "semestre": periodo[1]}


def tela_turma(conn):
    turmas = repo.listar_turmas(conn)
    opcoes = (repo.listar_disciplinas(conn), repo.listar_semestres(conn))
    listar, inserir, atualizar, remover = st.tabs(ABAS)
    with listar:
        tabela(turmas)
    with inserir, st.form("ins_turma"):
        dados = campos_turma({}, "it", *opcoes)
        if st.form_submit_button("Inserir"):
            if dados:
                rodar(repo.inserir_turma, conn, dados)
            else:
                st.error("Selecione a disciplina e o semestre.")
    with atualizar:
        t = escolher("Turma", turmas, d_turma, "st")
        if t:
            ident = t["id_turma"]
            with st.form(f"upd_turma_{ident}"):
                dados = campos_turma(t, f"ut{ident}", *opcoes)
                if st.form_submit_button("Salvar"):
                    if dados:
                        rodar(repo.atualizar_turma, conn, {"id_turma": ident, **dados})
                    else:
                        st.error("Selecione a disciplina e o semestre.")
    with remover:
        t = escolher("Turma", turmas, d_turma, "rt")
        if t and confirmar_remocao(
                f"t{t['id_turma']}",
                "Os registros de leciona e cursa desta turma também serão apagados."):
            rodar(repo.remover_turma, conn, t["id_turma"])


# ---------------------------------------------------------------- leciona
def tela_leciona(conn):
    vinculos = repo.listar_leciona(conn)
    turmas = repo.listar_turmas(conn)
    professores = repo.listar_professores(conn)
    listar, inserir, atualizar, remover = st.tabs(ABAS)
    with listar:
        tabela(vinculos)
    with inserir, st.form("ins_leciona"):
        t = escolher("Turma *", turmas, d_turma, "ilt")
        p = escolher("Professor *", professores, d_professor, "ilp")
        if st.form_submit_button("Inserir"):
            if t and p:
                rodar(repo.inserir_leciona, conn, t["id_turma"], p["mat_professor"])
            else:
                st.error("Selecione a turma e o professor.")
    with atualizar:
        atual = escolher("Registro", vinculos, d_leciona, "sl")
        if atual:
            antigo = (atual["id_turma"], atual["mat_professor"])
            chave = f"{antigo[0]}_{antigo[1]}"
            mapa_t = {t["id_turma"]: d_turma(t) for t in turmas}
            mapa_p = {p["mat_professor"]: d_professor(p) for p in professores}
            with st.form(f"upd_leciona_{chave}"):
                nova_t = st.selectbox(
                    "Turma", list(mapa_t), indice(list(mapa_t), antigo[0]),
                    format_func=mapa_t.get, key=f"ult{chave}")
                novo_p = st.selectbox(
                    "Professor", list(mapa_p), indice(list(mapa_p), antigo[1]),
                    format_func=mapa_p.get, key=f"ulp{chave}")
                if st.form_submit_button("Salvar"):
                    rodar(repo.atualizar_leciona, conn, antigo, (nova_t, novo_p))
    with remover:
        atual = escolher("Registro", vinculos, d_leciona, "rl")
        if atual and confirmar_remocao(
                f"l{atual['id_turma']}_{atual['mat_professor']}",
                "Apenas o vínculo entre professor e turma será apagado."):
            rodar(repo.remover_leciona, conn, atual["id_turma"], atual["mat_professor"])


# ---------------------------------------------------------------- principal
TELAS = {"Usuário": tela_usuario, "Professor": tela_professor,
         "Turma": tela_turma, "Leciona": tela_leciona}

st.set_page_config(page_title="CRUD Universidade", layout="wide")
escolha = st.sidebar.radio("Tabela", list(TELAS),
                           on_change=lambda: st.session_state.pop("efeito", None))
st.title(f"CRUD - {escolha}")

try:
    conexao = conectar()
except (psycopg.OperationalError, KeyError) as erro:
    st.error("Não foi possível conectar ao banco. Confira o .env, o IP liberado "
             "no grupo de segurança e se o RDS está disponível.")
    st.code(str(erro))
    st.stop()

with conexao:
    mostrar_efeito()
    TELAS[escolha](conexao)
