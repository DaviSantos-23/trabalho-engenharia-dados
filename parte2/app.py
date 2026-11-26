"""Parte 2 - CRUD no MongoDB (usuario, estudante, vinculo, curso)."""
from datetime import date

import streamlit as st
from pymongo.errors import DuplicateKeyError, PyMongoError, WriteError

import repositorio as repo
from db import conectar
from esquema import GRAUS, INDICES_UNICOS, NIVEIS, STATUS, TURNOS, VALIDADORES

DATA_MIN, DATA_MAX = date(1900, 1, 1), date(2100, 12, 31)
ABAS = ["Listar", "Inserir", "Atualizar", "Remover"]


# ---------------------------------------------------------------- apoio
def limpo(valor):
    return (valor or "").strip() or None


def separar(valor):
    return [v.strip() for v in (valor or "").split(",") if v.strip()] or None


def para_data(valor):
    return date.fromisoformat(valor) if valor else None


def indice(opcoes, valor):
    return opcoes.index(valor) if valor in opcoes else None


def tabela(documentos):
    if not documentos:
        st.info("Nenhum documento.")
        return
    st.dataframe([{k: ", ".join(v) if isinstance(v, list) else v for k, v in d.items()}
                  for d in documentos], hide_index=True)


def rodar(funcao, *args):
    try:
        resultado = funcao(*args)
    except repo.ViolacaoReferencial as erro:
        st.error(f"Integridade referencial: {erro}")
    except DuplicateKeyError as erro:
        st.error("Restrição de chave/unicidade: já existe um documento com esse valor.")
        st.json(repo.legivel((erro.details or {}).get("keyValue", {})))
    except WriteError as erro:
        if erro.code != 121:
            st.error(str(erro))
            return
        st.error("Restrição de domínio ou NOT NULL: o validador recusou o documento.")
        st.json(repo.legivel((erro.details or {}).get("errInfo", {}).get("details", {})))
    except PyMongoError as erro:
        st.error(f"O MongoDB recusou a operação: {erro}")
    else:
        st.session_state["efeito"] = resultado
        st.rerun()


def mostrar_efeito():
    efeito = st.session_state.get("efeito")
    if not efeito:
        return
    with st.container(border=True):
        st.subheader("Efeito da última operação")
        if efeito["afetados"]:
            st.success(f"Documentos afetados diretamente: {efeito['afetados']}")
        else:
            st.warning("Nenhum documento foi afetado.")
        st.code("\n".join(efeito["comandos"]), language="javascript", wrap_lines=True)
        for titulo, fotos in (("Antes", efeito["antes"]), ("Depois", efeito["depois"])):
            st.markdown(f"**{titulo}**")
            for colecao, documentos in fotos:
                st.caption(f"{colecao}: {len(documentos)} documento(s)")
                if documentos:
                    st.json(documentos, expanded=2)
        if st.button("Fechar resultado"):
            del st.session_state["efeito"]
            st.rerun()


def escolher(rotulo, documentos, descrever, chave):
    mapa = {descrever(d): d for d in documentos}
    opcao = st.selectbox(rotulo, list(mapa), index=None, key=chave, placeholder="Selecione")
    return mapa.get(opcao)


def confirmar(chave, aviso):
    st.warning(aviso)
    ok = st.checkbox("Confirmo a remoção", key=f"ok_{chave}")
    return st.button("Remover", type="primary", disabled=not ok, key=f"btn_{chave}")


def d_usuario(u):
    return f"{u['_id']} - {u['nome']}"


def d_estudante(e):
    return f"{e['_id']} - CPF {e['cpf']}"


def d_curso(c):
    return f"{c['_id']} - {c['nome']} ({c['turno']}, {c['campus']})"


def d_vinculo(v):
    return (f"{v['_id']} - estudante {v['mat_estudante']}, curso {v['curso']}, "
            f"{v['status']}")


def referencia(rotulo, documentos, descrever, atual, chave):
    mapa = {d["_id"]: descrever(d) for d in documentos}
    return st.selectbox(rotulo, list(mapa), indice(list(mapa), atual),
                        format_func=mapa.get, placeholder="Nenhum", key=chave)


