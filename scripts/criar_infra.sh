#!/usr/bin/env bash
# Prepara a infraestrutura do projeto. Pode ser executado mais de uma vez.
# Uso: bash scripts/criar_infra.sh
set -euo pipefail

cd "$(dirname "$0")/.."
source .env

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

echo "Infraestrutura pronta."
