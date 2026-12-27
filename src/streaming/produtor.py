import uuid
from datetime import datetime, timezone

aviso = {
    "id": str(uuid.uuid4()),  # gera um código aleatório e único
    "criado_em": datetime.now(timezone.utc).isoformat(),  # data e hora de agora
    "cidade": "São Paulo",
    "nova_meta": 82.5,
}

print("Chegou:", aviso)
print("Chegou de novo:", aviso)

ids_vistos = []

aviso_ruim = {
    "id": str(uuid.uuid4()),
    "criado_em": datetime.now(timezone.utc).isoformat(),
    "cidade": "São Paulo",
    "nova_meta": 500,
}

def receber(aviso):
    if aviso["id"] in ids_vistos:
        print("repetido, ignorar")
    elif aviso["nova_meta"] < 0 or aviso["nova_meta"] > 100:
        print("aviso ruim, ignorar")
    else:
        print("novo")
        ids_vistos.append(aviso["id"]) 

receber(aviso)
receber(aviso)
receber(aviso_ruim)