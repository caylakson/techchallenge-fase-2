"""Camada Bronze: copia as tabelas da fonte para o bucket, em Parquet.

Cada execução grava em uma pasta própria e nunca apaga a anterior.
Depois desta etapa, rode criar_tabelas_externas (na primeira vez) e validar.

Uso, na raiz do projeto: python -m src.bronze.ingest_batch
"""
from google.cloud import bigquery

from src import config
from src.monitoring import registro


def montar_destino(tabela: str, data: str, execucao_id: str) -> str:
    """Endereço, no bucket, onde os arquivos da tabela serão gravados."""
    return (
        f"gs://{config.BUCKET}/bronze/{tabela}/"
        f"data_ingestao={data}/execucao={execucao_id}/*.parquet"
    )


def montar_select(tabela: str, execucao_id: str) -> str:
    """Lê a tabela de origem, sem alterar valores, e acrescenta 3 colunas de controle."""
    return f"""
        SELECT
          {config.COLUNAS.get(tabela, "*")},
          CURRENT_TIMESTAMP() AS _ingestao_ts,
          '{execucao_id}' AS _execucao_id,
          'oficial' AS _origem
        FROM `{config.TABELAS_FONTE[tabela]}`
    """


def contar_fonte(client: bigquery.Client, tabela: str) -> int:
    """Linhas visíveis na origem no momento da ingestão."""
    sql = f"SELECT COUNT(*) AS n FROM `{config.TABELAS_FONTE[tabela]}`"
    return list(client.query(sql, location=config.LOCATION).result())[0]["n"]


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
    linhas = contar_fonte(client, tabela)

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
        "linhas_entrada": linhas,
        "bytes_processados": estimativa.total_bytes_processed,
        "job_id": job.job_id,
    }


def main() -> None:
    execucao_id = registro.novo_execucao_id()
    data = f"{execucao_id[:4]}-{execucao_id[4:6]}-{execucao_id[6:8]}"
    client = bigquery.Client(project=config.PROJECT_ID)
    registro.preparar(client)

    print(f"[bronze] execução {execucao_id}", flush=True)
    total_mb = 0.0
    for tabela in config.TABELAS_FONTE:
        with registro.etapa(client, execucao_id, "bronze", "ingestao", tabela) as m:
            m.update(exportar_tabela(client, tabela, data, execucao_id))
        mb = m["bytes_processados"] / 1e6
        total_mb += mb
        print(
            f"[bronze] {tabela}: {m['linhas_entrada']:,} linhas na origem | "
            f"{mb:.1f} MB | job {m['job_id']}",
            flush=True,
        )
    print(f"[bronze] exportadas {len(config.TABELAS_FONTE)} tabelas, {total_mb:.1f} MB lidos")
    print("[bronze] próximo passo: python -m src.bronze.validar")


if __name__ == "__main__":
    main()
