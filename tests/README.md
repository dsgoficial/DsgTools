# Testes do DSGTools

Há dois conjuntos, com finalidades e formas de execução diferentes.

## 1. Testes que rodam dentro do QGIS (esta pasta)

Precisam do PyQGIS, então o interpretador tem que ser o do QGIS. Use o
`run_local.py`, que inicializa o QGIS e o Processing, registra o provider do
DSGTools e devolve código de saída (`0` passou, `1` falhou):

```powershell
# Windows
& 'C:\Program Files\QGIS 4.0.0\bin\python-qgis.bat' tests/run_local.py tests.test_terrainHandler
```

```bash
# Linux/macOS
python3 tests/run_local.py tests.test_terrainHandler
```

Um segundo argumento filtra por trecho do nome do teste:

```powershell
& 'C:\Program Files\QGIS 4.0.0\bin\python-qgis.bat' tests/run_local.py tests.test_terrainHandler depression
```

O `run_local.py` descobre os testes com o `TestLoader` padrão, e não pela função
`run_all()` de cada módulo. Isso é proposital: `run_all()` descarta o resultado do
runner, então não há como saber se passou, e ele depende de `unittest.makeSuite`,
removido no Python 3.13 (que é o que o QGIS 4 traz em algumas plataformas).

## 2. Testes de execução por linha de comando (`dsgtools_cli/tests`)

Executam os algoritmos de verdade, headless, via `qgis_process`. Rodam no python
**do sistema** (só usam stdlib + subprocess) e são pulados se o `qgis_process` não
for encontrado:

```bash
pip install pytest
python -m pytest dsgtools_cli/tests -v
```

Veja [`dsgtools_cli/tests/README.md`](../dsgtools_cli/tests/README.md).

## Qual usar para o quê

| | dentro do QGIS (`run_local.py`) | por linha de comando (`dsgtools_cli/tests`) |
|---|---|---|
| Alvo | funções e classes isoladas | o algoritmo inteiro, de ponta a ponta |
| Velocidade | milissegundos | ~10 s por caso |
| Interpretador | python do QGIS | python do sistema |

Ambos valem: o primeiro cobre casos de borda difíceis de montar com dados reais
(empate de altura, banda em sela); o segundo prova que o algoritmo publicado
realmente produz as flags esperadas.

## Na CI

O workflow `unittests` sobe a imagem `qgis/qgis:4.2` (`.docker/`) e roda os
módulos pelo `run_local.py`, um processo por módulo, vários em paralelo
(`DSG_JOBS`, padrão: os núcleos da máquina). O job `test-desktop`, que é o check
obrigatório da master, reprova quando falha um módulo da lista `PASSAM` do
`.docker/exec.sh`; a lista `QUEBRADOS`, o estado conhecido abaixo, roda no job
`test-desktop-known-failures`, em paralelo e sem reprovar. Módulo que sai do
estado conhecido passa para `PASSAM`.
O job `test-desktop-qgis-stable` repete a lista `PASSAM` na versão estável mais
nova do QGIS e também reprova; para bloquear o merge na master, ele precisa estar
entre os checks obrigatórios da proteção do branch.

Para rodar igual à CI, com Docker:

```bash
cd .docker && ./start.sh && ./exec.sh && ./stop.sh
```

## Estado conhecido

Nem todo módulo aqui está saudável. Alguns testes congelaram enquanto o código
seguiu, e só voltaram a ser visíveis quando passaram a ser executados de novo:

- `test_graphHandler.py` — os 4 testes de `BuildAuxFlowGraphTestCase` falham desde
  2023-06-29 (`d5454020`), quando `buildAuxFlowGraph` passou a exigir `nodeIdDict` e
  atributos de aresta (`featid`, `inside_river`). Os grafos do teste são abstratos
  demais para o contrato atual, e os resultados esperados foram escritos antes de a
  ordenação por distância existir — restaurá-los exige rederivar as expectativas com
  conhecimento do domínio de drenagem, não apenas ajustar a chamada. Os outros 5
  testes do módulo passam.