def opcao(rotulo, valores, atual, chave):
    valores = list(valores)
    return st.selectbox(rotulo, valores, indice(valores, atual),
                        placeholder="Não informado", key=chave)


def campo_data(rotulo, atual, chave):
    return st.date_input(rotulo, para_data(atual), min_value=DATA_MIN,
                         max_value=DATA_MAX, format="DD/MM/YYYY", key=chave)


def abas_crud(nome, documentos, descrever, formulario, inserir, atualizar, remover, aviso):
    """Monta as quatro abas. formulario(doc, prefixo) devolve os dados digitados."""
    aba_l, aba_i, aba_a, aba_r = st.tabs(ABAS)
    with aba_l:
        tabela(documentos)
    with aba_i, st.form(f"ins_{nome}"):
        dados = formulario({}, f"i_{nome}_")
        if st.form_submit_button("Inserir"):
            inserir(dados)
    with aba_a:
        doc = escolher("Documento", documentos, descrever, f"sel_{nome}")
        if doc:
            with st.form(f"upd_{nome}_{doc['_id']}"):
                dados = formulario(doc, f"u_{nome}_{doc['_id']}_")
                if st.form_submit_button("Salvar"):
                    atualizar(doc["_id"], dados)
    with aba_r:
        doc = escolher("Documento", documentos, descrever, f"rem_{nome}")
        if doc and confirmar(f"{nome}_{doc['_id']}", aviso):
            remover(doc["_id"])


# ---------------------------------------------------------------- telas
def tela_usuario(cliente, db):
    def formulario(u, k):
        cpf = u.get("_id")
        if not u:
            cpf = st.text_input("CPF (somente números) *", max_chars=13, key=k + "cpf").strip()
        return {
            "cpf": cpf,
            "nome": limpo(st.text_input("Nome *", u.get("nome") or "", max_chars=100, key=k + "n")),
            "data_nascimento": campo_data("Data de nascimento", u.get("data_nascimento"), k + "d"),
            "email": separar(st.text_input("E-mails (separados por vírgula)",
                                           ", ".join(u.get("email") or []), key=k + "e")),
            "telefone": separar(st.text_input("Telefones (separados por vírgula)",
                                              ", ".join(u.get("telefone") or []), key=k + "t")),
            "login": limpo(st.text_input("Login (único)", u.get("login") or "",
                                         max_chars=45, key=k + "l")),
            "senha": st.text_input("Senha", type="password", key=k + "s",
                                   help="Gravada como MD5. Vazio mantém a atual.") or None}

    def inserir(d):
        cpf = d["cpf"]
        if cpf and cpf.isascii() and cpf.isdigit():
            rodar(repo.inserir_usuario, cliente, db, {**d, "cpf": int(cpf)})
        else:
            st.error("Informe um CPF numérico.")

    abas_crud("usuario", repo.listar(db, "usuario"), d_usuario, formulario, inserir,
              lambda i, d: rodar(repo.atualizar_usuario, cliente, db, {**d, "cpf": i}),
              lambda i: rodar(repo.remover_usuario, cliente, db, i),
              "Professor e estudante ligados a este usuário ficam com cpf nulo.")


def tela_estudante(cliente, db):
    estudantes, usuarios = repo.listar(db, "estudante"), repo.listar(db, "usuario")

    def formulario(e, k):
        dados = {}
        if not e:
            dados["mat_estudante"] = limpo(st.text_input(
                "Matrícula *", max_chars=7, placeholder="E200", key=k + "m"))
        dados["cpf"] = referencia("Usuário (CPF)", usuarios, d_usuario, e.get("cpf"), k + "c")
        dados["mc"] = st.number_input("MC (inteiro, como DECIMAL(2))", -99, 99,
                                      e.get("mc"), key=k + "mc")
        dados["ano_ingresso"] = st.number_input("Ano de ingresso", 1900, 2100,
                                                e.get("ano_ingresso"), key=k + "a")
        return dados

    def inserir(d):
        if d["mat_estudante"]:
            rodar(repo.inserir_estudante, cliente, db, d)
        else:
            st.error("Informe a matrícula.")

    abas_crud("estudante", estudantes, d_estudante, formulario, inserir,
              lambda i, d: rodar(repo.atualizar_estudante, cliente, db,
                                 {**d, "mat_estudante": i}),
              lambda i: rodar(repo.remover_estudante, cliente, db, i),
              "As matrículas em turmas são apagadas e os vínculos ficam sem estudante. "
              "Estudante com plano não pode ser removido.")


