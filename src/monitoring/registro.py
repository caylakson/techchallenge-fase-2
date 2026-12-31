"""Métricas de execução e resultados de qualidade, persistidos no BigQuery.

Só acrescenta linhas (WRITE_APPEND): o histórico das execuções nunca é apagado.
"""
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from google.cloud import bigquery

from src import config

DATASET = "controle"


def _campos(*definicoes):
    return [bigquery.SchemaField(nome, tipo) for nome, tipo in definicoes]


SCHEMAS = {
    "execucoes": _campos(
        ("execucao_id", "STRING"),
        ("execucao_origem", "STRING"),
        ("camada", "STRING"),
        ("etapa", "STRING"),
        ("tabela", "STRING"),
        ("inicio", "TIMESTAMP"),
        ("fim", "TIMESTAMP"),
        ("duracao_s", "FLOAT"),
        ("linhas_entrada", "INTEGER"),
        ("linhas_saida", "INTEGER"),
        ("bytes_processados", "INTEGER"),
        ("status", "STRING"),
        ("erro", "STRING"),
        ("job_id", "STRING"),
    ),
    "qualidade": _campos(
        ("execucao_id", "STRING"),
        ("execucao_origem", "STRING"),
        ("registrado_em", "TIMESTAMP"),
        ("regra", "STRING"),
        ("tabela", "STRING"),
        ("tipo", "STRING"),
        ("detalhe", "STRING"),
        ("valor", "FLOAT"),
        ("limiar", "FLOAT"),
        ("resultado", "STRING"),
    ),
}


def novo_execucao_id() -> str:
    """Identificador em UTC; a ordem alfabética é também a ordem no tempo."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def nome_tabela(tabela: str) -> str:
    return f"{config.PROJECT_ID}.{DATASET}.{tabela}"


def preparar(client: bigquery.Client) -> None:
    """Cria o dataset e as tabelas de controle, se ainda não existirem."""
    dataset = bigquery.Dataset(f"{config.PROJECT_ID}.{DATASET}")
    dataset.location = config.LOCATION
    client.create_dataset(dataset, exists_ok=True)
    for tabela, schema in SCHEMAS.items():
        client.create_table(bigquery.Table(nome_tabela(tabela), schema=schema), exists_ok=True)


def gravar(client: bigquery.Client, tabela: str, linhas: list) -> None:
    if not linhas:
        return
    job_config = bigquery.LoadJobConfig(schema=SCHEMAS[tabela], write_disposition="WRITE_APPEND")
    client.load_table_from_json(
        linhas, nome_tabela(tabela), job_config=job_config, location=config.LOCATION
    ).result()


@contextmanager
def etapa(
    client: bigquery.Client,
    execucao_id: str,
    camada: str,
    nome: str,
    tabela: Optional[str] = None,
    execucao_origem: Optional[str] = None,
):
    """Mede uma etapa e grava o resultado, com sucesso ou falha.

    Quem usa preenche o dicionário devolvido (linhas, bytes, job_id).
    A exceção original é sempre relançada: falha nunca vira sucesso.
    """
    metricas = {}
    inicio = datetime.now(timezone.utc)

    def registrar(status: str, erro: Optional[str] = None) -> None:
        fim = datetime.now(timezone.utc)
        gravar(client, "execucoes", [{
            "execucao_id": execucao_id,
            "execucao_origem": execucao_origem,
            "camada": camada,
            "etapa": nome,
            "tabela": tabela,
            "inicio": inicio.isoformat(),
            "fim": fim.isoformat(),
            "duracao_s": (fim - inicio).total_seconds(),
            "linhas_entrada": metricas.get("linhas_entrada"),
            "linhas_saida": metricas.get("linhas_saida"),
            "bytes_processados": metricas.get("bytes_processados"),
            "status": status,
            "erro": erro,
            "job_id": metricas.get("job_id"),
        }])

    try:
        yield metricas
    except Exception as erro:
        try:
            registrar("FALHA", str(erro)[:2000])
        except Exception as falha_registro:
            print(f"Aviso: falha não registrada em {DATASET}: {falha_registro}", file=sys.stderr)
        raise
    registrar(metricas.get("status", "SUCESSO"))