- `test_rasterHandler.py` — 6 dos 8 testes falham com
  `Could not open raster: mock_raster.tif`. O mock de `QgsRasterLayer` devolve um
  nome de arquivo que `readAsNumpy` tenta abrir de verdade no GDAL; ou o mock passa a
  cobrir a leitura, ou o teste precisa de um raster real pequeno em disco.
- `test_postgisDb_refactor.py`: os 67 testes davam erro desde 2026-04-10
  (`4590dd0a`, migração de QSql para psycopg2), porque substituíam `QSqlDatabase` e
  `QSqlQuery`, que o `PostgisDb` não usa mais. Os mocks agora ficam na camada atual:
  o `PsycopgDbAdapter` é substituído por um `MagicMock` com spec, e cada consulta
  recebe um `MockCursor` pelo `db.cursor()`. As afirmações seguem o contrato atual:
  a exceção sobe com o erro do driver, sem o prefixo `Problem ...: ` da versão QSql;
  `implementationVersion` devolve `""` para NULL; e saíram os testes de
  `getAggregationAttributes` e `makeValueRelationDict`, removidos como código morto em
  `ac0a7e48`. Os 62 testes passam.
- `test_ValidationAlgorithms` segue fora da lista que reprova a CI: 7 dos 28 testes
  falham (2026-12-14, QGIS 4.4.0), todos comparando a saída com a esperada; os dois
  de simplificação pulam sem GRASS. Falham `adjustnetworkconnectivity`,
  `deaggregategeometries` e `dissolvepolygonswithsameattributes` (alteram a camada
  de entrada e antes passavam sem comparar nada, porque devolvem `{}`),
  `identifyandfixinvalidgeometries` (2 flags em vez de 3, com outro texto),
  `identifypolygonsliver`, `unbuildpolygonsalgorithm` e
  `buildpolygonsfromcenterpointsandboundariesalgorithm`, este por defeito do
  algoritmo: o campo `combined_attr` tem 200 caracteres e o valor combinado chega a
  207. O módulo grava nos GPKG de `testing_datasets/` e `expected_outputs/`;
  restaure-os com `git checkout -- tests/testing_datasets tests/expected_outputs`
  depois de rodá-lo.
- Consertados em 2026-12-14:
  - `test_ValidationAlgorithms`, no harness: `testAlg` e `testingDataset` viraram
    `runAlgorithmCheck` e `loadTestingDataset`, porque o unittest os rodava como
    teste; o cache de camadas era da classe, e um teste que limpava o projeto
    destruía as camadas do seguinte; o `addControlKey` devolvia uma camada que
    morria com o contexto; os parâmetros de todos os algoritmos eram montados em
    cada teste, abrindo as centenas de tabelas do SpatiaLite (o módulo caiu de
    146 s para 46 s); algoritmos que alteram a entrada e não têm saída são
    comparados pela própria entrada; e os fixtures ganharam os parâmetros que se
    tornaram obrigatórios (`BUILD_CACHE`, `GROUP_BY_SPATIAL_PARTITION`,
    `INVALID_POLYGON_LOCATION`, `UNUSED_BOUNDARY_LINES`). As flags são comparadas
    também sem depender da ordem (o fid de saída segue a ordem de iteração do
    algoritmo). Oito saídas esperadas tiveram o `reason` atualizado, só depois de
    conferir, feição a feição, que geometria e contagem batiam e que a diferença
    era só o nome da camada com o prefixo `cb_`, o valor sem arredondar ou a
    ordem dos ids; o `identifyduplicatedfeatures` e o `identifyduplicatedgeometries`
    passaram a listar os ids em ordem, que antes variava entre execuções.
  - `test_networkGuard` esperava 5 s fixos por teste pelos downloads de SVG; agora
    espera a rede aquietar (nenhuma requisição pendente há 0,3 s), de 56 s para 16 s.
  - `test_CustomButtonSetup` e `test_DsgToolsProcessingModel` foram apagados: testavam
    `customButtonSetup` e `DSGToolsProcessingAlgs.Models`, removidos do plugin em 2021
    e 2024, sem substituto.
  - `test_ExternalFilesHandler` testa o `ExternalFileDownloadProcessor` atual sem rede,
    baixando de uma origem `file://` local e simulando a confirmação.
  - `test_OtherAlgorithms` importava `DsgTools.tests.algorithmsTestBase` e o `nose2`.
    No `algorithmsTestBase`, o `test_algorithms` era um gerador ao estilo do nose: o
    unittest criava o gerador e passava sem rodar nenhum algoritmo do YAML. Agora cada
    item do YAML roda num `subTest`, e o `check_algorithm` do YAML virou
    `check_algorithm_definition`, que o `GenericAlgorithmsTest.check_algorithm`
    escondia. As saídas esperadas de `createframeswithconstraintalgorithm` e
    `gridzonegenerator`, de 2020, foram regeneradas: faltava a moldura `SD-22-V`, que
    cobre 11.364 km² do polígono de entrada, e a grade deixou de ser densificada. As
    molduras são comparadas pelo `inom`, porque a ordem de saída varia.
  - `test_identifyGapsAndOverlapsEdgeXor` lia a camada de saída depois que o contexto
    do Processing a destruía; agora a tira do contexto com `takeResultLayer`.
  - `test_rasterHandler` usava mocks que nunca chegavam ao GDAL; agora usa um GeoTIFF
    2x2 e camadas em memória reais.
  - `test_graphHandler`: o `buildAuxFlowGraph` passou a exigir `nodeIdDict` e o
    `featid` das arestas. No caso 3, o grafo esperado nunca foi consistente (repetia
    `(17, 18)` e não tinha a aresta 17-26), e o teste passou a exigir um fluxo válido:
    toda aresta orientada, sem ciclo, nascentes sem entrada, fozes sem saída e todo nó
    escoando para uma foz.
