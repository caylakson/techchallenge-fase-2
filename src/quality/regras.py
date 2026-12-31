"""Regras de qualidade da Silver, avaliadas no staging antes da publicação.

Cada consulta devolve uma ou mais linhas com a coluna `valor` (e, opcionalmente,
`detalhe`). Bloqueante: fora do limiar, a publicação não acontece.
Informativa: só fica registrada em controle.qualidade.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from google.cloud import bigquery

from src import config
from src.monitoring import registro

BLOQUEANTE = "BLOQUEANTE"
INFORMATIVA = "INFORMATIVA"
ANOS_DE_META = 7  # 2024 a 2030
MAXIMO_QUARENTENA_PCT = 0.1  # medido em 2026-12: 0,01% dos alunos

CHAVES = {
    "dicionario": ["tabela", "coluna", "chave"],
    "municipio_ref": ["id_municipio"],
    "metas": ["territorio_tipo", "territorio_id", "rede", "ano_edicao", "ano_meta"],
    "alunos": ["ano", "id_municipio", "id_escola", "id_aluno"],
    "indicador_municipio": ["ano", "id_municipio", "serie", "rede"],
    "indicador_uf": ["ano", "sigla_uf", "serie", "rede"],
    "indicador_brasil": ["ano", "rede"],
    "alunos_quarentena": ["ano", "id_aluno"],
}

# Colunas cuja ausência de tradução ou código inesperado reprova a carga
DESCONHECIDOS = {
    "alunos": (
        "serie = 'desconhecido' OR rede = 'desconhecido' "
        "OR presenca_codigo NOT IN ('0', '1') "
        "OR preenchimento_codigo NOT IN ('0', '1') "
        "OR alfabetizado_codigo NOT IN ('0', '1')"
    ),
    "indicador_municipio": "serie = 'desconhecido' OR rede = 'desconhecido'",
    "indicador_uf": "serie = 'desconhecido' OR rede = 'desconhecido'",
}

PERCENTUAIS = {
    "indicador_municipio": ["taxa_alfabetizacao", "percentual_participacao"],
    "indicador_uf": ["taxa_alfabetizacao", "percentual_participacao"],
    "indicador_brasil": ["taxa_alfabetizacao", "percentual_participacao"],
    "metas": ["meta_alfabetizacao", "taxa_alfabetizacao", "percentual_participacao"],
}

NULOS = {
    "alunos": ["rede", "presente", "alfabetizado", "proficiencia", "peso_aluno"],
    "indicador_municipio": ["taxa_alfabetizacao", "media_portugues", "percentual_participacao"],
    "indicador_uf": ["taxa_alfabetizacao", "media_portugues", "percentual_participacao"],
    "metas": ["meta_alfabetizacao", "taxa_alfabetizacao"],
}


@dataclass(frozen=True)
class Regra:
    nome: str
    tabela: str
    tipo: str
    sql: str
    minimo: Optional[float] = None
    maximo: Optional[float] = None

    @property
    def limiar(self) -> Optional[float]:
        return self.minimo if self.minimo is not None else self.maximo


class QualidadeReprovada(RuntimeError):
    pass


def montar_regras(staging: str) -> list:
    s = f"{config.PROJECT_ID}.{staging}"
    bronze = f"{config.PROJECT_ID}.bronze"
    regras = []

    def bloqueante(nome, tabela, sql, minimo=None, maximo=None):
        regras.append(Regra(nome, tabela, BLOQUEANTE, sql, minimo, maximo))

    def informativa(nome, tabela, sql):
        regras.append(Regra(nome, tabela, INFORMATIVA, sql))

    for tabela, colunas in CHAVES.items():
        nulas = " OR ".join(f"{c} IS NULL" for c in colunas)
        bloqueante("chave_unica_e_preenchida", tabela, f"""
            SELECT COUNT(*) - COUNT(DISTINCT TO_JSON_STRING(STRUCT({', '.join(colunas)})))
                   + COUNTIF({nulas}) AS valor
            FROM `{s}.{tabela}`""", maximo=0)

    bloqueante("chave_com_um_so_significado", "dicionario", f"""
        SELECT COUNTIF(n_significados > 1) AS valor FROM `{s}.dicionario`""", maximo=0)

    for tabela, condicao in DESCONHECIDOS.items():
        bloqueante("sem_codigo_desconhecido", tabela, f"""
            SELECT COUNTIF({condicao}) AS valor FROM `{s}.{tabela}`""", maximo=0)

    def contar_bronze(tabela):
        return f"(SELECT COUNT(*) FROM `{bronze}.{tabela}` WHERE execucao = @execucao)"

    metas_bronze = " + ".join(
        contar_bronze(f"meta_alfabetizacao_{t}") for t in ("brasil", "uf", "municipio")
    )
    origem = {
        "municipio_ref": contar_bronze("diretorio_municipio"),
        "indicador_municipio": contar_bronze("municipio"),
        "indicador_uf": contar_bronze("uf"),
        "indicador_brasil": contar_bronze("meta_alfabetizacao_brasil"),
        "metas": f"{ANOS_DE_META} * ({metas_bronze})",
    }
    for tabela, esperado in origem.items():
        bloqueante("linhas_preservadas", tabela, f"""
            SELECT ABS((SELECT COUNT(*) FROM `{s}.{tabela}`) - ({esperado})) AS valor""", maximo=0)

    bloqueante("linhas_preservadas", "alunos", f"""
        SELECT ABS((SELECT COUNT(*) FROM `{s}.alunos`)
                   + (SELECT COUNT(*) FROM `{s}.alunos_quarentena`)
                   - {contar_bronze("alunos")}) AS valor""", maximo=0)
    bloqueante("percentual_em_quarentena", "alunos_quarentena", f"""
        SELECT 100 * SAFE_DIVIDE(q.n, q.n + a.n) AS valor
        FROM (SELECT COUNT(*) AS n FROM `{s}.alunos_quarentena`) AS q,
             (SELECT COUNT(*) AS n FROM `{s}.alunos`) AS a""", maximo=MAXIMO_QUARENTENA_PCT)

    bloqueante("codigo_municipio_com_7_digitos", "municipio_ref", f"""
        SELECT COUNTIF(NOT REGEXP_CONTAINS(id_municipio, r'^[0-9]{{7}}$')) AS valor
        FROM `{s}.municipio_ref`""", maximo=0)

    # Taxa de correspondência dos joins (% de linhas que encontraram par)
    def correspondencia(tabela, coluna, referencia, coluna_ref, filtro="TRUE"):
        return f"""
            SELECT 100 * SAFE_DIVIDE(COUNTIF(r.chave IS NOT NULL), COUNT(*)) AS valor
            FROM (SELECT * FROM `{s}.{tabela}` WHERE {filtro}) AS t
            LEFT JOIN (SELECT DISTINCT {coluna_ref} AS chave FROM `{s}.{referencia}`) AS r
              ON r.chave = t.{coluna}"""

    bloqueante("join_municipio_no_diretorio", "alunos",
               correspondencia("alunos", "id_municipio", "municipio_ref", "id_municipio"),
               minimo=100)
    bloqueante("join_municipio_no_diretorio", "indicador_municipio",
               correspondencia("indicador_municipio", "id_municipio", "municipio_ref",
                               "id_municipio"), minimo=100)
    bloqueante("join_municipio_no_diretorio", "metas",
               correspondencia("metas", "territorio_id", "municipio_ref", "id_municipio",
                               "territorio_tipo = 'municipio'"), minimo=100)
    bloqueante("join_uf_no_diretorio", "indicador_uf",
               correspondencia("indicador_uf", "sigla_uf", "municipio_ref", "sigla_uf"),
               minimo=100)
    bloqueante("join_uf_no_diretorio", "metas",
               correspondencia("metas", "territorio_id", "municipio_ref", "sigla_uf",
                               "territorio_tipo = 'uf'"), minimo=100)

    bloqueante("join_indicador_com_metas", "indicador_municipio", f"""
        SELECT 100 * SAFE_DIVIDE(COUNTIF(tem_meta_par), COUNT(*)) AS valor
        FROM `{s}.indicador_municipio` WHERE rede_meta = 'municipal'""", minimo=95)
    bloqueante("join_indicador_com_metas", "indicador_uf", f"""
        SELECT 100 * SAFE_DIVIDE(COUNTIF(tem_meta_par), COUNT(*)) AS valor
        FROM `{s}.indicador_uf`
        WHERE rede_meta = 'pública' AND taxa_alfabetizacao IS NOT NULL""", minimo=100)

    for tabela, colunas in PERCENTUAIS.items():
        fora = " + ".join(f"COUNTIF({c} < 0 OR {c} > 100)" for c in colunas)
        bloqueante("percentual_entre_0_e_100", tabela,
                   f"SELECT {fora} AS valor FROM `{s}.{tabela}`", maximo=0)

    informativa("alfabetizado_diferente_do_corte_743", "alunos", f"""
        SELECT COUNTIF(alfabetizado != (proficiencia >= 743)) AS valor
        FROM `{s}.alunos` WHERE avaliado""")
    informativa("proficiencia_zero", "alunos", f"""
        SELECT COUNTIF(proficiencia_zero) AS valor FROM `{s}.alunos`""")

    for tabela, colunas in NULOS.items():
        itens = ", ".join(
            f"STRUCT('{c}' AS detalhe, "
            f"100 * SAFE_DIVIDE(COUNTIF({c} IS NULL), COUNT(*)) AS valor)"
            for c in colunas
        )
        informativa("percentual_de_nulos", tabela, f"""
            SELECT item.detalhe, item.valor
            FROM (SELECT [{itens}] AS itens FROM `{s}.{tabela}`), UNNEST(itens) AS item""")

    informativa("series_de_meta_que_mudaram_entre_edicoes", "metas", f"""
        SELECT COUNT(*) AS valor FROM (
          SELECT 1 FROM `{s}.metas`
          GROUP BY territorio_tipo, territorio_id, rede, ano_meta
          HAVING MAX(meta_alfabetizacao) - MIN(meta_alfabetizacao) > 0.5
        )""")

    informativa("taxa_dos_microdados_menos_oficial_pp", "indicador_uf", f"""
        WITH recalculada AS (
          SELECT a.ano, m.sigla_uf,
                 100 * SAFE_DIVIDE(SUM(IF(a.alfabetizado, a.peso_aluno, 0)),
                                   SUM(a.peso_aluno)) AS taxa
          FROM `{s}.alunos` AS a
          JOIN `{s}.municipio_ref` AS m USING (id_municipio)
          WHERE a.avaliado AND LOWER(a.rede) IN ('estadual', 'municipal')
          GROUP BY a.ano, m.sigla_uf
        )
        SELECT CONCAT(o.sigla_uf, '/', CAST(o.ano AS STRING)) AS detalhe,
               r.taxa - o.taxa_alfabetizacao AS valor
        FROM `{s}.indicador_uf` AS o
        JOIN recalculada AS r USING (ano, sigla_uf)
        WHERE o.rede_meta = 'pública'""")

    return regras


def classificar(regra: Regra, valor: Optional[float]) -> str:
    """APROVADA/REPROVADA para bloqueantes. Sem valor (tabela vazia) reprova."""
    if regra.tipo == INFORMATIVA:
        return "INFO"
    if valor is None:
        return "REPROVADA"
    if regra.minimo is not None and valor < regra.minimo:
        return "REPROVADA"
    if regra.maximo is not None and valor > regra.maximo:
        return "REPROVADA"
    return "APROVADA"


def avaliar(
    client: bigquery.Client, staging: str, execucao_id: str, execucao_origem: str
) -> list:
    """Executa todas as regras, grava os resultados e reprova se necessário."""
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("execucao", "STRING", execucao_origem)
        ]
    )
    resultados = []
    for regra in montar_regras(staging):
        job = client.query(regra.sql, job_config=job_config, location=config.LOCATION)
        linhas = [dict(linha.items()) for linha in job.result()] or [{"valor": None}]
        for linha in linhas:
            valor = None if linha["valor"] is None else float(linha["valor"])
            resultados.append({
                "execucao_id": execucao_id,
                "execucao_origem": execucao_origem,
                "registrado_em": datetime.now(timezone.utc).isoformat(),
                "regra": regra.nome,
                "tabela": regra.tabela,
                "tipo": regra.tipo,
                "detalhe": linha.get("detalhe"),
                "valor": valor,
                "limiar": regra.limiar,
                "resultado": classificar(regra, valor),
            })

    # Grava antes de reprovar, para o resultado sobreviver à falha
    registro.gravar(client, "qualidade", resultados)

    reprovadas = [r for r in resultados if r["resultado"] == "REPROVADA"]
    if reprovadas:
        raise QualidadeReprovada(
            "; ".join(
                f"{r['tabela']}.{r['regra']}={r['valor']} (limiar {r['limiar']})"
                for r in reprovadas
            )
        )
    return resultados
