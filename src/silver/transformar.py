"""Camada Silver: transforma a última execução COMPLETA da Bronze.

Fluxo: grava em silver_staging -> valida -> só então copia para silver.
Se uma regra bloqueante falhar, a silver anterior fica como estava.

Uso: python -m src.silver.transformar [--simular-falha]
"""
import argparse
from pathlib import Path
from typing import Optional

from google.cloud import bigquery

from src import config
from src.monitoring import registro
from src.quality import regras

STAGING = "silver_staging"
DATASET = "silver"
PASTA_SQL = Path(__file__).resolve().parents[2] / "sql" / "silver"


def carregar_transformacoes() -> list:
    """Devolve [(tabela, sql)] na ordem do número no nome do arquivo."""
    return [
        (
            arquivo.stem.split("_", 1)[1],
            arquivo.read_text(encoding="utf-8").format(projeto=config.PROJECT_ID, staging=STAGING),
        )
        for arquivo in sorted(PASTA_SQL.glob("*.sql"))
    ]


def ultima_execucao_completa(client: bigquery.Client) -> str:
    sql = f"""
        SELECT MAX(execucao_id) AS execucao
        FROM `{registro.nome_tabela('execucoes')}`
        WHERE camada = 'bronze' AND etapa = 'validacao' AND status = 'COMPLETA'
    """
    execucao = list(client.query(sql, location=config.LOCATION).result())[0]["execucao"]
    if not execucao:
        raise RuntimeError(
            "Nenhuma execução COMPLETA da Bronze. Rode src.bronze.ingest_batch "
            "e src.bronze.validar."
        )
    return execucao


def criar_datasets(client: bigquery.Client) -> None:
    for nome in (STAGING, DATASET):
        dataset = bigquery.Dataset(f"{config.PROJECT_ID}.{nome}")
        dataset.location = config.LOCATION
        client.create_dataset(dataset, exists_ok=True)


def simular_falha(client: bigquery.Client) -> None:
    """Duplica linhas no staging para demonstrar o bloqueio da publicação."""
    tabela = f"{config.PROJECT_ID}.{STAGING}.indicador_uf"
    client.query(
        f"INSERT INTO `{tabela}` SELECT * FROM `{tabela}` LIMIT 5", location=config.LOCATION
    ).result()
    print("[silver] SIMULAÇÃO: 5 linhas duplicadas em indicador_uf", flush=True)


def publicar(client: bigquery.Client, tabela: str) -> None:
    job_config = bigquery.CopyJobConfig(write_disposition="WRITE_TRUNCATE")
    client.copy_table(
        f"{config.PROJECT_ID}.{STAGING}.{tabela}",
        f"{config.PROJECT_ID}.{DATASET}.{tabela}",
        job_config=job_config,
        location=config.LOCATION,
    ).result()


def executar(client: bigquery.Client, simular: bool = False) -> None:
    execucao_id = registro.novo_execucao_id()
    origem = ultima_execucao_completa(client)
    criar_datasets(client)
    print(f"[silver] execução {execucao_id} | Bronze {origem}", flush=True)

    def medir(etapa, tabela=None):
        return registro.etapa(client, execucao_id, "silver", etapa, tabela, origem)

    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("execucao", "STRING", origem)]
    )
    transformacoes = carregar_transformacoes()
    for tabela, sql in transformacoes:
        with medir("transformacao", tabela) as m:
            job = client.query(sql, job_config=job_config, location=config.LOCATION)
            job.result()
            m["job_id"] = job.job_id
            m["bytes_processados"] = job.total_bytes_processed
            m["linhas_saida"] = client.get_table(
                f"{config.PROJECT_ID}.{STAGING}.{tabela}"
            ).num_rows
        print(f"[silver] {tabela}: {m['linhas_saida']:,} linhas no staging", flush=True)

    if simular:
        simular_falha(client)

    with medir("qualidade"):
        resultados = regras.avaliar(client, STAGING, execucao_id, origem)
    print(f"[silver] qualidade aprovada ({len(resultados)} verificações)", flush=True)

    for tabela, _ in transformacoes:
        with medir("publicacao", tabela):
            publicar(client, tabela)
        print(f"[silver] {tabela}: publicada", flush=True)


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--simular-falha", action="store_true",
        help="duplica linhas no staging para mostrar a regra bloqueante agindo",
    )
    args = parser.parse_args(argv)

    client = bigquery.Client(project=config.PROJECT_ID)
    registro.preparar(client)
    executar(client, args.simular_falha)


if __name__ == "__main__":
    main()
