CREATE OR REPLACE TABLE `{projeto}.{staging}.municipio_ref` AS
SELECT
  TRIM(id_municipio) AS id_municipio,
  TRIM(nome) AS nome_municipio,
  TRIM(id_uf) AS id_uf,
  UPPER(TRIM(sigla_uf)) AS sigla_uf,
  TRIM(nome_uf) AS nome_uf,
  TRIM(nome_regiao) AS nome_regiao,
  _origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM `{projeto}.bronze.diretorio_municipio`
WHERE execucao = @execucao
