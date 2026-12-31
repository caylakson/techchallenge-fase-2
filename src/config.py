"""Configuração central do projeto.

Lê os identificadores de ambiente (projeto, região, bucket) do arquivo .env.
Nenhum outro arquivo do projeto deve ter esses valores escritos diretamente.
"""
import os

from dotenv import load_dotenv

load_dotenv()


def _obrigatoria(nome: str) -> str:
    """Lê uma variável de ambiente; se não existir, para o programa com erro claro."""
    valor = os.getenv(nome)
    if not valor:
        raise RuntimeError(
            f"Variável de ambiente {nome} não definida. "
            "Copie .env.example para .env e preencha."
        )
    return valor


PROJECT_ID = _obrigatoria("GCP_PROJECT_ID")
LOCATION = os.getenv("GCP_LOCATION", "US")
BUCKET = _obrigatoria("GCS_BUCKET")

SOURCE_DATASET = "basedosdados.br_inep_avaliacao_alfabetizacao"

# Tabelas ingeridas: nome na Bronze -> tabela completa de origem.
# São as 6 entidades exigidas pelo desafio, o dicionário e o diretório de
# municípios (nome, UF e região, que o dataset do desafio não traz).
TABELAS_FONTE = {
    nome: f"{SOURCE_DATASET}.{nome}"
    for nome in (
        "uf",
        "municipio",
        "alunos",
        "meta_alfabetizacao_brasil",
        "meta_alfabetizacao_uf",
        "meta_alfabetizacao_municipio",
        "dicionario",
    )
}
TABELAS_FONTE["diretorio_municipio"] = "basedosdados.br_bd_diretorios_brasil.municipio"

# Tabelas em que não lemos todas as colunas (o padrão é "*")
COLUNAS = {
    "diretorio_municipio": "id_municipio, nome, id_uf, sigla_uf, nome_uf, nome_regiao",
}
# Pub/Sub (streaming)
TOPICO_EVENTOS = "avisos-metas"
ASSINATURA_EVENTOS = "avisos-metas-sub"