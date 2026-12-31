from src import config
from src.bronze import criar_tabelas_externas, ingest_batch, validar


def test_ingere_as_oito_tabelas():
    assert len(config.TABELAS_FONTE) == 8
    assert "diretorio_municipio" in config.TABELAS_FONTE


def test_cada_execucao_grava_em_pasta_propria():
    destino = ingest_batch.montar_destino("uf", "2026-01-02", "20260102T030405Z")
    assert "data_ingestao=2026-01-02/execucao=20260102T030405Z/" in destino


def test_diretorio_nao_le_todas_as_colunas():
    sql = ingest_batch.montar_select("diretorio_municipio", "x")
    assert "centroide" not in sql and "*" not in sql


def test_tabela_externa_exige_filtro_de_execucao():
    sql = criar_tabelas_externas.montar_sql_tabela("uf")
    assert "require_hive_partition_filter = true" in sql
    assert "execucao STRING" in sql


def test_execucao_completa_nao_tem_problemas():
    contagens = {t: 10 for t in config.TABELAS_FONTE}
    assert validar.comparar(contagens, contagens) == []


def test_contagem_diferente_ou_tabela_ausente_reprova():
    esperadas = {t: 10 for t in config.TABELAS_FONTE}
    del esperadas["uf"]
    gravadas = dict(esperadas, alunos=9)
    assert len(validar.comparar(esperadas, gravadas)) == 2
