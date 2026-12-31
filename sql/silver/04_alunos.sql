-- Alunos sem município ou escola vão para alunos_quarentena (08).
-- Proficiência zero não existe na escala Saeb: vira nulo e fica marcada.
CREATE OR REPLACE TABLE `{projeto}.{staging}.alunos`
PARTITION BY RANGE_BUCKET(ano, GENERATE_ARRAY(2020, 2041, 1))
CLUSTER BY id_municipio, rede
AS
WITH base AS (
  SELECT
    ano,
    TRIM(id_municipio) AS id_municipio,
    TRIM(id_escola) AS id_escola,
    TRIM(id_aluno) AS id_aluno,
    NULLIF(TRIM(caderno), '') AS caderno,
    NULLIF(TRIM(serie), '') AS serie_codigo,
    NULLIF(TRIM(rede), '') AS rede_codigo,
    NULLIF(TRIM(presenca), '') AS presenca_codigo,
    NULLIF(TRIM(preenchimento_caderno), '') AS preenchimento_codigo,
    NULLIF(TRIM(alfabetizado), '') AS alfabetizado_codigo,
    proficiencia,
    peso_aluno,
    _origem
  FROM `{projeto}.bronze.alunos`
  WHERE execucao = @execucao
    AND NULLIF(TRIM(id_municipio), '') IS NOT NULL
    AND NULLIF(TRIM(id_escola), '') IS NOT NULL
),
dic AS (
  SELECT coluna, chave, valor
  FROM `{projeto}.{staging}.dicionario`
  WHERE tabela = 'alunos'
)
SELECT
  b.ano,
  b.id_municipio,
  b.id_escola,
  b.id_aluno,
  b.caderno,
  b.serie_codigo,
  IF(b.serie_codigo IS NULL, NULL, IFNULL(s.valor, 'desconhecido')) AS serie,
  b.rede_codigo,
  IF(b.rede_codigo IS NULL, NULL, IFNULL(r.valor, 'desconhecido')) AS rede,
  b.presenca_codigo,
  CASE b.presenca_codigo WHEN '1' THEN TRUE WHEN '0' THEN FALSE END AS presente,
  b.preenchimento_codigo,
  CASE b.preenchimento_codigo WHEN '1' THEN TRUE WHEN '0' THEN FALSE END AS caderno_preenchido,
  b.alfabetizado_codigo,
  CASE b.alfabetizado_codigo WHEN '1' THEN TRUE WHEN '0' THEN FALSE END AS alfabetizado,
  NULLIF(b.proficiencia, 0) AS proficiencia,
  IFNULL(b.proficiencia = 0, FALSE) AS proficiencia_zero,
  b.peso_aluno,
  IFNULL(
    b.presenca_codigo = '1' AND b.preenchimento_codigo = '1' AND b.proficiencia > 0,
    FALSE
  ) AS avaliado,
  b._origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM base AS b
LEFT JOIN dic AS s ON s.coluna = 'serie' AND s.chave = b.serie_codigo
LEFT JOIN dic AS r ON r.coluna = 'rede' AND r.chave = b.rede_codigo
