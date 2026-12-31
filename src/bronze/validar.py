"""Confere os arquivos da Bronze e marca a execução como COMPLETA.

Conta as linhas lidas dos Parquet de uma execução e compara com a contagem da
origem registrada na ingestão. A Silver só lê execuções marcadas como COMPLETA.

Uso: python -m src.bronze.validar [--execucao 20260101T000000Z]
"""
import argparse
from typing import Optional

from google.cloud import bigquery

from src import config
from src.monitoring import registro


class ExecucaoIncompleta(RuntimeError):
    pass


def ultima_ingestao(client: bigquery.Client) -> str:
    sql = f"""
        SELECT MAX(execucao_id) AS execucao
        FROM `{registro.nome_tabela('execucoes')}`
        WHERE camada = 'bronze' AND etapa = 'ingestao'
    """
    execucao = list(client.query(sql, location=config.LOCATION).result())[0]["execucao"]
    if not execucao:
        raise ExecucaoIncompleta("Nenhuma ingestão registrada. Rode src.bronze.ingest_batch.")
    return execucao


def _parametro(execucao: str) -> bigquery.QueryJobConfig:
    return bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("execucao", "STRING", execucao)]
    )


def linhas_esperadas(client: bigquery.Client, execucao: str) -> dict:
    sql = f"""
        SELECT tabela, linhas_entrada
        FROM `{registro.nome_tabela('execucoes')}`
        WHERE camada = 'bronze' AND etapa = 'ingestao'
          AND status = 'SUCESSO' AND execucao_id = @execucao
    """
    linhas = client.query(sql, job_config=_parametro(execucao), location=config.LOCATION).result()
    return {linha["tabela"]: linha["linhas_entrada"] for linha in linhas}


def linhas_nos_arquivos(client: bigquery.Client, tabela: str, execucao: str) -> int:
    sql = f"""
        SELECT COUNT(*) AS n
        FROM `{config.PROJECT_ID}.bronze.{tabela}`
        WHERE execucao = @execucao
    """
    job = client.query(sql, job_config=_parametro(execucao), location=config.LOCATION)
    return list(job.result())[0]["n"]


def comparar(esperadas: dict, gravadas: dict) -> list:
    """Devolve a lista de problemas; vazia significa execução completa."""
    problemas = []
    for tabela in config.TABELAS_FONTE:
        if tabela not in esperadas:
            problemas.append(f"{tabela}: sem ingestão com sucesso")
        elif gravadas.get(tabela) != esperadas[tabela]:
            problemas.append(
                f"{tabela}: origem {esperadas[tabela]}, arquivos {gravadas.get(tabela)}"
            )
    return problemas


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execucao", help="padrão: a ingestão mais recente")
    args = parser.parse_args(argv)

    client = bigquery.Client(project=config.PROJECT_ID)
    registro.preparar(client)
    execucao = args.execucao or ultima_ingestao(client)

    with registro.etapa(client, execucao, "bronze", "validacao") as m:
        esperadas = linhas_esperadas(client, execucao)
        gravadas = {t: linhas_nos_arquivos(client, t, execucao) for t in esperadas}
        m["linhas_entrada"] = sum(esperadas.values())
        m["linhas_saida"] = sum(gravadas.values())
        for tabela, n in gravadas.items():
            print(f"[bronze] {tabela}: origem {esperadas[tabela]:,} | arquivos {n:,}", flush=True)
        problemas = comparar(esperadas, gravadas)
        if problemas:
            raise ExecucaoIncompleta("; ".join(problemas))
        m["status"] = "COMPLETA"

    print(f"[bronze] execução {execucao} COMPLETA")


if __name__ == "__main__":
    main()
