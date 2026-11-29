# Parte 3 – Integração de dados

Esquema estrela de turmas de graduação, carregado com Apache Hop 2.20 a partir de:

- PostgreSQL (banco da Parte 1);
- MongoDB (banco da Parte 2);
- CSVs de [dados.ufs.br](https://dados.ufs.br/group/ensino): unidades, componentes,
  docentes e turmas de 2020 a 2026.

O modelo e as regras de integração estão em [docs/esquema-estrela.md](docs/esquema-estrela.md).

## Pastas

| Caminho | Conteúdo |
|---|---|
| `sql/01_criar_dw.sql` | usuário `integracao`, banco `dw`, staging e esquema estrela |
| `sql/consultas_conferencia.sql` | consultas para mostrar o resultado |
| `mongo/criar_usuario.js` | usuário `integracao` (somente leitura) no MongoDB |
| `hop/` | projeto do Apache Hop |
| `../dados/` | os CSVs (não vão para o GitHub) |

## 1. Preparar os bancos locais (PowerShell, dentro de `local`)

```powershell
docker compose up -d --wait
docker compose run --rm criar-dw
docker compose run --rm criar-usuario-mongo
```

Os bancos precisam estar com os dados (ver `../local/README.md`).
`criar-dw` pode ser repetido, mas apaga e recria as tabelas do `dw`.

## 2. Configurar o Apache Hop

1. Abra o Hop GUI (`hop-gui.bat`).
2. Adicione um **projeto**: nome `parte3`, pasta inicial (*home folder*)
   `...\trabalho-eng-dados\parte3\hop`. O `project-config.json` já existe.
3. Adicione um **ambiente** (*environment*): nome `local`, projeto `parte3`,
   arquivo de configuração `ambientes\local.json`.
4. Confirme que o projeto `parte3` e o ambiente `local` estão selecionados.
   Sem o ambiente, as conexões ficam sem endereço e senha.

## 3. Executar a carga

Abra `carga_completa.hwf`, clique em executar (▶), escolha a configuração
`local` e confirme. O workflow:

1. esvazia o esquema estrela;
2. `01`–`04`: copia os CSVs para o staging;
3. `05`: filtra as turmas de graduação e separa os docentes;
4. `06` e `07`: copia o PostgreSQL e o MongoDB para o staging;
5. `10`–`13`: carrega as dimensões;
6. `20`: carrega a tabela de fatos.

## 4. Conferir (PowerShell, dentro de `local`)

```powershell
docker compose run --rm conferir
```

Com os dados originais do script e os CSVs usados no desenvolvimento
(baixados em 26/11/2026):

| Tabela | Linhas |
|---|---|
| `dim_departamento` | 235 |
| `dim_semestre` | 30 |
| `dim_disciplina` | 13006 |
| `dim_professor` | 3227 |
| `fato_turma` | 92189 |
| turmas distintas | 72344 |

Linhas inseridas pelos CRUDs aumentam esses números.

## Na AWS (quando a conta estiver pronta)

1. Recriar o RDS e a EC2 com o MongoDB e carregar os dados das Partes 1 e 2.
2. Executar `01_criar_dw.sql` no RDS e `criar_usuario.js` no MongoDB, com senhas fortes.
3. Copiar `hop/ambientes/aws.exemplo.json` para `aws.json`, preencher os
   endereços e senhas e criar o ambiente `aws` no Hop.
   O `aws.json` não vai para o GitHub.
