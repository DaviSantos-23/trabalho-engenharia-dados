-- Parte 3: cria o usuário de integração, o banco "dw" e o esquema estrela.
-- Executar com psql, como administrador, conectado ao banco "postgres":
--   psql ... -d postgres -v ON_ERROR_STOP=1 -v senha_integracao=SENHA -f 01_criar_dw.sql
-- ATENÇÃO: pode ser executado de novo, mas APAGA e recria as tabelas do dw.

-- 1) Usuário usado pelos pipelines do Apache Hop -------------------------------
SELECT format('CREATE ROLE integracao LOGIN PASSWORD %L', :'senha_integracao')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'integracao') \gexec
ALTER ROLE integracao LOGIN PASSWORD :'senha_integracao';

SELECT 'CREATE DATABASE dw'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'dw') \gexec

-- 2) Leitura da fonte relacional (banco da Parte 1) ----------------------------
\connect universidade
GRANT CONNECT ON DATABASE universidade TO integracao;
GRANT USAGE ON SCHEMA universidade TO integracao;
-- Somente as tabelas e colunas usadas pelo ETL (sem senha, e-mail, salário etc.)
GRANT SELECT ON universidade.departamento, universidade.disciplina,
      universidade.semestre, universidade.turma, universidade.leciona,
      universidade.cursa TO integracao;
GRANT SELECT (mat_professor, cpf, departamento, formacao, tipo_jornada_trabalho)
      ON universidade.professor TO integracao;
GRANT SELECT (cpf, nome) ON universidade.usuario TO integracao;

-- 3) Banco do esquema estrela ---------------------------------------------------
\connect dw
DROP SCHEMA IF EXISTS staging CASCADE;
DROP SCHEMA IF EXISTS estrela CASCADE;
CREATE SCHEMA staging;   -- cópia dos dados das fontes, antes das transformações
CREATE SCHEMA estrela;   -- dimensões e fato

