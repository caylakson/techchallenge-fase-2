-- Uma linha por território, rede, ano da edição e ano da meta.
-- INCLUDE NULLS: meta ausente continua registrada como nula (não vira zero nem some).
CREATE OR REPLACE TABLE `{projeto}.{staging}.metas` AS
WITH unificadas AS (
  SELECT
    'brasil' AS territorio_tipo, 'BR' AS territorio_id, ano, rede, taxa_alfabetizacao,
    percentual_participacao, CAST(NULL AS INT64) AS nivel_alfabetizacao, _origem,
    meta_alfabetizacao_2024, meta_alfabetizacao_2025, meta_alfabetizacao_2026,
    meta_alfabetizacao_2027, meta_alfabetizacao_2028, meta_alfabetizacao_2029,
    meta_alfabetizacao_2030
  FROM `{projeto}.bronze.meta_alfabetizacao_brasil`
  WHERE execucao = @execucao
  UNION ALL
  SELECT
    'uf', UPPER(TRIM(sigla_uf)), ano, rede, taxa_alfabetizacao,
    percentual_participacao, CAST(NULL AS INT64), _origem,
    meta_alfabetizacao_2024, meta_alfabetizacao_2025, meta_alfabetizacao_2026,
    meta_alfabetizacao_2027, meta_alfabetizacao_2028, meta_alfabetizacao_2029,
    meta_alfabetizacao_2030
  FROM `{projeto}.bronze.meta_alfabetizacao_uf`
  WHERE execucao = @execucao
  UNION ALL
  SELECT
    'municipio', TRIM(id_municipio), ano, rede, taxa_alfabetizacao,
    percentual_participacao, nivel_alfabetizacao, _origem,
    meta_alfabetizacao_2024, meta_alfabetizacao_2025, meta_alfabetizacao_2026,
    meta_alfabetizacao_2027, meta_alfabetizacao_2028, meta_alfabetizacao_2029,
    meta_alfabetizacao_2030
  FROM `{projeto}.bronze.meta_alfabetizacao_municipio`
  WHERE execucao = @execucao
),
longas AS (
  SELECT *
  FROM unificadas
  UNPIVOT INCLUDE NULLS (
    meta_alfabetizacao FOR ano_meta IN (
      meta_alfabetizacao_2024 AS 2024, meta_alfabetizacao_2025 AS 2025,
      meta_alfabetizacao_2026 AS 2026, meta_alfabetizacao_2027 AS 2027,
      meta_alfabetizacao_2028 AS 2028, meta_alfabetizacao_2029 AS 2029,
      meta_alfabetizacao_2030 AS 2030
    )
  )
)
SELECT
  territorio_tipo,
  territorio_id,
  TRIM(rede) AS rede,
  ano AS ano_edicao,
  ano_meta,
  meta_alfabetizacao,
  taxa_alfabetizacao,
  percentual_participacao,
  nivel_alfabetizacao,
  -- Referência: a primeira edição com a meta preenchida
  meta_alfabetizacao IS NOT NULL AND ROW_NUMBER() OVER (
    PARTITION BY territorio_tipo, territorio_id, LOWER(TRIM(rede)), ano_meta
    ORDER BY IF(meta_alfabetizacao IS NULL, 1, 0), ano
  ) = 1 AS edicao_referencia,
  _origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM longas
