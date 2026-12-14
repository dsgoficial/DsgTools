#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo 'Parando o container'
docker compose down