-- Padroniza nomes de pessoas e unidades para cruzar fontes diferentes
CREATE FUNCTION staging.normaliza_nome(texto text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
  SELECT upper(btrim(regexp_replace(regexp_replace(texto, '''+', '''', 'g'),
                                    '\s+', ' ', 'g')))
$$;

-- Igual à anterior e sem acentos: usada para comparar nomes de disciplinas
CREATE FUNCTION staging.chave_texto(texto text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
  SELECT translate(staging.normaliza_nome(texto),
                   'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑáàâãäéèêëíìîïóòôõöúùûüçñ',
                   'AAAAAEEEEIIIIOOOOOUUUUCNAAAAAEEEEIIIIOOOOOUUUUCN')
$$;

-- Staging: arquivos CSV de dados.ufs.br (tudo como texto, igual ao arquivo)
CREATE TABLE staging.ufs_unidade (
    id_unidade text, nome text, sigla text, tipo_academica text);
CREATE TABLE staging.ufs_componente (
    id_componente text, nivel text, tipo_componente text, codigo text,
    nome text, departamento text, cr_total text);
CREATE TABLE staging.ufs_docente (
    nome text, jornada text, formacao text, vinculo text, lotacao text);
CREATE TABLE staging.ufs_turma (
    id bigserial PRIMARY KEY,
    componente_curricular text, codigo_componente text, codigo_turma text,
    campus_turma text, ano text, periodo text, data_inicio text, docentes text,
    matriculados text, tipo text, situacao_turma text, modalidade_educacao text);
-- Um registro por (turma de graduação, docente)
CREATE TABLE staging.ufs_turma_docente (id_turma_ufs bigint, docente text);

-- Staging: PostgreSQL (pg_) e MongoDB (mongo_), com a mesma estrutura
DO $$
DECLARE f text;
BEGIN
  FOREACH f IN ARRAY ARRAY['pg', 'mongo'] LOOP
    EXECUTE format('CREATE TABLE staging.%I_departamento (cod_depto text, nome text)', f);
    EXECUTE format('CREATE TABLE staging.%I_disciplina (cod_disc text, nome text,
                    creditos integer, depto text)', f);
    EXECUTE format('CREATE TABLE staging.%I_semestre (ano integer, periodo integer)', f);
    EXECUTE format('CREATE TABLE staging.%I_professor (matricula text, nome text,
                    jornada text, formacao text, depto text)', f);
    EXECUTE format('CREATE TABLE staging.%I_turma (cod_disc text, numero integer,
                    ano integer, periodo integer)', f);
    EXECUTE format('CREATE TABLE staging.%I_leciona (cod_disc text, numero integer,
                    ano integer, periodo integer, matricula text)', f);
    EXECUTE format('CREATE TABLE staging.%I_cursa (cod_disc text, numero integer,
                    ano integer, periodo integer, matricula_estudante text,
                    nota double precision)', f);
  END LOOP;
END $$;

-- Esquema estrela ---------------------------------------------------------------
CREATE TABLE estrela.dim_departamento (
    sk_departamento serial PRIMARY KEY,
    codigo          text NOT NULL UNIQUE,
    nome            text NOT NULL,
    fontes          text NOT NULL);

CREATE TABLE estrela.dim_semestre (
    sk_semestre serial PRIMARY KEY,
    ano         integer NOT NULL,
    periodo     integer NOT NULL,
    rotulo      text NOT NULL,
    fontes      text NOT NULL,
    UNIQUE (ano, periodo));

CREATE TABLE estrela.dim_disciplina (
    sk_disciplina       serial PRIMARY KEY,
    chave               text NOT NULL UNIQUE, -- código + nome sem acentos
    codigo              text NOT NULL,
    nome                text NOT NULL,
    creditos            integer,
    codigo_departamento text NOT NULL,
    nome_departamento   text NOT NULL,
    fontes              text NOT NULL);

CREATE TABLE estrela.dim_professor (
    sk_professor         serial PRIMARY KEY,
    chave                text NOT NULL UNIQUE, -- nome (UFS) ou MAT:matricula (bancos)
    nome                 text NOT NULL,
    tipo_jornada         text NOT NULL,
    formacao             text NOT NULL,
    codigo_departamento  text NOT NULL,
    departamento_lotacao text NOT NULL,
    fontes               text NOT NULL);

-- Grão: uma linha por turma e professor
CREATE TABLE estrela.fato_turma (
    sk_turma         bigserial PRIMARY KEY,
    sk_professor     integer NOT NULL REFERENCES estrela.dim_professor,
    sk_disciplina    integer NOT NULL REFERENCES estrela.dim_disciplina,
    sk_departamento  integer NOT NULL REFERENCES estrela.dim_departamento,
    sk_semestre      integer NOT NULL REFERENCES estrela.dim_semestre,
    id_turma_origem  text    NOT NULL,
    codigo_turma     text,
    fontes           text    NOT NULL,
    situacao         text    NOT NULL,
    qtd_docentes     integer NOT NULL,
    qtd_matriculados integer NOT NULL CHECK (qtd_matriculados >= 0),
    media_notas      numeric(4,2),
    qtd_aprovados    integer,
    qtd_reprovados   integer,
    UNIQUE (id_turma_origem, sk_professor));

CREATE INDEX ON estrela.fato_turma (sk_semestre);
CREATE INDEX ON estrela.fato_turma (sk_disciplina);
CREATE INDEX ON estrela.fato_turma (sk_departamento);

-- Uma linha por turma: usar para somar métricas sem contar duas vezes
-- as turmas com mais de um professor
CREATE VIEW estrela.vw_turma AS
SELECT DISTINCT ON (id_turma_origem)
       id_turma_origem, codigo_turma, fontes, situacao, sk_disciplina,
       sk_departamento, sk_semestre, qtd_docentes, qtd_matriculados,
       media_notas, qtd_aprovados, qtd_reprovados
FROM estrela.fato_turma
ORDER BY id_turma_origem, sk_professor;

-- 4) Permissões mínimas para povoar o banco -------------------------------------
GRANT CONNECT ON DATABASE dw TO integracao;
GRANT USAGE ON SCHEMA staging, estrela TO integracao;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE
      ON ALL TABLES IN SCHEMA staging, estrela TO integracao;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA staging, estrela TO integracao;
GRANT EXECUTE ON FUNCTION staging.normaliza_nome(text),
      staging.chave_texto(text) TO integracao;
