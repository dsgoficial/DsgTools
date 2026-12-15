#!/usr/bin/env bash
# Sobe o container do QGIS e instala as dependências Python do plugin.
# A imagem sai de QGIS_IMAGE (padrão qgis/qgis:4.2, ver docker-compose.yml).
set -euo pipefail
cd "$(dirname "$0")"

docker compose up -d
echo "Imagem: $(docker inspect -f '{{.Config.Image}}' dsgtools-testing-env)"

# pelo apt, e não pelo pip: o python do sistema recusa pip fora de venv (PEP 668)
docker exec -t dsgtools-testing-env sh -c "apt-get update -qq && \
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  python3-networkx python3-numpy python3-scipy python3-psycopg2 python3-shapely python3-yaml \
  python3-coverage"

# diagnóstico: onde a imagem põe o pacote qgis e o plugin Processing
docker exec -t dsgtools-testing-env sh -c \
  "echo PYTHONPATH=\$PYTHONPATH; python3 --version; \
   find / -path /proc -prune -o \( -path '*/qgis/__init__.py' -o -path '*/plugins/processing/__init__.py' \) -print 2>/dev/null"

docker exec -t dsgtools-testing-env sh -c \
  "qgis --version 2>/dev/null | head -1; python3 -c 'from qgis.core import Qgis; print(\"QGIS\", Qgis.version())'"
echo 'Container pronto'