- Os demais módulos ainda usam `unittest.makeSuite` em `run_all()`. Não afeta o
  `run_local.py`, mas quebra em Python 3.13 por outros caminhos.

### O código de saída do `run_local.py`

Até 2026-11-05 o QGIS 4.2.1 caía na saída do runner no Windows (0xC0000374, heap
corrompido, ou 0xC0000409) depois de imprimir o veredito, mesmo com todos os testes
passando. A causa era haver duas `QgsApplication` no processo: o runner criava a
sua, e cada módulo que chama `qgis.testing.start_app()` no import criava outra,
porque o `start_app()` só enxerga a aplicação que ele próprio criou, e registrava um
segundo `exitQgis()` no `atexit`. Agora o runner cria a aplicação pelo próprio
`start_app(cleanup=False)`, os módulos recebem a mesma instância, e o runner faz o
único `exitQgis()`.

Consequências para quem lê o resultado:

- `0` é tudo passou e `1` é alguma falha ou erro. Qualquer outro código (negativo no
  Windows) é queda do processo e não vale como veredito; leia o `OK`/`FAILED` impresso
  e investigue a queda.
- Se um módulo criar uma `QgsApplication` por fora do `start_app()`, o runner avisa
  em stderr (`AVISO: há uma segunda QgsApplication`). A saída pode voltar a cair, e
  então vale o veredito impresso. Medido: a segunda aplicação sozinha, sem o
  `exitQgis()` extra no `atexit`, saiu com `0`; a queda apareceu com as duas
  finalizações.
- Os testes rodam num perfil descartável do QGIS, criado pelo `start_app()` na pasta
  temporária e apagado no fim, e não no perfil do usuário.

## Escrevendo testes de flags

Ao testar algoritmos de validação, prefira asseverar **quantidade de flags e o texto
do `reason`** a congelar a geometria de saída num arquivo golden. Flags são
diagnóstico; golden de geometria quebra a cada refactor sem indicar defeito, e foi o
que fez os testes do modelo de terreno apodrecerem por seis anos sem ninguém notar.

Atenção também ao early-return: `TerrainModel.validate()` para na primeira classe de
erro encontrada (curvas → bandas → depressão → ponto cotado). Um fixture com erro de
banda **nunca** chega a validar depressão, então cada fixture deve conter uma única
classe de erro.
