-- Executar depois do 01_universidade.sql
-- O script insere IDs fixos e deixa as sequencias em 1; aqui elas sao avancadas.
SELECT setval('universidade.seq_turma',
              (SELECT MAX(id_turma) FROM universidade.turma));
SELECT setval(pg_get_serial_sequence('universidade.curso', 'idcurso'),
              (SELECT MAX(idcurso) FROM universidade.curso));
SELECT setval(pg_get_serial_sequence('universidade.vinculo', 'idvinculo'),
              (SELECT MAX(idvinculo) FROM universidade.vinculo));

-- Conferencia: quantidade de linhas por tabela
SELECT t.table_name AS tabela,
       (xpath('/row/c/text()', query_to_xml(
          format('SELECT count(*) AS c FROM universidade.%I', t.table_name),
          false, true, '')))[1]::text::int AS linhas
FROM information_schema.tables t
WHERE t.table_schema = 'universidade'
ORDER BY 1;
