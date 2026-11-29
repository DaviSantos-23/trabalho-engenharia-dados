# Ambiente local (sem AWS)

Cria no próprio computador um PostgreSQL e um MongoDB iguais aos do trabalho,
para desenvolver a Parte 3. Na entrega, os bancos voltam para a AWS e só os
dados de conexão mudam.

Requisito: Docker Desktop aberto.

## Subir (PowerShell)

Na pasta do projeto, um comando por vez:

```powershell
cd local
docker compose up -d --build --wait
docker compose run --rm --build migrar
```

O último comando copia o PostgreSQL local para o MongoDB local e deve terminar
com `Migração concluída sem diferenças.`

## Endereços

| O quê | Endereço |
|---|---|
| CRUD PostgreSQL (Parte 1) | http://localhost:8601 |
| CRUD MongoDB (Parte 2) | http://localhost:8602 |
| PostgreSQL | `localhost`, porta `5433`, banco `universidade`, usuário `postgres` |
| MongoDB | `localhost`, porta `27018`, banco `universidade`, usuário `admin`, autenticação em `admin` |

Senha dos dois bancos locais: `senha-local` (as portas só abrem neste computador).

## Parar e recomeçar

| Ação | Comando (dentro de `local`) |
|---|---|
| Parar sem perder dados | `docker compose stop` |
| Ligar de novo | `docker compose up -d --wait` |
| Apagar os bancos locais e começar do zero | `docker compose down -v` |
| Copiar de novo para o MongoDB (apaga o que está nele) | `docker compose run --rm migrar python migrar.py --recriar` |

Para a integração de dados, siga `../parte3/README.md`.
