# Pipeline de dados da alfabetização no Brasil

Tech Challenge, Fase 2 (POSTECH). Pipeline em arquitetura medalhão no Google Cloud,
com os dados de alfabetização do INEP publicados pela
[Base dos Dados](https://basedosdados.org) (`br_inep_avaliacao_alfabetizacao`).

## Estado do projeto

| Parte | Situação |
|---|---|
| Bronze (ingestão batch) | Implementada |
| Silver, qualidade e métricas | Implementadas e executadas no Google Cloud ([evidências](evidencias/)) |
| Streaming, Gold, alertas, orquestração | Planejados |

```
basedosdados (BigQuery público)
  └─ ingest_batch ─────────▶ gs://<bucket>/bronze/<tabela>/data_ingestao=…/execucao=…/
                               └─ tabelas externas: dataset bronze
                                    └─ validar: marca a execução como COMPLETA
                                         └─ transformar: silver_staging ─▶ regras ─▶ silver
                             métricas e qualidade ─▶ dataset controle
```

## 1. Pré-requisitos

- Python 3.9 ou superior (recomendado 3.11 ou superior)
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- Projeto no Google Cloud com faturamento ativo
- Permissões para ativar APIs, criar bucket, criar datasets e rodar jobs
  (o papel de Proprietário ou Editor do projeto é suficiente)

## 2. Configuração

Clone o repositório e entre na pasta. Todos os comandos abaixo rodam **na raiz do projeto**.

```bash
git clone https://github.com/caylakson/techchallenge-fase-2.git
```
```bash
cd techchallenge-fase-2
```
```bash
python3 -m venv .venv
```
```bash
source .venv/bin/activate
```
```bash
pip install -r requirements-dev.txt
```

Faça os dois logins: o primeiro é usado pelo `gcloud`, o segundo pelo código Python.

```bash
gcloud auth login
```
```bash
gcloud auth application-default login
```

Crie o arquivo de configuração e preencha:

```bash
cp .env.example .env
```

| Variável | O que é |
|---|---|
| `GCP_PROJECT_ID` | ID do projeto (não o nome) |
| `GCP_LOCATION` | `US`, pois a fonte está nos EUA |
| `GCS_BUCKET` | Nome do bucket, único no mundo (ex.: `<id-do-projeto>-lake`) |

O `.env` não é versionado. Nunca coloque chaves ou credenciais no repositório.

## 3. Execução

Siga a ordem. Cada etapa depende da anterior.

### 3.1 Infraestrutura
Ativa as APIs e cria o bucket. Pode rodar mais de uma vez.

```bash
bash scripts/criar_infra.sh
```

### 3.2 Ingestão (Bronze)
Exporta as 8 tabelas em Parquet, em uma pasta nova a cada execução.

```bash
python -m src.bronze.ingest_batch
```

### 3.3 Tabelas externas
Necessário na primeira vez, ou quando a definição mudar. Vem depois da ingestão
porque precisa de arquivos no bucket.

```bash
python -m src.bronze.criar_tabelas_externas
```

As consultas na Bronze **exigem** filtrar a execução:

```sql
SELECT COUNT(*) FROM `SEU_PROJETO.bronze.alunos` WHERE execucao = '20260101T000000Z'
```

### 3.4 Validação da Bronze
Conta as linhas nos arquivos e compara com a origem. Sem esse passo, a Silver não lê a execução.

```bash
python -m src.bronze.validar
```

Esperado ao final: `[bronze] execução <id> COMPLETA`.

### 3.5 Silver
Transforma, valida e publica.

```bash
python -m src.silver.transformar
```

Esperado (trecho de uma execução real):

```
[silver] alunos: 6,090,163 linhas no staging
[silver] alunos_quarentena: 628 linhas no staging
[silver] qualidade aprovada (74 verificações)
[silver] alunos: publicada
```

Ao final há uma linha `publicada` para cada uma das 8 tabelas. Para conferir:

```sql
SELECT table_id, row_count FROM `SEU_PROJETO.silver.__TABLES__` ORDER BY table_id
```

## 4. Rodar de novo

Repita 3.2, 3.4 e 3.5.

- **Bronze:** acumula. Cada execução grava em uma pasta própria, com `overwrite = false`.
- **Silver:** é substituída, e somente depois que todas as regras bloqueantes passam.
- **Controle:** acumula (`WRITE_APPEND`).
- **Fonte atualizada:** entra na próxima ingestão; execuções antigas permanecem.

## 5. Qualidade e monitoramento

Regras bloqueantes interrompem o processo com erro e impedem a publicação;
informativas só registram. A lista e os limiares estão em [docs/silver.md](docs/silver.md).

Para demonstrar o bloqueio (duplica 5 linhas no staging e **deve terminar com erro**):

```bash
python -m src.silver.transformar --simular-falha
```

Saída real:

```
[silver] SIMULAÇÃO: 5 linhas duplicadas em indicador_uf
src.quality.regras.QualidadeReprovada: indicador_uf.chave_unica_e_preenchida=5.0 (limiar 0); indicador_uf.linhas_preservadas=5.0 (limiar 0)
```

A `silver` publicada não é alterada. Resultados:

```sql
SELECT * FROM `SEU_PROJETO.controle.qualidade` ORDER BY registrado_em DESC
```
```sql
SELECT execucao_id, camada, etapa, tabela, status, duracao_s, linhas_entrada, linhas_saida, erro
FROM `SEU_PROJETO.controle.execucoes` ORDER BY inicio DESC
```

Ainda **não há alerta automático**: a falha aparece no terminal e nas tabelas de controle.

## 6. Testes

Não acessam a nuvem nem precisam de `.env`.

```bash
python -m pytest
```

## 7. Problemas comuns

| Mensagem ou sintoma | Solução |
|---|---|
| `Arquivo .env não encontrado` ou `Variável de ambiente … não definida` | Copie `.env.example` para `.env` e preencha |
| `DefaultCredentialsError` | `gcloud auth application-default login` |
| `403` / `Access Denied` | Confira o projeto no `.env` e as permissões da conta |
| Erro ao criar o bucket: nome em uso | Escolha outro `GCS_BUCKET` |
| `Nenhuma execução COMPLETA da Bronze` | Rode 3.2 e 3.4 |
| `Cannot query over table … without a filter` | Filtre por `execucao` ou `data_ingestao` |
| `QualidadeReprovada` | Veja `controle.qualidade`; o staging fica disponível para investigação |

## 8. Custo e limpeza

O custo vem do armazenamento no bucket e no BigQuery e dos bytes lidos pelas consultas.
Volumes medidos em uma execução:

| Item | Medido |
|---|---|
| Ingestão: bytes lidos | 428 MB |
| Transformações da Silver: bytes lidos | 969 MB |
| Bucket, por ingestão (Parquet) | cerca de 125 MB |
| Dataset `silver` (lógico) | 939 MB (o `silver_staging` ocupa outro tanto) |

As consultas das regras de qualidade não entram nesses números, e o custo em
reais ainda não foi estimado. Cada ingestão soma arquivos ao bucket.

Para remover os recursos criados. **Atenção: a remoção é definitiva e apaga o histórico.**

```bash
bq rm -r -f SEU_PROJETO:silver_staging
```
```bash
bq rm -r -f SEU_PROJETO:silver
```
```bash
bq rm -r -f SEU_PROJETO:bronze
```
```bash
bq rm -r -f SEU_PROJETO:controle
```
```bash
gcloud storage rm -r gs://SEU_BUCKET
```

## 9. Estrutura, fonte e limitações

```
scripts/        infraestrutura
src/bronze/     ingestão, tabelas externas, validação
src/silver/     execução das transformações
src/quality/    regras de qualidade
src/monitoring/ registro de métricas
sql/silver/     uma transformação por arquivo
tests/          testes locais
docs/           decisões técnicas
evidencias/     logs de execução
```

**Forma de acesso à fonte:** consultas no BigQuery, já que os dados estão lá. Não há
download local nem transferência entre nuvens; o custo é o de bytes lidos na ingestão.
Atualizações da fonte são capturadas na execução seguinte.

**Limitações conhecidas:**

- Execução manual, em sequência; sem orquestração nem agendamento.
- A publicação da Silver copia uma tabela por vez, sem transação única.
- O diretório de municípios é uma fonte extra (`br_bd_diretorios_brasil.municipio`).
- Streaming e Gold ainda não existem.
