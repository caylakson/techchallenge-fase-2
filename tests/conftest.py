import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Valores fictícios: os testes não acessam a nuvem
os.environ["GCP_PROJECT_ID"] = "projeto-teste"
os.environ["GCS_BUCKET"] = "bucket-teste"
os.environ["GCP_LOCATION"] = "US"