def tela_curso(cliente, db):
    def formulario(c, k):
        return {
            "nome": limpo(st.text_input("Nome *", c.get("nome") or "", max_chars=100, key=k + "n")),
            "grau": opcao("Grau", GRAUS, c.get("grau"), k + "g"),
            "turno": opcao("Turno *", TURNOS, c.get("turno"), k + "t"),
            "campus": limpo(st.text_input("Campus", c.get("campus") or "",
                                          max_chars=100, key=k + "c")),
            "nivel": opcao("Nível", NIVEIS, c.get("nivel"), k + "v")}

    abas_crud("curso", repo.listar(db, "curso"), d_curso, formulario,
              lambda d: rodar(repo.inserir_curso, cliente, db, d),
              lambda i, d: rodar(repo.atualizar_curso, cliente, db, i, d),
              lambda i: rodar(repo.remover_curso, cliente, db, i),
              "Os vínculos deste curso ficam com o curso nulo.")


def tela_vinculo(cliente, db):
    estudantes, cursos = repo.listar(db, "estudante"), repo.listar(db, "curso")

    def formulario(v, k):
        return {
            "mat_estudante": referencia("Estudante", estudantes, d_estudante,
                                        v.get("mat_estudante"), k + "e"),
            "curso": referencia("Curso", cursos, d_curso, v.get("curso"), k + "c"),
            "data_entrada": campo_data("Data de entrada", v.get("data_entrada"), k + "de"),
            "status": opcao("Status", STATUS, v.get("status"), k + "s"),
            "data_saida": campo_data("Data de saída", v.get("data_saida"), k + "ds")}

    abas_crud("vinculo", repo.listar(db, "vinculo"), d_vinculo, formulario,
              lambda d: rodar(repo.inserir_vinculo, cliente, db, d),
              lambda i, d: rodar(repo.atualizar_vinculo, cliente, db, i, d),
              lambda i: rodar(repo.remover_vinculo, cliente, db, i),
              "Apenas o vínculo será apagado.")


def tela_estrutura(cliente, db):
    colecao = st.selectbox("Coleção", list(VALIDADORES))
    st.metric("Documentos", db[colecao].count_documents({}))
    st.markdown("**Validador (domínio, NOT NULL e chaves em vetores)**")
    st.json(db[colecao].options().get("validator", {}), expanded=3)
    st.markdown("**Índices**")
    st.json(repo.legivel({n: dict(i) for n, i in db[colecao].index_information().items()}))
    st.markdown("**Exemplo de documento**")
    st.json(repo.legivel(db[colecao].find_one(
        {}, {"senha": 0} if colecao == "usuario" else None) or {}))


# ---------------------------------------------------------------- principal
TELAS = {"Usuário": tela_usuario, "Estudante": tela_estudante, "Vínculo": tela_vinculo,
         "Curso": tela_curso, "Estrutura do banco": tela_estrutura}

st.set_page_config(page_title="CRUD MongoDB", layout="wide")
escolha = st.sidebar.radio("Coleção", list(TELAS),
                           on_change=lambda: st.session_state.pop("efeito", None))
st.title(f"MongoDB - {escolha}")


@st.cache_resource
def conexao():
    return conectar()


try:
    cliente, banco = conexao()
except (PyMongoError, KeyError) as erro:
    st.error("Não foi possível conectar. Confira o .env, o IP liberado no grupo de "
             "segurança e se a EC2 está ligada.")
    st.code(str(erro))
    st.stop()

if "usuario" not in banco.list_collection_names():
    st.error("O banco está vazio. Execute a migração: "
             "docker compose run --rm crud python migrar.py")
    st.stop()

mostrar_efeito()
TELAS[escolha](cliente, banco)
