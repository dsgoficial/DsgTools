#!/usr/bin/env bash
# Roda os módulos de teste dentro do container, um processo por módulo, pelo
# tests/run_local.py, e sai com 1 se algum falhar.
#
#   ./exec.sh             módulos que passam hoje (o que bloqueia o merge)
#   ./exec.sh quebrados   módulos com falhas já registradas em tests/README.md
#   ./exec.sh tests.x ... módulos escolhidos
set -uo pipefail
cd "$(dirname "$0")"

PASSAM=(
  tests.test_TravisTest
  tests.test_EnvironmentSetterAlgorithms
  tests.test_credentialStore
  tests.test_edgvDbCreation
  tests.test_extractElevationPoints
  tests.test_fmeRemovido
  tests.test_layerIdentityAndReviewBatch
  tests.test_layerInspector
  tests.test_networkGuard
  tests.test_postgisDb_refactor
  tests.test_postgisSqlGeneratorSafety
  tests.test_processingWidgets
  tests.test_sap3CorrectionAlgs
  tests.test_sqlInjectionCount
  tests.test_terrainHandler
)

# Estado conhecido em tests/README.md. O test_ValidationAlgorithms grava nos GPKG
# de testing_datasets/ e expected_outputs/, por isso roda por último.
QUEBRADOS=(
  tests.test_CustomButtonSetup
  tests.test_DsgToolsProcessingModel
  tests.test_ExternalFilesHandler
  tests.test_OtherAlgorithms
  tests.test_graphHandler
  tests.test_identifyGapsAndOverlapsEdgeXor
  tests.test_rasterHandler
  tests.test_ValidationAlgorithms
)

case "${1:-}" in
  "") MODULOS=("${PASSAM[@]}") ;;
  quebrados) MODULOS=("${QUEBRADOS[@]}") ;;
  *) MODULOS=("$@") ;;
esac

falhas=()
for modulo in "${MODULOS[@]}"; do
  echo "::group::$modulo"
  # perfil e banco de autenticação descartáveis por módulo: o test_credentialStore
  # se recusa a rodar sem eles, para não tocar o perfil real
  docker exec -t dsgtools-testing-env sh -c "
    export QGIS_CUSTOM_CONFIG_PATH=\$(mktemp -d) QGIS_AUTH_DB_DIR_PATH=\$(mktemp -d)
    python3 tests/run_local.py $modulo"
  rc=$?
  echo "::endgroup::"
  if [ $rc -ne 0 ]; then
    echo "::error::$modulo falhou (código $rc)"
    falhas+=("$modulo")
  else
    echo "$modulo: OK"
  fi
done

if [ ${#falhas[@]} -gt 0 ]; then
  echo "Falharam ${#falhas[@]} de ${#MODULOS[@]} módulos: ${falhas[*]}"
  exit 1
fi
echo "Todos os ${#MODULOS[@]} módulos passaram"
