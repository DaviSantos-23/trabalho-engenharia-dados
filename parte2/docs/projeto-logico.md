# Parte 2 - Projeto lógico NoSQL

## 1. Pesquisa: modelos NoSQL e suas representações

| Modelo | Representação | Exemplo | Adequação a este esquema |
|---|---|---|---|
| Chave-valor | chave que aponta para um valor opaco | Redis, DynamoDB (também documento) | Fraca para consultar por vários atributos |
| Documentos | documentos JSON/BSON em coleções, com objetos e vetores aninhados | MongoDB, CouchDB | Boa: representa registros, vetores e associações |
| Família de colunas | linhas agrupadas por chave de partição, tabelas desenhadas por consulta | Cassandra, HBase | Exige duplicar dados para cada consulta |
| Grafos | nós e arestas com propriedades | Neo4j | Boa para percorrer relações, como pré-requisitos |

**SGBD escolhido:** MongoDB, exigido no enunciado. Oferece vetores e subdocumentos,
índices únicos, validação com `$jsonSchema` e transações em conjunto de réplicas.

## 2. Método de mapeamento

Alotaibi e Pardede (2019) propõem regras conforme o tipo de relacionamento:
um-para-um e um-para-muitos podem ser **embutidos** ou **referenciados**;
muitos-para-muitos usam uma coleção por entidade com referências; na especialização,
as subclasses referenciam a superclasse. A documentação do MongoDB recomenda embutir
dados lidos e atualizados juntos, e referenciar quando o dado existe de forma
independente ou cresce sem limite.

Regras adotadas pelo grupo, partindo do projeto lógico relacional (o script):

1. Tabela de entidade vira coleção; a chave primária simples vira `_id`.
2. Chave primária composta vira `_id` gerado mais índice único composto (`plano`, `semestre`).
3. Tabela associativa que só existe junto de uma turma vira vetor dentro de `turma`.
4. Os demais relacionamentos viram referências (o valor da chave estrangeira).
5. Especialização (`professor` e `estudante`) referencia `usuario` pelo `cpf`.
6. Colunas `VARCHAR[]` viram vetores.

**Adaptação em relação à literatura:** `leciona` e `cursa` são muitos-para-muitos.
Foram embutidas em `turma` porque são lidas junto dela (inclusive para as métricas da
Parte 3) e o número de alunos de uma turma é limitado. O custo é que consultas por
professor ou estudante precisam procurar dentro dos vetores.

## 3. Mapeamento das 16 tabelas

| Tabela | Destino | `_id` | Referências |
|---|---|---|---|
| usuario | usuario | cpf | |
| departamento | departamento | cod_depto | chefe → professor |
| professor | professor | mat_professor | cpf → usuario; departamento |
| estudante | estudante | mat_estudante | cpf → usuario |
| curso | curso | idCurso | |
| vinculo | vinculo | idVinculo | mat_estudante; curso |
| projeto | projeto | id_projeto | |
| plano | plano | gerado | id_projeto; mat_professor; mat_estudante |
| disciplina | disciplina | cod_disc | pre_req → disciplina; depto_responsavel |
| semestre | semestre | gerado | |
| sala | sala | id_sala | |
| horario | horario | id_horario | |
| turma | turma | id_turma | cod_disc; (ano, semestre) |
| leciona | turma.professores[] | | mat_professor |
| cursa | turma.matriculas[] | | mat_estudante |
| alocacao | turma.alocacoes[] | | id_horario; id_sala |

A coleção auxiliar `contadores` substitui as colunas `SERIAL` de `curso` e `vinculo`.

Exemplo de documento de `turma`:

```json
{"_id": 1, "cod_disc": "COMP0212", "numero": 1, "ano": 2017, "semestre": 2,
 "professores": ["P100"],
 "matriculas": [{"mat_estudante": "E101", "nota": 8.0}],
 "alocacoes": []}
```

(Exemplo de formato; as notas e matrículas reais vêm da migração.)

## 4. Garantia das restrições

| Restrição | Como é garantida | Quem garante |
|---|---|---|
| Chave primária | `_id` único; índice único em `plano` e `semestre` | Banco |
| UNIQUE | Índice único parcial (ignora nulos, como no SQL) | Banco |
| Chave dentro de vetor | `$expr` com `$setUnion` impede repetição na mesma turma | Banco |
| Domínio | `$jsonSchema`: `bsonType`, `enum`, `maxLength`, `minimum`, `maximum` | Banco |
| NOT NULL | `required` e tipo sem `null` | Banco |
| Campos extras | `additionalProperties: false` | Banco |
| Integridade referencial | Verificação dentro de transação | Aplicação |
| ON DELETE SET NULL / CASCADE | `updateMany` e `$pull` na mesma transação | Aplicação |

Ações implementadas no CRUD:

| Remoção de | Efeito |
|---|---|
| usuario | `cpf` nulo em professor e estudante |
| estudante | `mat_estudante` nulo em vinculo; matrícula retirada das turmas; recusada se houver plano |
| curso | `curso` nulo em vinculo |
| vinculo | nenhum dependente |

Um estudante com plano não pode ser removido porque, no SQL, `mat_estudante` faz parte
da chave primária de `plano`, e o `SET NULL` viola o NOT NULL.

## 5. Limitações

- A integridade referencial vale para escritas feitas pela aplicação. Um comando direto
  no banco pode criar referências órfãs.
- Transações com leitura da referência não bloqueiam o documento referenciado; com
  usuários simultâneos, seria preciso escrever também nele para forçar conflito.
- `ON UPDATE CASCADE` não foi necessário: o CRUD não altera chaves (`_id` é imutável).
- A referência de `turma` para `semestre` e as dos vetores não são alteradas pelo CRUD;
  são copiadas do PostgreSQL na migração.
- Tamanhos usam a contagem de caracteres do `maxLength`; datas são gravadas à meia-noite UTC.
- A conexão com a EC2 não usa TLS; o acesso é limitado por IP no grupo de segurança.

## Referências

- ALOTAIBI, O.; PARDEDE, E. Transformation of Schema from Relational Database (RDB)
  to NoSQL Databases. *Data*, v. 4, n. 4, 148, 2019. https://www.mdpi.com/2306-5729/4/4/148
- MongoDB. Embedding vs. References.
  https://mongodb.com/docs/manual/data-modeling/concepts/embedding-vs-references/
