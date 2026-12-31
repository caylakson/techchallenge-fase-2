import json
import sys
import uuid
from datetime import datetime, timezone

from src.config import PROJECT_ID, TOPICO_EVENTOS


def criar_evento(id_municipio, nova_meta):
    return {
        "id_evento": str(uuid.uuid4()),
        "criado_em": datetime.now(timezone.utc).isoformat(),
        "id_municipio": id_municipio,
        "rede": "Municipal",
        "ano_meta": 2027,
        "nova_meta": nova_meta,
    }


def main():
    valido = criar_evento("3550308", 82.5)
    invalido = criar_evento("3550308", 500)
    eventos = [valido, valido, invalido]  # o 2º é a repetição

    if "--sem-enviar" in sys.argv:
        for evento in eventos:
            print(json.dumps(evento))
        return

    from google.cloud import pubsub_v1

    publicador = pubsub_v1.PublisherClient()
    topico = publicador.topic_path(PROJECT_ID, TOPICO_EVENTOS)

    for evento in eventos:
        dados = json.dumps(evento).encode("utf-8")
        id_mensagem = publicador.publish(topico, dados).result()
        print(f"publicado {evento['id_evento']} (mensagem {id_mensagem})")


if __name__ == "__main__":
    main()