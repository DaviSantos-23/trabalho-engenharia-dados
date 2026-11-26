# Parte 1 - CRUD relacional

Aplicação Python (Streamlit + psycopg) para inserir, ler, atualizar e remover
registros de `usuario`, `professor`, `turma` e `leciona` no PostgreSQL (AWS RDS).

## Como executar

1. Carregue o banco com os scripts `01_universidade.sql` e `02_ajustes.sql`.
2. Copie `.env.example` para `.env` e preencha a senha. O `.env` não vai para o Git.
3. Com o Docker aberto, rode `docker compose up --build`.
4. Acesse http://localhost:8501.

## Arquivos

| Arquivo | Função |
|---|---|
| `app.py` | Telas |
| `repositorio.py` | Comandos SQL de cada operação |
| `db.py` | Conexão, transação e leitura antes/depois |

## Efeito de cada operação

Cada inserção, atualização ou remoção mostra o SQL e as linhas antes e depois,
lidas na mesma transação. Nas remoções aparecem também os efeitos das chaves
estrangeiras (`CASCADE` e `SET NULL`).

## Observações

- Os parâmetros são enviados separados do SQL (proteção contra SQL injection).
- Senhas novas são gravadas como MD5, que cabe na coluna `VARCHAR(32)` mas não é
  seguro para produção. Os registros originais do script continuam em texto puro.
