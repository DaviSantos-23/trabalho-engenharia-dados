-- Conferência da carga (executar no banco "dw")

-- 1. Quantidade de linhas por tabela do esquema estrela
SELECT 'dim_departamento' AS tabela, count(*) AS linhas FROM estrela.dim_departamento
UNION ALL SELECT 'dim_semestre',   count(*) FROM estrela.dim_semestre
UNION ALL SELECT 'dim_disciplina', count(*) FROM estrela.dim_disciplina
UNION ALL SELECT 'dim_professor',  count(*) FROM estrela.dim_professor
UNION ALL SELECT 'fato_turma',     count(*) FROM estrela.fato_turma
UNION ALL SELECT 'turmas distintas', count(*) FROM estrela.vw_turma;

-- 2. Turmas e matrículas por ano e fonte
SELECT s.ano, t.fontes, count(*) AS turmas, sum(t.qtd_matriculados) AS matriculados
FROM estrela.vw_turma t JOIN estrela.dim_semestre s USING (sk_semestre)
GROUP BY s.ano, t.fontes ORDER BY s.ano, t.fontes;

-- 3. Departamento de Computação por semestre
SELECT s.rotulo, count(*) AS turmas, sum(t.qtd_matriculados) AS matriculados,
       round(avg(t.qtd_matriculados), 1) AS media_por_turma
FROM estrela.vw_turma t
JOIN estrela.dim_semestre s USING (sk_semestre)
JOIN estrela.dim_departamento d USING (sk_departamento)
WHERE d.codigo = 'DCOMP'
GROUP BY s.ano, s.periodo, s.rotulo ORDER BY s.ano, s.periodo;

-- 4. Turmas com notas (somente bancos da Parte 1 e Parte 2)
SELECT s.rotulo, di.codigo, di.nome, t.codigo_turma, t.qtd_matriculados,
       t.media_notas, t.qtd_aprovados, t.qtd_reprovados, t.fontes
FROM estrela.vw_turma t
JOIN estrela.dim_semestre s USING (sk_semestre)
JOIN estrela.dim_disciplina di USING (sk_disciplina)
WHERE t.media_notas IS NOT NULL
ORDER BY s.ano, s.periodo, di.codigo, t.codigo_turma;

-- 5. Professores com mais turmas (a fato tem uma linha por turma e professor)
SELECT p.nome, p.formacao, p.tipo_jornada, p.departamento_lotacao,
       count(*) AS turmas, sum(f.qtd_matriculados) AS matriculados
FROM estrela.fato_turma f JOIN estrela.dim_professor p USING (sk_professor)
WHERE p.chave <> 'ND'
GROUP BY p.sk_professor, p.nome, p.formacao, p.tipo_jornada, p.departamento_lotacao
ORDER BY turmas DESC LIMIT 15;

-- 6. Valores sem correspondência entre as fontes (qualidade dos dados)
SELECT 'professores sem cadastro de docente' AS situacao, count(*) AS quantidade
FROM estrela.dim_professor WHERE fontes = 'UFS turmas'
UNION ALL
SELECT 'linhas da fato com professor não informado', count(*)
FROM estrela.fato_turma f JOIN estrela.dim_professor p USING (sk_professor)
WHERE p.chave = 'ND';
