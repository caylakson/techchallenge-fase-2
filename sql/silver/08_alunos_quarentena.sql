-- Alunos que a fonte publica sem município ou escola: guardados à parte, sem tratamento,
-- para não entrarem nas análises nem serem descartados.
CREATE OR REPLACE TABLE `{projeto}.{staging}.alunos_quarentena` AS
SELECT
  *
  EXCEPT (_ingestao_ts, _execucao_id, _origem, data_ingestao, execucao),
  IF(NULLIF(TRIM(id_municipio), '') IS NULL, 'sem_municipio', 'sem_escola') AS motivo,
  _origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM `{projeto}.bronze.alunos`
WHERE execucao = @execucao
  AND (NULLIF(TRIM(id_municipio), '') IS NULL OR NULLIF(TRIM(id_escola), '') IS NULL)
