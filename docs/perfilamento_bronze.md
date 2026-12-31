# Perfilamento da Bronze

Execução `20261227T011757Z`, validada como COMPLETA (8 tabelas, contagem dos arquivos igual à da origem).
Saídas completas em `evidencias/perfilamento_bronze.log`.

## Volume

| Tabela | Linhas |
|---|---|
| alunos | 6.090.791 |
| municipio | 36.411 |
| meta_alfabetizacao_municipio | 10.704 |
| diretorio_municipio | 5.571 |
| meta_alfabetizacao_uf | 81 |
| uf | 80 |
| dicionario | 27 |
| meta_alfabetizacao_brasil | 3 |

Ingestão: 428,1 MB lidos.

## Premissas confirmadas

- `rede` é código no indicador e texto nas metas.
- Presença, preenchimento e alfabetizado usam `0`/`1`.
- Sem chaves repetidas; todo município existe no diretório (quando informado).
- `alfabetizado` é coerente com o corte de 743 em todos os avaliados; não há proficiência zero.
- A edição de 2025 das metas do Brasil arredonda 59,9 para 60,0.

## Anomalias

| Achado | Tratamento |
|---|---|
| A meta "Pública" de UF corresponde à rede 5, "Pública (Estadual e Municipal)": 26 de 27 UFs com a mesma taxa (diferença até 0,5) | Corrigido: coluna `rede_meta` nos indicadores |
| Não há edição 2025 das metas municipais; a junção por ano daria 0% em 2025 | Corrigido: a correspondência é por território e rede; a participação continua por ano |
| `uf` tem apenas 2025; `municipio` tem 2023 a 2025 | Limitação da fonte |
| 628 alunos de 2025 sem município, escola e rede (510 presentes, 118 ausentes) | Separados em `silver.alunos_quarentena`; a carga reprova se passarem de 0,1% |

## Correspondência do indicador municipal (rede Municipal) com as metas

| Ano | Linhas | Com meta |
|---|---|---|
| 2023 | 5.448 | 97,32% |
| 2024 | 5.448 | 98,24% |
| 2025 | 5.500 | 97,00% |

O limiar de 95% fica mantido: cobre os municípios sem meta publicada (de 2% a 3%).
