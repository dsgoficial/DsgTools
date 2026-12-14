#!/usr/bin/env bash
# Roda os módulos de teste dentro do container, um processo por módulo, pelo
# tests/run_local.py, e sai com 1 se algum falhar.
#
#   ./exec.sh             módulos que passam hoje (o que bloqueia o merge)
#   ./exec.sh quebrados   módulos com falhas já registradas em tests/README.md
#   ./exec.sh tests.x ... módulos escolhidos
#
# Os módulos rodam em paralelo, DSG_JOBS por vez (padrão: os núcleos da máquina).
# Cada um já é um processo com perfil e banco de autenticação próprios, e a saída
# de cada um é impressa inteira quando ele termina, sem se misturar com a dos
# outros. DSG_JOBS=1 volta a rodar um por vez.
set -uo pipefail
cd "$(dirname "$0")"

PASSAM=(
  tests.test_TravisTest
  tests.test_EnvironmentSetterAlgorithms
  tests.test_ExternalFilesHandler
  tests.test_OtherAlgorithms
  tests.test_credentialStore
  tests.test_edgvDbCreation
  tests.test_extractElevationPoints
  tests.test_fmeRemovido
  tests.test_graphHandler
  tests.test_identifyGapsAndOverlapsEdgeXor
  tests.test_layerIdentityAndReviewBatch
  tests.test_layerInspector
  tests.test_networkGuard
  tests.test_postgisDb_refactor
  tests.test_postgisSqlGeneratorSafety
  tests.test_processingWidgets
  tests.test_rasterHandler
  tests.test_sap3CorrectionAlgs
  tests.test_sqlInjectionCount
  tests.test_terrainHandler
)

# Estado conhecido em tests/README.md. O test_ValidationAlgorithms grava nos GPKG
# de testing_datasets/ e expected_outputs/: roda sozinho, em job próprio.
QUEBRADOS=(
  tests.test_ValidationAlgorithms
)

case "${1:-}" in
  "") MODULOS=("${PASSAM[@]}") ;;
  quebrados) MODULOS=("${QUEBRADOS[@]}") ;;
  *) MODULOS=("$@") ;;
esac

JOBS=${DSG_JOBS:-$(nproc 2>/dev/null || echo 4)}
LOGS=$(mktemp -d)
trap 'rm -rf "$LOGS"' EXIT

rodar() {
  local modulo=$1
  # perfil e banco de autenticação descartáveis por módulo: o test_credentialStore
  # se recusa a rodar sem eles, para não tocar o perfil real
  docker exec dsgtools-testing-env sh -c "
    export QGIS_CUSTOM_CONFIG_PATH=\$(mktemp -d) QGIS_AUTH_DB_DIR_PATH=\$(mktemp -d)
    python3 tests/run_local.py $modulo" >"$LOGS/$modulo.log" 2>&1
  echo $? >"$LOGS/$modulo.rc"
}

inicio=$SECONDS
for modulo in "${MODULOS[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do
    wait -n
  done
  rodar "$modulo" &
done
wait

falhas=()
for modulo in "${MODULOS[@]}"; do
  rc=$(cat "$LOGS/$modulo.rc")
  echo "::group::$modulo"
  cat "$LOGS/$modulo.log"
  echo "::endgroup::"
  if [ "$rc" -ne 0 ]; then
    echo "::error::$modulo falhou (código $rc)"
    falhas+=("$modulo")
  else
    echo "$modulo: OK"
  fi
done
echo "${#MODULOS[@]} módulos em $((SECONDS - inicio)) s, $JOBS por vez"

if [ ${#falhas[@]} -gt 0 ]; then
  echo "Falharam ${#falhas[@]} de ${#MODULOS[@]} módulos: ${falhas[*]}"
  exit 1
fi
echo "Todos os ${#MODULOS[@]} módulos passaram"
