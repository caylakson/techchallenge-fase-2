# Camada Silver: decisões

> Situação: Bronze e Silver executadas no Google Cloud. As 74 verificações passaram
> e a simulação de falha bloqueou a publicação.
>
> Join municipal com metas: 97,52%. Demais joins: 100%. Taxa recalculada dos microdados
> contra a oficial por UF (27 UFs, 2025): diferença média de 0,005 p.p. e máxima de 0,033 p.p.
> Premissas conferidas em [perfilamento_bronze.md](perfilamento_bronze.md).

## Tabelas

| Tabela | Grão |
|---|---|
| `dicionario` | tabela, coluna, chave |
| `municipio_ref` | município |
| `metas` | território, rede, ano da edição, ano da meta |
| `alunos` | ano, município, escola, aluno |
| `indicador_municipio` | ano, município, série, rede |
| `indicador_uf` | ano, UF, série, rede |
| `indicador_brasil` | ano, rede |
| `alunos_quarentena` | ano, aluno (sem município ou escola na fonte) |

## Decisões

- **Só lê execução completa.** A Bronze acumula execuções; a Silver usa a última validada.
- **Nulo continua nulo.** Proficiência zero vira nulo (zero não existe na escala) e fica marcada em `proficiencia_zero`.
- **Sem fallback silencioso.** Código sem tradução vira `desconhecido` e reprova a carga.
- **Metas em linhas.** As colunas 2024 a 2030 viram `ano_meta`. A fonte tem uma linha por ano de edição; `edicao_referencia` marca a primeira edição com a meta preenchida.
- **Mesmo recorte de rede.** Metas municipais são comparadas com a rede 3 (Municipal); metas de UF, com a rede 5 (Pública, estadual e municipal). A correspondência não depende do ano da edição.
- **Quarentena.** Alunos sem município ou escola saem de `alunos` e ficam em `alunos_quarentena`, com o motivo. Não entram nas análises, inclusive na taxa recalculada.
- **Avaliado** = presente, caderno preenchido e proficiência maior que zero. É o denominador da taxa recalculada.
- **Publicação.** `silver_staging` → regras → cópia para `silver`.

## Regras de qualidade

| Regra | Tipo | Limiar |
|---|---|---|
| Chave do grão única e preenchida | Bloqueante | 0 violações |
| Chave do dicionário com um só significado | Bloqueante | 0 |
| Código desconhecido | Bloqueante | 0 |
| Linhas preservadas entre Bronze e Silver (alunos + quarentena) | Bloqueante | diferença 0 |
| Percentual de alunos em quarentena | Bloqueante | até 0,1% (medido: 0,01%) |
| Código de município com 7 dígitos | Bloqueante | 0 fora |
| Join com o diretório (município e UF) | Bloqueante | 100% |
| Join do indicador municipal com metas | Bloqueante | 95% |
| Join do indicador de UF com metas | Bloqueante | 100% |
| Taxas e metas entre 0 e 100 | Bloqueante | 0 fora |
| `alfabetizado` diferente do corte de 743 | Informativa | |
| Proficiência zero | Informativa | |
| Percentual de nulos | Informativa | |
| Metas que mudaram mais de 0,5 entre edições | Informativa | |
| Taxa dos microdados menos a oficial (p.p.) | Informativa | |

Justificativa dos limiares de join:

- **Diretório, 100%:** é o cadastro oficial de municípios e UFs; um código sem par indica erro de chave.
- **Metas de UF, 100%:** são poucas linhas; uma UF com resultado e sem linha de meta precisa ser investigada.
- **Metas municipais, 95%:** tolera municípios sem meta publicada; o medido fica entre 97,0% e 98,2%.

## Limitações

- A publicação copia uma tabela por vez: uma falha no meio deixa a `silver` com tabelas de cargas diferentes (a coluna `_execucao_id` mostra quais). Rodar de novo corrige.
- O indicador nacional existe apenas como publicado nas metas do Brasil, sem série nem nível de desempenho.
- Anomalias nos dados: ver [perfilamento_bronze.md](perfilamento_bronze.md).
