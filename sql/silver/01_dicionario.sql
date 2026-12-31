-- Uma linha por (tabela, coluna, chave): joins com o dicionário não multiplicam linhas.
-- n_significados > 1 é bloqueado pela regra de qualidade.
CREATE OR REPLACE TABLE `{projeto}.{staging}.dicionario` AS
SELECT
  LOWER(TRIM(id_tabela)) AS tabela,
  LOWER(TRIM(nome_coluna)) AS coluna,
  TRIM(chave) AS chave,
  MIN(TRIM(valor)) AS valor,
  COUNT(DISTINCT LOWER(TRIM(valor))) AS n_significados,
  ANY_VALUE(_origem) AS _origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM `{projeto}.bronze.dicionario`
WHERE execucao = @execucao
GROUP BY tabela, coluna, chave
