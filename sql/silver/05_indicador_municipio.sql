CREATE OR REPLACE TABLE `{projeto}.{staging}.indicador_municipio` AS
WITH base AS (
  SELECT
    * REPLACE (TRIM(id_municipio) AS id_municipio),
    NULLIF(TRIM(serie), '') AS serie_codigo,
    NULLIF(TRIM(rede), '') AS rede_codigo
  FROM `{projeto}.bronze.municipio`
  WHERE execucao = @execucao
),
dic AS (
  SELECT coluna, chave, valor
  FROM `{projeto}.{staging}.dicionario`
  WHERE tabela = 'municipio'
),
traduzida AS (
  SELECT
    b.*,
    IF(b.serie_codigo IS NULL, NULL, IFNULL(s.valor, 'desconhecido')) AS serie_nome,
    IF(b.rede_codigo IS NULL, NULL, IFNULL(r.valor, 'desconhecido')) AS rede_nome,
    -- Recorte equivalente nas metas: 3 = Municipal; 5 = Pública (Estadual e Municipal)
    CASE b.rede_codigo WHEN '3' THEN 'municipal' WHEN '5' THEN 'pública' END AS rede_meta
  FROM base AS b
  LEFT JOIN dic AS s ON s.coluna = 'serie' AND s.chave = b.serie_codigo
  LEFT JOIN dic AS r ON r.coluna = 'rede' AND r.chave = b.rede_codigo
),
-- Uma linha por território, rede e edição (a tabela metas tem uma por ano de meta)
participacao AS (
  SELECT DISTINCT territorio_id, LOWER(rede) AS rede, ano_edicao, percentual_participacao
  FROM `{projeto}.{staging}.metas`
  WHERE territorio_tipo = 'municipio'
)
SELECT
  t.ano,
  t.id_municipio,
  m.nome_municipio,
  m.sigla_uf,
  m.nome_regiao,
  t.serie_codigo,
  t.serie_nome AS serie,
  t.rede_codigo,
  t.rede_nome AS rede,
  t.rede_meta,
  t.taxa_alfabetizacao,
  t.media_portugues,
  t.proporcao_aluno_nivel_0, t.proporcao_aluno_nivel_1, t.proporcao_aluno_nivel_2,
  t.proporcao_aluno_nivel_3, t.proporcao_aluno_nivel_4, t.proporcao_aluno_nivel_5,
  t.proporcao_aluno_nivel_6, t.proporcao_aluno_nivel_7, t.proporcao_aluno_nivel_8,
  p.percentual_participacao,
  q.territorio_id IS NOT NULL AS tem_meta_par,
  t._origem,
  @execucao AS _execucao_id,
  CURRENT_TIMESTAMP() AS _processado_ts
FROM traduzida AS t
LEFT JOIN `{projeto}.{staging}.municipio_ref` AS m ON m.id_municipio = t.id_municipio
LEFT JOIN participacao AS p
  ON p.territorio_id = t.id_municipio
  AND p.rede = t.rede_meta
  AND p.ano_edicao = t.ano
-- A trajetória de metas vale para qualquer ano do indicador (não há edição municipal de 2025)
LEFT JOIN (SELECT DISTINCT territorio_id, rede FROM participacao) AS q
  ON q.territorio_id = t.id_municipio
  AND q.rede = t.rede_meta
