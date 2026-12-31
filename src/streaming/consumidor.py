from datetime import datetime, timezone

from google.api_core.exceptions import DeadlineExceeded
from google.cloud import bigquery, pubsub_v1

from src.config import ASSINATURA_EVENTOS, LOCATION, PROJECT_ID
from src.monitoring import registro

TABELA = f"{PROJECT_ID}.bronze.eventos_meta"

ESQUEMA = [
    bigquery.SchemaField("payload", "STRING"),
    bigquery.SchemaField("message_id", "STRING"),
    bigquery.SchemaField("ingerido_em", "TIMESTAMP"),
    bigquery.SchemaField("_execucao_id", "STRING"),
    bigquery.SchemaField("_origem", "STRING"),
]


def montar_linha(mensagem, execucao_id):
    return {
        "payload": mensagem.data.decode("utf-8", errors="replace"),
        "message_id": mensagem.message_id,
        "ingerido_em": datetime.now(timezone.utc).isoformat(),
        "_execucao_id": execucao_id,
        "_origem": "simulado",
    }


def consumir(execucao_id):
    bq = bigquery.Client(project=PROJECT_ID, location=LOCATION)
    dataset = bigquery.Dataset(f"{PROJECT_ID}.bronze")
    dataset.location = LOCATION
    bq.create_dataset(dataset, exists_ok=True)

    config = bigquery.LoadJobConfig(
        schema=ESQUEMA, write_disposition="WRITE_APPEND"
    )
    total = 0

    with pubsub_v1.SubscriberClient() as assinante:
        fila = assinante.subscription_path(PROJECT_ID, ASSINATURA_EVENTOS)

        while True:
            # 1. busca um micro-lote
            try:
                resposta = assinante.pull(
                    request={"subscription": fila, "max_messages": 100},
                    timeout=30,
                )
            except DeadlineExceeded:
                break
            recebidas = resposta.received_messages
            if not recebidas:
                break

            ids_ack = [r.ack_id for r in recebidas]
            # dá mais tempo para gravar antes de a mensagem voltar à fila
            assinante.modify_ack_deadline(
                request={"subscription": fila, "ack_ids": ids_ack,
                         "ack_deadline_seconds": 60}
            )

            # 2 e 3. registra a hora da ingestão e grava na Bronze
            linhas = [montar_linha(r.message, execucao_id) for r in recebidas]
            job = bq.load_table_from_json(linhas, TABELA, job_config=config)
            job.result()

            # 4. só agora confirma o recebimento
            assinante.acknowledge(
                request={"subscription": fila, "ack_ids": ids_ack}
            )
            total += len(linhas)
            print(f"lote gravado: {len(linhas)} linhas (job {job.job_id})")

    print(f"execucao {execucao_id}: {total} linhas em {TABELA}")
    return total


def main():
    bq = bigquery.Client(project=PROJECT_ID, location=LOCATION)
    registro.preparar(bq)
    execucao_id = registro.novo_execucao_id()

    with registro.etapa(bq, execucao_id, "bronze",
                        "consumo_streaming", "eventos_meta") as m:
        total = consumir(execucao_id)
        m["linhas_entrada"] = total
        m["linhas_saida"] = total


if __name__ == "__main__":
    main()