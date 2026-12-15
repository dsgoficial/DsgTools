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

### Por que unittest, e não pytest

Os testes que dependem do QGIS são `unittest.TestCase`: o unittest vem no python
do QGIS, então rodam em Windows, macOS e Linux sem instalar nada. O pytest com
pytest-qgis foi avaliado (PR #847) e ficou de fora: exige `pip install` no python
de cada QGIS, o pytest-qgis cria a sua `QgsApplication` por fora do `start_app()`
(o caso de duas aplicações descrito acima), e a suíte inteira num processo só deu
102 falhas e segfault na saída, que o processo por módulo da CI evita. Os testes
daquele PR foram convertidos: fixture virou `setUp` (`self.handler`),
`pytest.raises` virou `assertRaises` e `parametrize` virou `subTest`. Os de
workflow carregam um modelo de produção copiado de `configuracoes_producao`
(`testing_datasets/workflow/identifica_overlaps_linhas.model3`), que só é lido,
nunca executado. O pytest continua onde não há QGIS (`dsgtools_cli/tests`).

## Na CI

O workflow `unittests` sobe a imagem `qgis/qgis:4.2` (`.docker/`) e roda os
módulos pelo `run_local.py`, um processo por módulo, vários em paralelo
(`DSG_JOBS`, padrão: os núcleos da máquina). O job `test-desktop`, que é o check
obrigatório da master, reprova quando falha um módulo da lista `PASSAM` do
`.docker/exec.sh`, que desde 2026-12-14 tem todos os módulos.
O job `test-desktop-qgis-stable` repete a lista `PASSAM` na versão estável mais
nova do QGIS e também reprova; para bloquear o merge na master, ele precisa estar
entre os checks obrigatórios da proteção do branch.

O `test-desktop-qgis-stable` roda com `DSG_COVERAGE=1`: mede a cobertura do
provider de algoritmos (`DsgTools/core/DSGToolsProcessingAlgs`), põe o total e a
tabela por arquivo no resumo do job e sobe o relatório HTML como artefato
`coverage-provider-html`. Localmente, `DSG_COVERAGE=1 ./exec.sh` deixa o mesmo em
`.coverage-report/`.

Para rodar igual à CI, com Docker:

```bash
cd .docker && ./start.sh && ./exec.sh && ./stop.sh
```

## Estado conhecido

Nem todo módulo aqui está saudável. Alguns testes congelaram enquanto o código
seguiu, e só voltaram a ser visíveis quando passaram a ser executados de novo:

- `test_postgisDb_refactor.py`: os 67 testes davam erro desde 2026-04-10
  (`4590dd0a`, migração de QSql para psycopg2), porque substituíam `QSqlDatabase` e
  `QSqlQuery`, que o `PostgisDb` não usa mais. Os mocks agora ficam na camada atual:
  o `PsycopgDbAdapter` é substituído por um `MagicMock` com spec, e cada consulta
  recebe um `MockCursor` pelo `db.cursor()`. As afirmações seguem o contrato atual:
  a exceção sobe com o erro do driver, sem o prefixo `Problem ...: ` da versão QSql;
  `implementationVersion` devolve `""` para NULL; e saíram os testes de
  `getAggregationAttributes` e `makeValueRelationDict`, removidos como código morto em
  `ac0a7e48`. Os 62 testes passam.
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
  - `test_ValidationAlgorithms`, as últimas 7 falhas: os algoritmos que alteram a
    entrada passaram a ser comparados de fato, e apareceram defeitos do plugin, todos
    corrigidos:
    - `buildpolygonsfromcenterpointsandboundariesalgorithm`: o campo `combined_attr`,
      que concatena os atributos de cada centroide para contar as combinações
      distintas, tinha 200 caracteres, e o valor chegava a 207; agora não tem limite,
      porque truncar juntaria combinações diferentes.
    - `unbuildpolygonsalgorithm` não devolvia contorno nenhum desde a 4.17.35: a
      referência das camadas era o nome, e os segmentos traziam o `@layer_id` da
      cópia que o Processing faz para o algoritmo filho. Os centroides variavam de 9
      a 12 entre execuções: o polygonize recebia as linhas já cortadas, com ruído de
      ponto flutuante que muda a cada processo, e anéis ficavam abertos. Agora recebe
      as linhas originais e dá sempre os 12 centroides da saída esperada antiga.
    - `sanitizeProcessingParams` (no `algRunner`) clonava a mesma camada uma vez por
      parâmetro: com `INPUT` e `LINES` iguais, o `native:splitwithlines` recebia dois
      clones e cortava cada linha por ela mesma.
    - `dissolvepolygonswithsameattributes` não dissolvia: a tupla de atributos
      excluía a chave primária pelos índices da camada unificada, não da de origem,
      e a chave (`OGC_FID`) entrava na tupla; os parâmetros de ignorar chave
      primária e campos virtuais eram lidos e não usados; e a lista de atributos a
      ignorar só valia como texto com vírgula.
    - `deaggregategeometries` deixou de apagar feições sem geometria em 4.13.52:
      elas têm uma parte só e não entravam na lista de candidatas.
    - `identifypolygonsliver` mede área/perímetro² desde 2022 (`e02378ec`), e a
      tolerância 10 do teste marcava todo polígono; agora é 0,02, que separa as
      lascas das demais.

    As saídas regeneradas de `identifyandfixinvalidgeometries` e
    `buildpolygonsfromcenterpointsandboundariesalgorithm` acompanham o comportamento
    atual: a entrada do `identifyandfixinvalidgeometries` tem exatamente 2
    geometrias inválidas para o GEOS.
- Cobertura do provider de algoritmos, em 2026-12-14 (antes, 45 dos 189
  algoritmos tinham teste):
  - `test_providerContract`: o contrato de todo algoritmo registrado (nome único
    e no padrão, metadados que não lançam exceção, `create()` equivalente,
    parâmetros com nome e descrição, saídas com nome, `checkValueIsAcceptable`
    que devolve bool) e todo algoritmo das fontes registrado no provider. O
    `checkValueIsAcceptable` que devolvia `None` (no `loadtrackeralgorithm`)
    derrubava o processo do QGIS. Cinco arquivos de algoritmo que nunca foram
    registrados foram apagados; o `generalizeroundaboutsalgorithm`, em
    desenvolvimento, fica na lista de exceções.
  - `test_providerEmptyInput`: todo algoritmo roda com camadas vazias, com os
    parâmetros montados da declaração; recusar com `QgsProcessingException` vale,
    traceback de Python não. Achou quebras em 13 algoritmos, todas corrigidas.
  - `test_layerManagementAlgs`: filtro, filtro por retângulo, apelido, mapa de
    valores, valor padrão, campo de expressão, campo de medida e edição travada,
    sobre um GeoPackage temporário (as regras casam pelo nome da tabela).
  - `test_ValidationAlgorithms` ganhou testes de `anchoredsnapper`,
    `identifydrainageloops` (contra as componentes fortemente conexas do
    networkx), `fixdrainageflow` (nenhum sumidouro dentro da moldura e nenhum
    ciclo depois do conserto), `identifydangles` com os dados de drenagem de
    2022, `mergelineswithsameattributeset`, `lineonlineoverlayer`,
    `extendlinestogeographicbounds`, `identifyunsharedvertexonintersections`,
    `identifygaps` (só com GRASS), `identifyoverlaps`,
    `identifyoutofboundsanglesincoverage`, `identifyvertexnearedges`,
    `overlayelementswithareas` e os quatro de remoção. Saiu o `testAllAlgorithms`,
    que o unittest rodava como teste sem asserção nenhuma e que editava os dados
    compartilhados antes dos demais.
  - As entradas que vinham do `banco_capacitacao.sqlite` (21 MB) e dos GeoPackage
    de teste viraram recortes em GeoJSON, um por algoritmo, em
    `testing_datasets/GeoJSON/casos_validacao/<algoritmo>/` (420 KB no total), e as
    22 saídas esperadas em `.gpkg` viraram `test_1/test_1.geojson`. Cada recorte é
    uma janela em volta de alguns casos que o algoritmo marca, com feições sem caso
    em volta; nos de duplicados, três grupos de cópias e cinco pontos sem cópia.
    Antes de gravar, o algoritmo rodou na base inteira e no recorte, e o resultado
    no interior da janela bateu nos 23 (geometria normalizada e atributos, sem a
    chave primária). O `test_ValidationAlgorithms` caiu de minutos para 3 s, e a
    falha esperada do `adjustnetworkconnectivity` (o trecho do Rio Jari) continua
    dentro do recorte. As pastas `SpatiaLite/` e `Geopackage/` foram apagadas.
    A comparação de geometria aceita diferença de até 1e-9 (Hausdorff): o GEOS do
    QGIS 4.2 devolve os contornos do `unbuildpolygonsalgorithm` com ruído na 16ª
    casa.
  - O `sanitizeProcessingParams` clonava a camada que não estava no projeto do
    contexto, e todo algoritmo filho que edita a entrada no lugar
    (`snaplayeronlayer`, `mergelines`...) editava o clone: o `anchoredsnapper` não
    mudava nada, e o `unbuildpolygonsalgorithm` não juntava os contornos. Agora a
    camada sem dono vai emprestada ao contexto e volta ao fim; a que pertence a
    outra thread (repartida entre threads com contexto local) continua indo
    clonada. `test_algRunnerLayerRegistration` cobre os casos. As saídas do
    `unbuildpolygonsalgorithm` foram regeneradas (mesma linha, 8 contornos em vez
    de 25). O `adjustnetworkconnectivity` passou a ser testado por propriedade:
    nenhuma ponta solta fica a menos da tolerância de outra linha. Um segundo
    teste, `expectedFailure`, registra um defeito que o clone escondia e que
    acontece também na interface: o snap divide uma linha do Rio Jari e uma parte
    repete 3 km da feição vizinha.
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
