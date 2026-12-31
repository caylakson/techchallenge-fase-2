"""Cria as tabelas externas da camada Bronze no BigQuery.

Cada tabela externa aponta para os arquivos Parquet que o ingest_batch.py
gravou no bucket. Nenhum dado é copiado: o BigQuery lê os arquivos
no momento de cada consulta.

Uso (de dentro da pasta do repositório):
    python -m src.bronze.criar_tabelas_externas
"""
from google.cloud import bigquery

from src import config

DATASET = "bronze"


def montar_sql_dataset() -> str:
    """Devolve o SQL que cria o dataset da Bronze, se ele ainda não existir."""
    return (
        f"CREATE SCHEMA IF NOT EXISTS `{config.PROJECT_ID}.{DATASET}`\n"
        f"OPTIONS (location = '{config.LOCATION}')"
    )


def montar_sql_tabela(tabela: str) -> str:
    """Devolve o SQL que cria (ou recria) a tabela externa de uma tabela da fonte."""
    # Pasta do bucket onde o ingest_batch.py grava essa tabela.
    # Usa DATASET porque a pasta da camada no bucket tem o mesmo nome: bronze/
    prefixo = f"gs://{config.BUCKET}/{DATASET}/{tabela}"
    return (
        f"CREATE OR REPLACE EXTERNAL TABLE `{config.PROJECT_ID}.{DATASET}.{tabela}`\n"
        "WITH PARTITION COLUMNS (data_ingestao DATE, execucao STRING)\n"
        "OPTIONS (\n"
        "  format = 'PARQUET',\n"
        f"  uris = ['{prefixo}/*'],\n"
        f"  hive_partition_uri_prefix = '{prefixo}',\n"
        # Toda consulta precisa escolher a execução: evita somar cargas repetidas
        "  require_hive_partition_filter = true\n"
        ")"
    )


def main() -> None:
    client = bigquery.Client(project=config.PROJECT_ID)

    print(f"[bronze] dataset {config.PROJECT_ID}.{DATASET}: criando se não existir...", flush=True)
    client.query(montar_sql_dataset(), location=config.LOCATION).result()

    for tabela in config.TABELAS_FONTE:
        job = client.query(montar_sql_tabela(tabela), location=config.LOCATION)
        job.result()
        print(f"[bronze] {tabela}: tabela externa criada | job {job.job_id}", flush=True)

    print(f"[bronze] {len(config.TABELAS_FONTE)} tabelas externas prontas.", flush=True)


if __name__ == "__main__":
    main()