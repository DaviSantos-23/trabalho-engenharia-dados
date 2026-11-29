# Esquema estrela – turmas de graduação

## Modelo

```mermaid
erDiagram
    dim_professor    ||--o{ fato_turma : ""
    dim_disciplina   ||--o{ fato_turma : ""
    dim_departamento ||--o{ fato_turma : "responsável pela disciplina"
    dim_semestre     ||--o{ fato_turma : ""

    fato_turma {
        bigint sk_turma PK
        int sk_professor FK
        int sk_disciplina FK
        int sk_departamento FK
        int sk_semestre FK
        text id_turma_origem
        text codigo_turma
        text fontes
        text situacao
        int qtd_docentes
        int qtd_matriculados
        numeric media_notas
        int qtd_aprovados
        int qtd_reprovados
    }
    dim_professor {
        int sk_professor PK
        text chave
        text nome
        text tipo_jornada
        text formacao
        text codigo_departamento
        text departamento_lotacao
    }
    dim_disciplina {
        int sk_disciplina PK
        text chave
        text codigo
        text nome
        int creditos
        text codigo_departamento
        text nome_departamento
    }
    dim_departamento {
        int sk_departamento PK
        text codigo
        text nome
    }
    dim_semestre {
        int sk_semestre PK
        int ano
        int periodo
        text rotulo
    }
```

Todas as dimensões têm a coluna `fontes`, que mostra de onde veio cada linha.

## Grão da tabela de fatos

**Uma linha por turma e por professor.** Uma turma com três professores gera três
linhas com as mesmas métricas.

- Para totais de turmas e alunos, usar a view `estrela.vw_turma` (uma linha por turma).
- Para análises por professor, usar `estrela.fato_turma`.

Somar `qtd_matriculados` direto na fato contaria os alunos mais de uma vez.

## Origem de cada informação

| Destino | CSV | PostgreSQL / MongoDB |
|---|---|---|
| Departamento | unidades acadêmicas | `departamento` |
| Disciplina | componentes (nível `G`) | `disciplina` |
| Professor | docentes e nomes citados nas turmas | `professor` + `usuario` |
| Semestre | turmas | `semestre`, `turma` |
| Matriculados | coluna `matriculados` | contagem de `cursa` |
| Média, aprovados, reprovados | não existem (ficam nulos) | notas de `cursa` |

No MongoDB, `leciona` e `cursa` estão embutidos em `turma` (`professores` e
`matriculas`); o ETL usa `$unwind` para transformá-los em linhas.

## Regras de integração

1. **Graduação:** o CSV de turmas não informa o nível. A turma entra quando o código
   existe nos componentes de nível `G`. Se o mesmo código também existe em outro
   nível, o nome da turma precisa ser igual ao do componente de graduação.
2. **Situação:** turmas `EXCLUIDA` e `CANCELADA` ficam de fora.
3. **Período:** os CSVs cobrem 2020–2026. As turmas dos bancos (2017.2 e 2019.1 no
   script) entram porque todas as linhas originais devem ser consideradas.
4. **PostgreSQL e MongoDB:** a mesma turma é reconhecida por disciplina, número, ano
   e semestre e entra uma única vez. Em caso de diferença, prevalece o PostgreSQL.
   Linhas que existem em apenas um dos bancos também entram.
5. **Aprovação:** nota ≥ 5 aprova; nota < 5 reprova; matrícula sem nota conta apenas
   como matriculado.
6. **Departamentos:** unificados pela sigla; prevalece o nome oficial da UFS.
7. **Disciplinas:** unificadas por código e nome (sem diferenciar maiúsculas e
   acentos), com os créditos oficiais. Quando o código é igual mas o nome é outro
   (`COMP0222`, `COMP0298` e `MAT0096`), ficam linhas separadas, e cada turma aponta
   para a disciplina da própria fonte.
8. **Professores:** o SIAPE vem mascarado no CSV, então os docentes da UFS são
   identificados pelo nome; os dos bancos, pela matrícula. Docentes que aparecem em
   turmas mas não no cadastro atual entram com jornada e formação `NÃO INFORMADO`.
9. **Padronização:** jornada (`DE`, `40h`, `20h`) e formação seguem os valores dos
   bancos; nomes são colocados em maiúsculas, sem espaços ou apóstrofos repetidos.
10. **Valores ausentes:** cada dimensão tem o registro `NÃO INFORMADO`, para a fato
    nunca ficar com chave nula.

## Limitações

- Média, aprovados e reprovados só existem para as turmas dos bancos.
- Homônimos no CSV de docentes não podem ser distinguidos.
- Uma linha apagada em um banco e ainda presente no outro continua sendo carregada.
- A carga é completa: o workflow esvazia o esquema estrela e carrega tudo de novo.

## Usuário de integração

`integracao` lê apenas as tabelas e colunas necessárias da origem (sem senha,
e-mail ou salário), tem leitura no MongoDB e, no banco `dw`, pode consultar,
inserir, alterar, apagar e esvaziar tabelas, mas não criar nem remover objetos.
