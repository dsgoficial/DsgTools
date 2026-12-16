#!/usr/bin/env bash
# Roda os módulos de teste dentro do container, um processo por módulo, pelo
# tests/run_local.py, e sai com 1 se algum falhar.
#
#   ./exec.sh             todos os módulos (o que bloqueia o merge)
#   ./exec.sh tests.x ... módulos escolhidos
#
# Com DSG_COVERAGE=1, mede a cobertura do provider de algoritmos
# (DsgTools/core/DSGToolsProcessingAlgs) e deixa em .coverage-report/ o resumo
# em Markdown (resumo.md) e o relatório HTML (html/).
#
# Os módulos rodam em paralelo, DSG_JOBS por vez (padrão: os núcleos da máquina).
# Cada um já é um processo com perfil e banco de autenticação próprios, e a saída
# de cada um é impressa inteira quando ele termina, sem se misturar com a dos
# outros. DSG_JOBS=1 volta a rodar um por vez.
set -uo pipefail
cd "$(dirname "$0")"

PASSAM=(
  tests.test_TravisTest
  tests.test_algRunnerLayerRegistration
  tests.test_EnvironmentSetterAlgorithms
  tests.test_ExternalFilesHandler
  tests.test_OtherAlgorithms
  tests.test_basicGeometryAlgs
  tests.test_editAlgs
  tests.test_flagAlgs
  tests.test_affine
  tests.test_attributeHandler
  tests.test_customTableSelector
  tests.test_dsgtools_workflow
  tests.test_featureHandler
  tests.test_geometryHandler
  tests.test_layerHandler
  tests.test_layerLoaderFactory
  tests.test_loadLayersFromServer
  tests.test_spatialRule
  tests.test_workflow_gui
  tests.test_workflow_item
  tests.test_credentialStore
  tests.test_edgvDbCreation
  tests.test_extractElevationPoints
  tests.test_fmeRemovido
  tests.test_graphHandler
  tests.test_identifyGapsAndOverlapsEdgeXor
  tests.test_layerIdentityAndReviewBatch
  tests.test_layerInspector
  tests.test_layerManagementAlgs
  tests.test_networkGuard
  tests.test_postgisDb_refactor
  tests.test_postgisSqlGeneratorSafety
  tests.test_processingWidgets
  tests.test_providerContract
  tests.test_providerEmptyInput
  tests.test_rasterHandler
  tests.test_sap3CorrectionAlgs
  tests.test_sqlInjectionCount
  tests.test_terrainHandler
  # lê os GeoJSON de testing_datasets/ e expected_outputs/, que nenhum outro
  # módulo usa: pode rodar junto com os demais
  tests.test_ValidationAlgorithms
)

case "${1:-}" in
  "") MODULOS=("${PASSAM[@]}") ;;
  *) MODULOS=("$@") ;;
esac

JOBS=${DSG_JOBS:-$(nproc 2>/dev/null || echo 4)}
LOGS=$(mktemp -d)
trap 'rm -rf "$LOGS"' EXIT

PYTHON=python3
if [ "${DSG_COVERAGE:-0}" = 1 ]; then
  # um arquivo de dados por processo (--parallel-mode), juntados no fim
  docker exec dsgtools-testing-env rm -rf /repo/.coverage-data /repo/.coverage-report
  PYTHON="python3 -m coverage run --parallel-mode --data-file=/repo/.coverage-data/cov \
    --source=DsgTools/core/DSGToolsProcessingAlgs"
fi

rodar() {
  local modulo=$1
  # perfil e banco de autenticação descartáveis por módulo: o test_credentialStore
  # se recusa a rodar sem eles, para não tocar o perfil real
  docker exec dsgtools-testing-env sh -c "
    export QGIS_CUSTOM_CONFIG_PATH=\$(mktemp -d) QGIS_AUTH_DB_DIR_PATH=\$(mktemp -d)
    $PYTHON tests/run_local.py $modulo" >"$LOGS/$modulo.log" 2>&1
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

if [ "${DSG_COVERAGE:-0}" = 1 ]; then
  docker exec dsgtools-testing-env sh -c '
    cd /repo && mkdir -p .coverage-report &&
    python3 -m coverage combine --quiet --data-file=.coverage-data/cov .coverage-data &&
    python3 -m coverage html --quiet --data-file=.coverage-data/cov -d .coverage-report/html &&
    { echo "### Cobertura do provider de algoritmos"; echo;
      echo "Total: $(python3 -m coverage report --data-file=.coverage-data/cov --format=total)%"; echo;
      echo "<details><summary>Por arquivo</summary>"; echo;
      python3 -m coverage report --data-file=.coverage-data/cov --format=markdown --sort=cover;
      echo; echo "</details>"; } > .coverage-report/resumo.md' ||
    echo "::warning::não foi possível gerar o relatório de cobertura"
fi

if [ ${#falhas[@]} -gt 0 ]; then
  echo "Falharam ${#falhas[@]} de ${#MODULOS[@]} módulos: ${falhas[*]}"
  exit 1
fi
echo "Todos os ${#MODULOS[@]} módulos passaram"
