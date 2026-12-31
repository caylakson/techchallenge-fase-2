-- O resultado nacional só é publicado na tabela de metas do Brasil.
CREATE OR REPLACE TABLE `{projeto}.{staging}.indicador_brasil` AS
SELECT
  ano,
  TRIM(rede) AS rede,
  taxa_alfabetizacao,
  percentual_participacao,
  _origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM `{projeto}.bronze.meta_alfabetizacao_brasil`
WHERE execucao = @execucao
