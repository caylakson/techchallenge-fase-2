#!/usr/bin/env bash
# Prepara a infraestrutura do projeto. Pode ser executado mais de uma vez.
# Uso: bash scripts/criar_infra.sh
set -euo pipefail

cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  echo "Arquivo .env não encontrado. Rode: cp .env.example .env e preencha." >&2
  exit 1
fi
source .env
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID no .env}"
: "${GCS_BUCKET:?defina GCS_BUCKET no .env}"
GCP_LOCATION="${GCP_LOCATION:-US}"

echo "Ativando as APIs..."
gcloud services enable bigquery.googleapis.com storage.googleapis.com \
  --project="$GCP_PROJECT_ID"

if gcloud storage buckets describe "gs://$GCS_BUCKET" > /dev/null 2>&1; then
  echo "Bucket gs://$GCS_BUCKET já existe."
else
  echo "Criando o bucket gs://$GCS_BUCKET..."
  gcloud storage buckets create "gs://$GCS_BUCKET" \
    --project="$GCP_PROJECT_ID" \
    --location="$GCP_LOCATION" \
    --uniform-bucket-level-access \
    --public-access-prevention
fi

if gcloud pubsub topics describe avisos-metas --project="$GCP_PROJECT_ID" > /dev/null 2>&1; then
# Tópico: onde os avisos são publicados
if gcloud pubsub topics describe avisos-metas --project="$GCP_PROJECT_ID" > /dev/null 2>&1; then
  echo "Tópico já existe."
else
  gcloud pubsub topics create avisos-metas --project="$GCP_PROJECT_ID"
fi

# Assinatura: a fila de onde o consumidor lê
if gcloud pubsub subscriptions describe avisos-metas-sub --project="$GCP_PROJECT_ID" > /dev/null 2>&1; then
  echo "Assinatura já existe."
else
  gcloud pubsub subscriptions create avisos-metas-sub \
    --topic=avisos-metas \
    --project="$GCP_PROJECT_ID"
fi

echo "Infraestrutura pronta."