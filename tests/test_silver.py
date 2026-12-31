from unittest.mock import MagicMock

import pytest

from src.monitoring import registro
from src.quality import regras
from src.silver import transformar


def cliente(valor=0):
    """Cliente BigQuery falso: toda consulta devolve uma linha com `valor`."""
    client = MagicMock()
    linha = {"valor": valor, "execucao": "20260101T000000Z"}
    client.query.return_value.result.return_value = [linha]
    client.query.return_value.job_id = "job"
    client.query.return_value.total_bytes_processed = 0
    client.get_table.return_value.num_rows = 1
    return client


def linhas_gravadas(client, tabela):
    return [
        linha
        for chamada in client.load_table_from_json.call_args_list
        if chamada.args[1].endswith(f".{tabela}")
        for linha in chamada.args[0]
    ]


def test_sql_das_transformacoes():
    transformacoes = transformar.carregar_transformacoes()
    # metas vem antes das tabelas que a consultam
    assert sorted(t for t, _ in transformacoes) == sorted(regras.CHAVES)
    for _, sql in transformacoes:
        assert "{projeto}" not in sql and "{staging}" not in sql
        assert "@execucao" in sql


def test_le_apenas_execucao_completa():
    client = cliente()
    assert transformar.ultima_execucao_completa(client) == "20260101T000000Z"
    assert "status = 'COMPLETA'" in client.query.call_args.args[0]


@pytest.mark.parametrize("minimo,maximo,valor,esperado", [
    (None, 0, 0, "APROVADA"),
    (None, 0, 1, "REPROVADA"),
    (95, None, 95, "APROVADA"),
    (95, None, 94.9, "REPROVADA"),
    (95, None, None, "REPROVADA"),
])
def test_classificacao_bloqueante(minimo, maximo, valor, esperado):
    regra = regras.Regra("r", "t", regras.BLOQUEANTE, "", minimo, maximo)
    assert regras.classificar(regra, valor) == esperado


def test_informativa_nunca_bloqueia():
    regra = regras.Regra("r", "t", regras.INFORMATIVA, "")
    assert regras.classificar(regra, 999) == "INFO"


def test_regra_reprovada_impede_publicacao_e_fica_registrada():
    client = cliente(valor=50)  # viola limiares máximos 0 e mínimos 95/100
    with pytest.raises(regras.QualidadeReprovada):
        transformar.executar(client)
    client.copy_table.assert_not_called()
    assert any(r["resultado"] == "REPROVADA" for r in linhas_gravadas(client, "qualidade"))
    ultima = linhas_gravadas(client, "execucoes")[-1]
    assert (ultima["etapa"], ultima["status"]) == ("qualidade", "FALHA")


def test_aprovada_publica_todas_as_tabelas(monkeypatch):
    monkeypatch.setattr(regras, "avaliar", lambda *args: [])
    client = cliente()
    transformar.executar(client)
    assert client.copy_table.call_count == len(regras.CHAVES)


def test_etapa_relanca_o_erro_original_mesmo_se_o_registro_falhar():
    client = MagicMock()
    client.load_table_from_json.side_effect = RuntimeError("sem registro")
    with pytest.raises(ValueError, match="erro original"):
        with registro.etapa(client, "id", "silver", "x"):
            raise ValueError("erro original")
