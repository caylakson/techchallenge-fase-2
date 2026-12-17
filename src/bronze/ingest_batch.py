"""Camada Bronze: copia as 7 tabelas da fonte para o bucket, em Parquet.

Cada execução grava em uma pasta própria e nunca apaga a anterior.
Uso, na raiz do projeto: python -m src.bronze.ingest_batch
"""
import time
from datetime import datetime, timezone

from google.cloud import bigquery

from src import config


def montar_destino(tabela: str, data: str, execucao_id: str) -> str:
    """Endereço, no bucket, onde os arquivos da tabela serão gravados."""
    return (
        f"gs://{config.BUCKET}/bronze/{tabela}/"
        f"data_ingestao={data}/execucao={execucao_id}/*.parquet"
    )


def montar_select(tabela: str, execucao_id: str) -> str:
    """Lê a tabela inteira, sem alterar, e acrescenta 3 colunas de controle."""
    return f"""
        SELECT
          *,
          CURRENT_TIMESTAMP() AS _ingestao_ts,
          '{execucao_id}' AS _execucao_id,
          'oficial' AS _origem
        FROM `{config.SOURCE_DATASET}.{tabela}`
    """


def exportar_tabela(client: bigquery.Client, tabela: str, data: str, execucao_id: str) -> dict:
    """Exporta uma tabela para o bucket e devolve as métricas."""
    select = montar_select(tabela, execucao_id)
    destino = montar_destino(tabela, data, execucao_id)

    # Dry run: estima os bytes lidos, sem executar nem cobrar
    estimativa = client.query(
        select,
        job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
        location=config.LOCATION,
    )

    inicio = time.monotonic()
    job = client.query(
        f"""
        EXPORT DATA OPTIONS (
          uri = '{destino}',
          format = 'PARQUET',
          compression = 'SNAPPY',
          overwrite = false
        ) AS {select}
        """,
        location=config.LOCATION,
    )
    job.result()  # espera terminar; se falhar, o erro interrompe o script

    return {
        "tabela": tabela,
        "linhas": client.get_table(f"{config.SOURCE_DATASET}.{tabela}").num_rows,
        "mb_lidos": estimativa.total_bytes_processed / 1e6,
        "duracao_s": time.monotonic() - inicio,
        "job_id": job.job_id,
    }


def main() -> None:
    agora = datetime.now(timezone.utc)
    data = agora.strftime("%Y-%m-%d")
    execucao_id = agora.strftime("%Y%m%dT%H%M%SZ")
    client = bigquery.Client(project=config.PROJECT_ID)

    print(f"Bronze: execução {execucao_id}")
    total_mb = 0
    for tabela in config.TABELAS_FONTE:
        r = exportar_tabela(client, tabela, data, execucao_id)
        total_mb += r["mb_lidos"]
        print(
            f"  {r['tabela']}: {r['linhas']:,} linhas | {r['mb_lidos']:.1f} MB | "
            f"{r['duracao_s']:.1f} s | job {r['job_id']}"
        )
    print(f"Concluído: {len(config.TABELAS_FONTE)} tabelas, {total_mb:.1f} MB lidos")


if __name__ == "__main__":
    main()
