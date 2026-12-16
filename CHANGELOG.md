# CHANGELOG

## 5.5.0 - dev

Correções de bug:

- Construir polígonos a partir de centroides e limites (Build Polygons From Center Points And Boundaries) falhava ao gravar o campo auxiliar que combina os atributos dos centroides quando o valor passava de 200 caracteres; o campo deixa de ter limite, porque truncá-lo juntaria combinações diferentes;
- Desconstruir polígonos (Unbuild Polygons) não devolvia nenhum contorno desde a 4.17.35, e o número de centroides variava entre execuções com a mesma entrada; os contornos voltam e os centroides saem sempre os mesmos;
- Dissolver polígonos com mesmo conjunto de atributos (Dissolve Polygons With Same Attribute Set) não dissolvia nada, porque a chave primária da camada entrava na comparação dos atributos; passam a valer também as opções de ignorar chave primária e campos virtuais e a lista de atributos ignorados;
- Desagregar geometrias (Deaggregate Geometries) volta a apagar as feições sem geometria, que deixara de remover na 4.13.52;
- Algoritmos que passam a mesma camada em dois parâmetros de um algoritmo do Processing (como linhas cortadas por elas mesmas) recebiam duas cópias distintas, e o algoritmo as tratava como camadas diferentes;
- Identificar feições duplicadas e geometrias duplicadas (Identify Duplicated Features / Geometries) listam os ids de cada grupo em ordem, que antes variava entre execuções;
- Algoritmos que chamam outro algoritmo para editar uma camada no lugar (snap, junção de linhas) perdiam a edição desde a 5.0.0 quando a camada não estava no projeto, como as camadas intermediárias: o Processing recebia uma cópia. Camadas repartidas entre threads com contexto local continuam indo como cópia. Snap ancorado (Anchored Snapper) não mudava nada, e Desconstruir polígonos (Unbuild Polygons) não juntava os contornos;
- Remover feições duplicadas (Remove Duplicated Features) apagava feições que só dividiam a geometria, com atributos diferentes; passa a exigir geometria e atributos iguais, como a identificação. Quando os atributos contam, as feições com atributos diferentes ficam em grupos separados desde a busca pela caixa envolvente e nem chegam a ser comparadas, o que deixa identificar e remover feições duplicadas mais rápidos;
- Identificar ângulos fora do limite na cobertura (Identify Out Of Bounds Angles In Coverage) dependia do sentido em que o ângulo era medido e não apontava os espigões (ângulo de 0°);
- Identificar vértices próximos de arestas (Identify Vertex Near Edges) escrevia as arestas da flag em ordem que variava entre execuções;
- Carregar rastreador (Load Tracker) derrubava o QGIS ao validar os parâmetros;
- Snap ancorado (Anchored Snapper) parava em toda execução no QGIS 4;
- Estender linhas até a moldura (Extend Lines To Geographic Bounds) parava com "Incomplete expression" quando nenhuma ou só uma linha tinha ponta perto da moldura;
- Atribuir filtro e filtro por retângulo envolvente (Assign Filter / Assign Bounding Box Filter), nos modos E e OU, juntavam o filtro novo ao antigo sem parênteses: um OR do filtro antigo escapava do AND novo;
- Atribuir apelidos (Assign Aliases) não aplicava o apelido ao primeiro campo da camada;
- Atribuir campo de expressão (Assign Expression Field) pulava justamente os campos novos e só tentava os que já existiam;
- Ações, apelidos, estilo condicional, valor padrão e campo de expressão (Assign Actions / Aliases / Conditional Style / Default Field Value / Expression Field) paravam ao ler as regras de arquivo JSON;
- Com entrada vazia, deixam de parar com erro de Python: identificar laços e problemas de fluxo de drenagem, corrigir fluxo de drenagem, ordem dos rios (Stream Order), erros do modelo de terreno, molduras com restrição (Create Frames With Constraint), simplificação topológica de áreas (Topological Douglas Peucker Area Simplification), calculadora de PEC, validar rastreador e as regras de formulário (Assign Custom Form And Format Rules). Estatística de regras e mapa de valores sem regras informadas recusam com mensagem; os modos de formulário customizado, que nunca foram terminados, recusam com mensagem em vez de parar;
- Remover furos pequenos (Small Hole Remover) parava com "'str' object has no attribute 'getFeatures'" desde a 4.18.0;
- Anexar feições à camada (Append Features To Layer) parava com TypeError quando a camada de destino não tinha chave primária (memória, shapefile);
- Identificar linhas faltando nas interseções de polígono e linha e Identificar interseções de polígono e linha faltando nas linhas (Identify Missing Lines On Polygon Line Intersections / Identify Missing Polygon Line Intersections On Lines) filtravam a camada de interseção com a expressão dos polígonos, e não com a da interseção;
- Identificar vãos (Identify Gaps) não marcava nenhum vão: apagava os furos da camada dissolvida e cruzava o resultado com ele mesmo. Passa a marcar os furos da camada dissolvida, não depende mais do GRASS e respeita a opção de processar só as feições selecionadas, que era ignorada;
- Identificar linhas não unidas com o mesmo conjunto de atributos (Identify Unmerged Lines With Same Attribute Set) ignorava os pontos do filtro desde a 4.11: a correção que convertia os pontos nos nós do grafo tinha sido desfeita junto com um revert;
- Identificar UUIDs inválidos (Identify Invalid UUIDs) parava com TypeError no QGIS 4 quando o erro estava em camada de linha;
- Identificar vértices não compartilhados em arestas compartilhadas (Identify Unshared Vertex On Shared Edges) repetia a flag no mesmo ponto, uma para cada segmento que tinha o vértice; passa a sair uma por ponto;
- Identificar feições próximas (Identify Close Features): a feição da segunda camada era citada pela chave primária da primeira, o que parava o algoritmo quando os nomes das chaves eram diferentes; o texto da flag deixa de repetir "with" e mostra o id como inteiro;
- Identificar erros de segmentos entre linhas (Identify Segment Errors Between Lines) parava com "Could not load source layer" quando executado pela caixa de ferramentas, e Corrigir erros de segmentos entre linhas (Fix Segment Errors Between Lines) parava em toda execução;
- Identificar e Adicionar vértices não compartilhados nas interseções (Identify / Add Unshared Vertex On Intersections) ignoravam as camadas de pontos: o ponto sobre uma linha ou contorno sem vértice ali passa a ser apontado, e a virar vértice;
- Adicionar vértices não compartilhados nas interseções (Add Unshared Vertex On Intersections) não executava a segunda passada no QGIS 4.2, e o polígono ficava sem vértice onde uma linha cruza a aresta que fecha o anel;
- Dividir polígonos (Split Polygons) apagava os atributos dos polígonos na saída;
- Workflow: reabrir um projeto cujo status salvo tinha menos passos que o workflow parava com IndexError, e com todos os passos terminados parava com TypeError. Com passos acrescentados depois, o workflow retoma no primeiro passo ainda não executado;
- Carregar camadas de banco: o estilo `.qml` era achado sem diferenciar maiúsculas, mas aberto pelo nome da classe; em sistema que diferencia caixa (Linux) o arquivo não abria;
- Seletor de tabelas (Custom Table Selector) não limpava a lista de selecionados ao reiniciar: a lista de origem era limpa duas vezes, e os itens escolhidos antes continuavam lá ao trocar de aba no carregar camadas do servidor;
- Remove do código os algoritmos que nunca foram registrados no provider (sapLoadLayers, fixNetwork, identifyInvalidSpatialRelationship e os dois de teste unitário);

## 5.4.1 - 2026-12-15

Correções de bug:

- O verificador de segurança do repositório de plugins do QGIS apontava como senha no código o nome do widget de senha (`dsgtools_password`) no registro dos widgets do Processing; o falso positivo é marcado (B105);
- Corrige o carregamento do plugin no QGIS 4.4, que falhava ao iniciar com "No module named 'processing.gui.wrappers'" e, corrigido esse, com "No module named 'processing.modeler'": o QGIS 4.4 removeu esses módulos do Processing. Os widgets próprios dos parâmetros (hierarquia de snap, regras espaciais e de atributo, conversão de banco, configuração de camadas, distância entre camadas, objetos pequenos, cor, fonte, grupo de camadas e senha) passam a ser registrados no registro de widgets do Processing, que vale do QGIS 4.0 ao 4.4, no diálogo do algoritmo, no processamento em lote e no modelador. A pasta de modelos da barra de validação e do workflow e a abertura do modelo exportado no designer de modelos usam a API do QGIS 4.4 quando ela existe;

## 5.4.0 - 2026-12-14

Novas Funcionalidades:

- As ferramentas passam a reconhecer a camada versionada do SAP 3.0 (provedor `dsgversioning`, do SAP Operador) e a camada de GeoPackage do modo campo: a identidade da camada (schema e tabela) sai do provedor de cada uma, e não só do PostGIS. Valem o filtro espacial e o filtro por seleção, a reclassificação do menu de aquisição, a ferramenta de seleção genérica, a estatística de regras e os algoritmos de gestão de camadas (ações, aliases, filtro por retângulo envolvente, estilo condicional, valor padrão, campo de expressão, regras de formatação, mapa de valores, grupos, temas e estilos QML). Antes, os filtros pulavam a camada versionada em silêncio, porque só reconheciam o provedor `postgres`;
- A senha de servidor e de conexão passa a ser guardada no gerenciador de autenticação do QGIS, cifrada pela senha mestra: o configurador de servidores grava só a referência (authcfg). As entradas antigas, que guardavam a senha nas configurações do QGIS, migram sozinhas, e só depois de a conexão ser testada com a credencial guardada; se o teste falha, nada é apagado e a migração tenta de novo. Sem senha mestra, a senha não é salva e é pedida ao conectar;
- Proteção ao abrir projeto de terceiro: símbolos SVG, imagens, figuras de prancha e formulários de edição que o projeto aponta na rede só são buscados em destinos permitidos, inclusive depois de redirecionamento e quando o endereço sai de expressão. Os provedores de dados (WMS, WMTS, XYZ, WFS, BDGEx), o próprio QGIS e os outros plugins não passam pela proteção. Configuração em dsgtools/security/ (resourceMode: block, warn ou off, padrão block; allowedHosts: lista de host, host:porta ou .domínio);
- Inspeção de camadas ao carregar: formulário de edição remoto de destino não permitido, com XML inválido, acima de 256 níveis de aninhamento ou de 5 MiB passa a usar o formulário gerado pelo QGIS, e símbolos SVG ou imagens remotos são sinalizados na barra de mensagens;

Melhorias:

- Barra de revisão: na camada versionada do SAP 3.0, as marcas da grade ficam no buffer de edição e são salvas uma vez (botão de salvar a revisão, ao desligar a barra ou ao fechar o QGIS), em vez de um salvamento por clique. Cada salvamento ali é uma geração nova do clone da atividade, e o "Desfazer último salvamento" do SAP Operador desfazia a marca em vez da edição do operador. Nos outros provedores (PostGIS, GeoPackage, memória) segue um commit por clique;
- Reclassificar polígonos adjacentes (Reclassify Adjacent Polygons) atualiza a geometria e a classe das feições que já existem e só insere ou apaga o que nasce ou some, num único comando de edição, em vez de apagar todas e reinserir o resultado. A feição mantém a identidade (o `dsg_id` da camada versionada) e o resultado sem mudança não abre edição;
- Atualizar a altitude da pista (Update Runway Altitude) grava pelo buffer de edição da camada, num comando que se desfaz, em vez de escrever direto no provedor;
- Extração de pontos cotados (Extract Spot Elevation) com equidistância menor que 2 m (carta 1:2.000) arredonda o MDE a uma casa decimal, e o campo cota sai decimal: com curva de 1 m toda cota inteira é múltipla da equidistância, e o algoritmo descartava todos os candidatos. Só a cota múltipla exata de uma curva é descartada. Com 2 m ou mais nada muda;
- Remove os modelos `muvd_add_vertex`, `muvd_add_unshared_vertex_on_shared_edges` e `enhancer` de core/Misc/QGIS_Models. A pasta fica vazia e segue como pasta padrão da barra de validação, para os modelos importados;
- As camadas PostGIS carregadas a partir de servidor com a credencial guardada levam o authcfg na fonte, e não a senha, então o projeto salvo (.qgs) deixa de conter a senha. A credencial passada direto ao conectar, como a do usuário temporário do SAP, continua na fonte da camada, porque expira e é revogada ao fim da atividade;
- Os comandos SQL do PostGIS passam a ser compostos pelo driver do banco, o que aceita nome de banco, schema, tabela, estilo, usuário e senha com aspas, barra invertida, ponto e vírgula ou letra maiúscula. Para nomes minúsculos simples o SQL gerado é o mesmo de antes;
- Remove a integração com o FME (Run Remote FME Workspace, Run FME SAP Workspace e o widget FME Manager). A conversão de modelagens roda no Processing desde a 4.18.0 (Convert Databases). Quem chamar dsgtools:runremotefme ou dsgtools:runfmesap, em modelo ou workflow, recebe algoritmo inexistente;
- Generalização de curvas de nível (Generalize Contour Lines) passa a atender também as escalas 1:2.000, 1:5.000 e 1:10.000, para a carta cadastral: o perímetro mínimo da curva fechada segue os 12 mm na escala de saída, o que dá 24 m, 60 m e 120 m no terreno. As escalas novas foram apensadas ao fim da lista (índices 4, 5 e 6), então todo modelo, chamada de linha de comando e fluxo do SAP que já grava o índice do enum continua valendo;
- Extração de pontos cotados (Extract Spot Elevation) passa a atender também as escalas 1:2.000, 1:5.000 e 1:10.000, com as mesmas réguas de sempre, lineares no denominador da escala: distância entre pontos de 20 mm, comprimento mínimo de curva de 8 mm e grade de áreas planas de 20 mm na carta. As escalas novas foram apensadas ao fim da lista (índices 4, 5 e 6), pelo mesmo motivo;
- Linha 4.x (QGIS 3) descontinuada: não recebe mais correções;
- O banco EDGV passa a ser criado direto do SQL embarcado no plugin, já no sistema de referência pedido, e não mais copiado de um banco de template guardado no servidor (`template_edgv_3` e afins). O template sobrevivia à versão do plugin que o criou, e o servidor que guardava um antigo seguia entregando o modelo antigo (issue #857). O modelo inteiro vai ao servidor em um único envio, em vez de um comando por vez. Os templates que ficaram nos servidores não são mais usados nem atualizados, e podem ser apagados. A cópia de um banco existente, na criação em lote e na opção de usar outro banco como modelo, segue como estava;
- Atualiza o modelo EDGV 3.0 para a implementação 1.1.7 (classes `enc_central_geradora_eolica_l`, `enc_est_gerad_energia_eletrica_l`, `hid_foz_maritima_a` e `lml_limite_legal_l`, e o domínio `tipo_limite_legal`), o EDGV 3.0 Topo para a 1.4.6 e o EDGV 3.0 Orto para a 2.5.4 (classe `llp_localidade_a` nos dois), iguais aos do repositório dsgoficial/modelagens;
- Remove a criação de banco por thread (`PostgisDbThread`), que não tinha chamador e apontava para arquivos SQL que não existem mais;
- O menu BDGEx passa a usar o BDGEx novo (`app-bdgex.eb.mil.br`), que substitui o `bdgex.eb.mil.br`. Os índices de produtos passam às camadas `Indice_Matricial_*` e `Indice_Vetorial_*` do host novo. Saem do menu as três camadas WFS (municípios, estados e capitais) e o limite municipal do grupo de informação política, que o host novo não serve. Imagens Rapideye e Landsat 7 e as curvas de nível 1:100.000 seguem no host antigo enquanto o novo não as entrega;
- Identificar e corrigir geometrias inválidas (Identify And Fix Invalid Geometries), com a correção ligada, aponta a feição que a correção dividiu em mais de uma (gravata, buraco fora da casca, multiparte, anel que se toca), num ponto da parte que fica com a feição, e toda parte da divisão com área abaixo de 1 m², num ponto da própria parte, os dois com o id da feição de origem. Antes a divisão não deixava apontamento nenhum, porque o resultado é válido. A área sai do plano da projeção, ou de um plano equivalente centrado na parte quando o SRC é geográfico;

Correções de bug:

- Corrige a criação de banco EDGV 3.0 em servidor que já tinha o template antigo: o banco saía com a implementação `3.0 / 4`, de 143 domínios e numeração de domínios diferente da atual (12 domínios com o mesmo código significando outra coisa), em vez da `EDGV 3.0 / 1.1.x` de 146 (issue #857). Banco já criado pelo template antigo não é alterado e precisa de conversão dos códigos de domínio;
- Corrige a criação de banco EDGV 2.1.3 Pro, que falhava com "relação layer_styles já existe" porque o modelo já traz a tabela de estilos;
- Corrige a listagem de camadas com feições ao carregar camadas, que depois da primeira tabela sem permissão de leitura descartava em silêncio todas as tabelas seguintes;
- Corrige a construção de polígonos por centroide e fronteira (Build Polygons From Center Points and Boundaries), que abortava com "Incorrect parameter value for LAYERS" quando a checagem de fronteiras não utilizadas estava ligada e a saída de flags ia para arquivo: a checagem relia a camada de flags pelo caminho de um arquivo que o próprio algoritmo ainda não tinha fechado. Os polígonos de flag passam a ser montados em memória para a checagem. Na interface o defeito não aparecia, porque a saída padrão das flags é temporária; aparecia na linha de comando (qgis_process e dsgtools_cli) e em modelo com saída gravada em arquivo;
- Corrige Identificar e corrigir geometrias inválidas (Identify And Fix Invalid Geometries) com a correção ligada, que desde 2023 não corrigia nada: o resultado da correção era descartado e a geometria saía igual. Com a camada fora de edição, a geometria nova também era ignorada em silêncio e as partes novas entravam ao lado da original inválida. A camada passa a entrar em edição, a geometria é corrigida, e só o que segue inválido depois da correção é apontado;
- Corrige o raio de busca dos algoritmos de validação no QGIS 4: o buffer em volta do ponto saía um losango (GEOS 3.14), com área de 8 em vez de 12,57 para raio 2, e o que estava a 0,85 do raio na diagonal ficava de fora. O raio passa a ser um círculo em Identify Dangles, Identify Vertex Near Edges, Add Unshared Vertex on Shared Edges, Identify Geometries With Large Vertex Density, Identify Polygon Undershoots, Verify Adjacent Geographic Boundary Data e no nó de terceira ordem da Extract Spot Elevation;
- Corrige Identificar pontas soltas (Identify Dangles) com a entrada como camada de fronteira, que apontava como solta a ponta ligada a uma feição de filtro quando havia outra feição da entrada ou um segundo filtro no raio, e a ponta presa no interior de outra linha da entrada quando havia um filtro no raio sem tocá-la. Identificar pontas soltas pequenas de primeira ordem (Identify Small First Order Dangles), que usa esse modo, deixa de apontar o trecho curto preso na rede e fechado por barragem, e o ramal que sai do meio de outra linha e acaba na via. Sem camada de fronteira nada muda;
- Corrige Ajustar conectividade de rede (Adjust Network Connectivity), que deixava de ajustar toda ponta solta com outra linha dentro da caixa envolvente do raio e, com dois alvos a menos da tolerância um do outro, deixava a linha indo e voltando sobre a base. Cada ponta vai ao ponto mais próximo das linhas, e os alvos a menos da tolerância um do outro se fundem num nó só;
- Corrige o snap hierárquico (Hierarchical Snap layer on layer), que parava nos modos 0 e 1 com "A field with the same name (featid) already exists" a partir do QGIS 3.44, parava com AttributeError quando rodava sem moldura (parâmetro opcional), e no snap de polígonos e pontos na moldura usava a tolerância no lugar do modo escolhido, de modo que o polígono ganhava o vértice da moldura mesmo com o modo que não insere vértices;
- Corrige Aplicar regras espaciais (Enforce spatial rules) com filtro e camada em SRC diferente do projeto, que parava com "Could not load source layer for INPUT";
- Corrige Corrigir fluxo de drenagem (Fix Drainage Flow), que parava com divisão por zero quando o filtro de direção fixada e a moldura já orientavam toda a rede;

## 5.2.1 - 2026-09-17

Correções de bug:

- Corrige a grade de áreas planas na extração de pontos cotados, que rodava com o espaçamento da grade geral (5.000 m em 1:25.000, em vez dos 500 m da régua de áreas planas): a célula grande demais quase nunca fica disjunta das curvas de nível, então o critério de área plana rendia quase nenhum ponto;
- Corrige ponto cotado saindo com a cota do nodata (-9999) na extração de pontos cotados: a leitura do raster passa a tratar como sem-dado o valor que a banda declara, o candidato sem pixel válido deixa de gerar ponto, e a escrita no sink descarta qualquer cota igual ao sentinela. Atingia o máximo quando a janela recortada saía vazia (candidato menor que a célula do MDE) e o mínimo sempre que houvesse um pixel sem dado na janela;
- Corrige os pontos cotados de área plana saindo com sete atributos nulos na extração de pontos cotados (cota_mais_alta, cota_comprovada, ancora_horizontal, ancora_vertical, suprimir_simbologia e visivel): a chamada que amostra o máximo da célula não recebia o mapa de atributos padrão que todas as outras passam;
- Corrige a seleção de pontos cotados sob o teto de densidade, que passa a ser determinista: a mesma entrada dava saídas diferentes a cada execução, porque o corte por célula percorria uma lista vinda de um conjunto (set) de feições, cuja ordem é a da identidade do objeto e muda a cada processo. A ordem agora sai do valor, com a cota mais alta primeiro e a posição desempatando;
- Corrige ponto cotado fora da moldura na extração de pontos cotados: as grades de amostragem são montadas sobre o extent da moldura, e o extent de uma moldura em UTM não é retângulo em lon/lat, então as células de canto sobravam para fora. A saída passa a ser cortada pela geometria do polígono, e não pelo extent;
- Corrige falha ao carregar camadas do BDGEx (mapcache, índice de cartas e camadas auxiliares), que exibia a mensagem "Unable to provide requested layer" mesmo com BDGEx e internet acessíveis: as requisições passam a usar a stack de rede do próprio QGIS, que honra o proxy configurado em Opções, Rede;
- Corrige o menu do BDGEx em máquina com proxy configurado no sistema e o proxy do QGIS em branco. Nessa configuração o QGIS não alcança nenhum host que o sistema manda contatar diretamente, o BDGEx incluído, e a conexão morre antes de abrir com "The proxy type is invalid for this operation". O GetCapabilities passa a ser refeito com gerente de rede próprio e proxy resolvido a mão, só depois que o caminho normal falha, então máquina sadia não é tocada. O DESENHO da camada não tem conserto no plugin, porque a renderização acontece no provedor WMS, em outra thread: sem configuração ela entra sem erro nenhum e a tela fica em branco. A correção é preencher o proxy em Configurações, Opções, Rede, seja roteando o BDGEx pelo proxy, seja excluindo o host do BDGEx ali para ele ir direto, e o plugin passa a avisar isso na barra de mensagens em vez de falhar calado. As URLs dos três serviços passam a https, para onde o BDGEx redireciona de qualquer forma;
- Corrige erro ao desconstruir polígonos (Unbuild Polygons/Center Point and Boundaries) quando havia trechos com geometria nula entre as linhas de entrada;
- Corrige travamento da barra Center Point and Boundaries ao gerar centroides com camadas de linha de restrição volumosas: apenas os trechos próximos ao polígono desenhado passam a ser processados, em vez da camada de restrição inteira a cada clique;
- Corrige erro "Incorrect parameter value for LAYERS" na barra Center Point and Boundaries ao gerar centroides pela segunda vez em diante (mesclando com a camada "Centroides" já existente);

## 5.2.0 - 2026-08-11

Novas Funcionalidades:

- Novo algoritmo de bounding boxes ótimos por tiles (Optimal Tile Bounding Boxes): decompõe uma camada de tiles em bounding boxes otimizados minimizando NoData, usando compressão de coordenadas, detecção de componentes conexas por BFS, decomposição por faixas horizontais e fusão greedy com threshold de cobertura configurável. Processamento paralelo via ThreadPoolExecutor;
- Nova CLI (dsgtools_cli) para executar algoritmos de processamento do DSGTools via linha de comando, integrada ao qgis_process: validação local de parâmetros antes de rodar (nome inexistente com sugestão por proximidade, obrigatório ausente, índice de enum fora da faixa), describe compacto, modo --dry-run, cache de contrato em disco e doctor que diagnostica o provider (plugin ausente, desabilitado ou carregado sem nenhum algoritmo) e aponta o conserto;
- Novo algoritmo de identificação de gaps e overlaps em cobertura por XOR de bordas (edge XOR);

Melhorias:

- Refatoração do AbstractDb e remoção da dependência da QtQSql (que implicava em instalação de biblioteca adicional no linux);
- Melhoria na gestão de conexões do PostgisDb;
- Remoção de funcionalidades não utilizadas e de diversos códigos mortos (removida gestão de bancos no servidor, dsgtools_admindb, gestão e carregamento de estilo, etc);

Correções de bug:

- Corrige estatística de regras (Rule Statistics) no fluxo do SAP Operador: contexto de processamento passa a usar o projeto ativo para resolver as camadas de entrada;
- Corrige barra de revisão: campos de ranking/visitado tratados como vazios além de nulos, e trata falha ao salvar ao marcar feições como não visitadas;
- Corrige erro ao mesclar mais de uma camada no processo de desconstruir polígonos (Unbuild Polygons);
- Corrige erro ao montar estruturas auxiliares do grafo quando há trechos com geometria nula;
- Corrige validação de depressão e de ponto cotado na verificação de terreno (leitura do atributo de depressão, sentido do filtro de cota e mesclagem de curvas com atribuição divergente);
- Corrige geração de ponto cotado com valor múltiplo da equidistância no processo de extração de pontos cotados;
- Corrige generalização de curvas de nível: segmenta curvas fechadas antes de medir e filtrar (o filtro de tamanho mínimo media só a primeira parte da geometria), corrige a medição do perímetro em CRS geográfico e a atributação de índice e depressão, que saíam com valor fixo;
- Corrige validação do terreno recompondo curvas fechadas segmentadas em dois arcos antes de validar;
- Corrige vulnerabilidade de XXE na leitura de metadados XML do preparo de pacotes raster para o BDGEx e injeção de SQL na definição do SRID de bancos Geopackage;
- Corrige ícones do plugin não carregando (faltava registrar o módulo de recursos Qt) e menu "About DSGTools" desaparecendo no macOS;

## 5.0.1 - 2026-04-09

Correções de bug:

- Corrige imports da shapely em ambientes que não tem ela instalada.

## 5.0.0 - 2026-03-30

Novas Funcionalidades:

- Migração do DSGTools para o QGIS 4;
- Novo algoritmo de verificar ligação de shapefiles;

Melhorias:

- Adiciona opção de extrair somente os topos de morro e depressões no algoritmo de extração de pontos cotados;
- Melhoria de desempenho no converte linha para multilinha;

Correções de bug:

- Corrige bugs no algoritmo de suavização nurbfit;

## 4.20.1 - 2026-01-19

Correção de bugs:

- Corrige import da networkx;

## 4.20.0 - 2026-01-12

Novas Funcionalidades:

- Nova ferramenta de trim/extend (se diferencia da ferramenta do QGIS por ter um menu de contexto e criar o vértice no destino.);
- Nova ferramenta de smooth (suaviza a linha selecionada);
- Novo processo de setar os parâmetros da ferramenta de smooth (usado pelo SAP_Operador para ajustar os parâmetros vindos do SAP);
- Novo processo de verificar polígonos com os mesmos atributos que estão desconectados, onde pode ser verificado uma área máxima para a análise;
- Novo processo de reclassificar raster de acordo com um json de mapeamento (Remap raster values from json);
- Novo processo de rasterizar valores fixos em raster em pixels dentro do buffer de polígonos (Rasterize Polygons with Buffer). Pode ser utilizado com buffer negativo;
- Novo processo de filtro da mediana desconsiderando os nodata;
- Novo processo de unir zips de shapefiles em um único geopackage (útil para consolidar dados baixados do BDGEx);
- Novo processo de unir dados de diferentes fontes em uma mesma camada chamado Build Merged Data with Field Refactor, criando um campo numérico e um nome. Algoritmo usado para consolidar dados de diversas fontes e transformar em uma única camada com atributos para montar máscaras de um raster binário;
- Novo processo de smooth (NURBFit);
- Novo algoritmo de generalização em raster com hierarquia de decisão e restrições de tamanho (ReclassifyGroupsOfPixelsToNearestNeighborAlgorithmV4);
- Novo algoritmo de gerar grades para avaliação segundo ET-CQDG;
- Novo algoritmo de avaliar segmentação a partir de vetor (montando o raster de verdade de campo) de acordo com a ET-CQDG;
- Novo algoritmo de avaliar segmentação a partir de raster de verdade de campo de acordo com a ET-CQDG;

Melhorias:

- Atualiza o modelo EDGV Topo para a versão 1.4.4;
- Atualiza o modelo EDGV Orto para a versão 2.5.2;
- Adiciona modo de tamanho fixo e overlap no PolygonTiler;
- Melhora o funcionamento do Adjust Network Connectivity;
- Adiciona múltiplas entradas e a possibilidade de usar ponto como âncora no AnchoredSnapper;
- Adicionada a opção de group by no processo de numerar polígonos;


Correção de bugs:

- Corrige bug no processo de extração automática de ponto cotado (geração de múltiplos pontos e geração de ponto cotado mais alto por MI);
- Corrige bug no processo de extração automática de ponto cotado (geração de múltiplos pontos pontos cotado mais alto por MI muito próximos);
- Corrige bug no processo de extração automática de ponto cotado (problema com camadas projetadas);
- Corrige bug no processo de desconstrução de polígonos (erro plotado na ferramentas de centroides);
- Corrige bug no processo de corrigir conectividade de linhas;
- Corrige bug no processo de identificação de erros de ângulos pequenos na cobertura;
- Corrige bug no carregamento de arquivo json no assign format rules;
- Corrige bug no processo de identificação de mudança de atributos em linhas (permitir a entrada de camada LineString e MultiLineString);


## 4.18.1 - 2025-06-04

Correção de bugs:

- Corrige bug no help dos processos no linux;
- Corrige imports de bibliotecas opcionais (crash no linux);

## 4.18.0 - 2025-05-29

Novas Funcionalidades:

- Novo algoritmo de conversão de modelagens no provedor de algoritmos;
- Novo algoritmo de exportação de modelos implementados em PostGIS para shapefile no provedor de algoritmos;
- Novo algoritmo de preparo de arquivos para empacotamento no BDGEx;
- Novo algoritmo de realizar snap dentro de uma camada agrupando por atributo;
- Nova caixa de ferramenta de inspecionar flags de área com múltiplas camadas de centroides;
- Novo algoritmo de filtrar múltiplas saídas pela moldura;
- Novo algoritmo de corrigir atributação do atributo dentro de polígono em trechos de drenagem;
- Novo algoritmo de identificar erros na atributação de curvas de nível;
- Novo algoritmo de identificar erros de atributação no atributo dentro de polígono em trechos de drenagem;
- Novo algoritmo de numeração de polígonos;
- Novo algoritmo de segmentar linhas com um tamanho máximo;
- Novo algoritmo de segmentar curvas de nível;
- Novo algoritmo de criar grid ao longo de linhas;
- Novo algoritmo de seccionar polígonos com linhas (line on area overlayer);
- Novo algoritmo de generalização de edificações para edição;
- Novo algoritmo de atrair feições para âncoras (AnchoredSnapper);
- Novo algoritmo line on line overlayer (Atualiza camadas);

Melhorias:

- Atualiza o modelo EDGV 3.0 para a implementação 1.1.6;
- Correção do comportamento do toggle layers;
- Corrige mensagem de erro quando o BDGEx não está acessível;
- Atualiza Create Review Grid para ficar compatível com os atributos previstos no SAP Operador 3.29.14;
- Melhora o desempenho do algoritmo de construir polígonos por linha e centróide;
- Caixa de Ferramentas de Controle de Qualidade renomeada para Workflow Toolbox;
- Muda o comportamento da janela de carregamento (agora ela fica sempre no topo);
- A Workflow Toolbox agora seta automaticamente o tipo de flag de geometria inválida para não filtrar (parâmetro do qgis necessário para rodar sem problemas os modelos);
- O processo de gerar moldura sistemática à camada relaciona agora suporta a entradas de camadas do tipo ponto e linha;
- Melhora nas entradas do algoritmo Fix Drainage Flow;
- Melhora nas entradas do algoritmo Identify Drainage Flow Issues With Hydrography Elements;
- Novo formato de exportação para os arquivos de configuração do Snap Hierárquico e Enforce Spatial Rules (os antigos ainda funcionam);
- Configuração de tooltip adicionada na caixa de ferramentas de workflow (é retrocompatível com o formato anterior de descrição no model);
- Melhora o comportamento do algoritmo de identificar linhas pequenas de primeira ordem (exclui casos de linhas que cruzam a moldura);
- O processo de unir linhas agora pode receber camadas ponto e linha que impedem a união caso exista um elemento dessas camadas em um ponto de união;
- O processo de unir linhas agora só une linhas com pontos de união dentro da moldura (quando for informada uma);
- Melhora o desempenho do identificar Z;
- Melhoria no processo de converter imagens e preencher metadados para carga no BDGEx (opções de sensores);
- Melhoria no processo de criar molduras a partir de uma camada (agora aceita camada raster como entrada);
- Melhoria no processo de desconstruir polígonos;
- Melhoria na caixa de ferramenta de inspecionar flags de área com múltiplas camadas de centroides: adicionada a opção de esconder colunas das camadas de centroide;
- Melhoria na caixa de ferramenta de inspecionar flags de área com múltiplas camadas de centroides: adicionada a opção de definir nas opções do dsgtools os campos default para serem escondidos;
- Melhoria na caixa de ferramenta de inspecionar flags de área com múltiplas camadas de centroides: a ferramenta tem seu estado salvo no projeto e ao abrir o projeto, o estado anterior é restaurado;
- Melhoria na caixa de ferramenta de inspecionar flags de área com múltiplas camadas de centroides: adicionado o flash feature e trocado o zoom pelo pan;
- Adiciona verificação de ângulos nas flags de geometria inválida do Build Polygons from Center Points and Boundaries (às vezes vértices próximos a uma intersecção não calculada produz um spike no polígono resultante);
- Altera o Line on Line Overlayer para o seguinte funcionamento: corta as linhas de entrada com relação a elas mesmas e às linhas de referência, criando vértices nas linhas de referência. O algoritmo tem duas saídas: as linhas de referência com vértices adicionados e as linhas de entrada cortadas.

Correção de bugs:

- Corrige bug na ferramenta de validação do terreno;
- Corrige bug na ferramenta de extração de ponto cotados e melhora os critérios de inserção (caso de depressão, ordenamento geográfico e de cota para gerar um resultado determinístico);
- Corrige bug na opção de uso de thread do algoritmo de construir polígonos por linha e centróide (crashes nos QGIS mais novos);
- Corrige bug no algoritmo de criação de polígonos por linha e centróide (crash com camada vazia de polígonos);
- Corrige bug no carregamento com constraint string;
- Corrige bug na correção de geometria inválida (correção de vértice);
- Corrige bug do Match and Apply QML Styles to Layers com camadas shapefile;
- Corrige bug no algoritmo de identificação de erros de cruzamento de curva de nível com massa d'água (adicionadas barragens para retirar falsos positivos);
- Corrige bug de retomar o estado do Workflow após carregar um projeto salvo;
- Corrige bug de curva cortada na intersecção com drenagem no algoritmo de identificar inconsistências entre drenagens e curvas de nível;
- Corrige bug no spellchecker de campo não encontrado;
- Corrige imports que causam crash (from __futures__);
- Corrige bug na extração de pontos cotados no caso de áreas planas;
- Corrige bug na rotina de preparo de imagens para o BDGEx;
- Corrige bug na ferramenta de medida enquanto adquire (measureTool) no caso de mudança de sistema de coordenadas no projeto;
- Corrige bug do Inspect Multi Layers Centroids Flags Toolbox em mudança de atributos de centroides fora do polígono selecionado;
- Corrige bug na identificação e remoção de linhas com menos de 2 vértices;
- Corrige bug no feedback do IdentifyUncoveredStartAndEndPointsAlgorithm;
- Corrige bug de falso positivo em massa d'água adjacente ao oceano no processo de identificar erros de fluxo com outras classes da hidrografia;

## 4.16.0 - 2024-11-27

Novas Funcionalidades:

- Nova ferramenta para fechar linhas;
- Criação do algoritmo de generalização de edificações (ponto);
- Criação do algoritmo de generalização de edificações (polígono);
- Criação do algoritmo de generalização de pistas de pouso;
- Criação do algoritmo de generalização de massas d'água (polígono), ilhas (polígono), trechos de drenagem (linha) e barragens (linha);

Melhorias:

- O processo de criação de moldura agora aceita múltiplos MIs ou INOMs separados por vírgula;
- As subdivisões das molduras foram padronizadas por escala, para garantir a existência de vértices das molduras desde a escala 1:25.000 até a escala 1:250.000;


Correção de bugs:

- Correção de bug no action do processo de inventário (os actions de vetor e raster agora foram unidos em um só);
- Corrige nodata no processo de extrair pontos cotados;
- Corrige rotina de construir o grid para edição;
- Corrige bug no processo de identificar feições fechadas menores que a tolerância (Find Small Closed Lines Algorithm);
- Corrige bug no processo de remover geometrias nulas;

## 4.14.0 - 2024-06-20

Novas Funcionalidades:

- Novo processo de remover vértices duplicados e atualizar a camada original;
- Novo processo de identificar mudança de atributo em linhas (portado do ferramentas experimentais);
- Novo processo BatchRunAlgorithmWithGeographicBoundsConstraint: roda em lote, como o BatchRunAlgorithm no modelo, porém tem uma camada de entrada para o limite geográfico (o limite geográfico pode filtrar as flags de saída ou ser input, como no caso do clean com alterações somente dentro da moldura);
- Novo processo de identificar linhas não cobertas por outras linhas (identifica travessias hidroviárias que não se conectam com vias deslocamento ou com a moldura);
- Adiciona suporte para a EDGV 3.0 Topo;
- Novo processo de reclassificar pixel adjacente em raster para o vizinho mais próximo (útil para generalizar raster de vegetação classificada);
- Novo processo de reclassificar conjunto de pixels adjacentes em raster para o vizinho mais próximo (variação do algoritmo de reclassificar pixel adjacente em raster para o vizinho mais próximo que considera área do agrupamento de pixels);
- Novo processo de reclassificar conjunto de pixels adjacentes por meio de janela deslizante;
- Novo processo de selecionar conjuntos de linhas fechadas pequenos;
- 4 novos processos para identificar relações de interseção, elemento faltando na interseção ou elemento de interseção fora da interseção;
- Novo processo de converter imagens e preencher metadados para carga no BDGEx;

Melhorias:

- Adiciona a melhoria no dissolve nativo do qgis introduzida na versão 3.28.0 (foi feito o backport para manter o funcionamento nas versões anteriores);
- O processo Batch Run Algorithm agora ignora camadas somente leitura;
- Adicionada a opção de rodar o clean levando em consideração a partição espacial (impede alteração do clean fora da moldura), para o caso de linhas;
- Melhoria no processo topological douglas peucker: agora antes de rodar a simplificação, é rodado um clean, as feições são quebradas nas intersecções e, após rodar o topological douglas, as linhas são unidas novamente;
- Adicionada a opção de rodar o topological douglas peucker levando em consideração a partição espacial (impede alteração do topological douglas fora da moldura);
- Adicionada a opção de rodar o topological clean levando em consideração a partição espacial (impede alteração do topological douglas fora da moldura) para o caso de linhas;
- A Caixa de Ferramentas de Controle de Qualidade (QAToolbox) agora admite ignorar flags em processos que admitem falsos positivos;
- A Caixa de Ferramentas de Controle de Qualidade (QAToolbox) agora permite configurar pontos de parada ao longo do processo;
- A correção automática do processo de identificar geometria inválidas agora verifica novamente a geometria corrigida e só sobe o erro caso ele persista;
- O processo de verificação de regras do terreno agora identifica curvas de depressão incorretamente atributadas;
- Adicionada a verificação de self-intersection em linhas e polígonos no algoritmo de identificação de geometria inválida, para os casos de geometrias não simples;
- Adicionada a opção de passar o limite geográfico como parâmetro para o Snap Hierárquico;
- Adicionada a funcionalidade de propagar as mudanças do Snap Hierárquico somente dentro da região geográfica;
- StringCsvToLayerListAlgorithm agora aceita a sintaxe do | para pegar a primeira camada com elemento. Exemplo, considere que toda a EDGV Pro esteja carregada e que uma camada de moldura com nome aux_moldura_a esteja carregada. O filtro 'infra_*,moldura|aux_moldura_a' carregará as camadas infra_elemento_infraestrutura_l, infra_elemento_viario_l, infra_mobilidade_urbana_l, infra_via_deslocamento e aux_moldura_a. Esse filtro também é compatível com os algoritmos BatchRunAlgorithm e BatchRunAlgorithmWithGeographicBoundsConstraint, logo, é possível passar filtros de camadas como primitiva linha para o IdentifyDangles, por exemplo. Para passar uma lista de camadas nesse formato, no json  deve ser escrito como uma lista de strings. Exemplo: Para a lista de strings ["moldura|aux_moldura_a", "infra_*"] como lista de camadas e as camadas de infra carregadas e a moldura como aux_moldura_a, será passado para o algoritmo a seguinte lista de camadas ["infra_elemento_infraestrutura_l", "infra_elemento_viario_l", "infra_mobilidade_urbana_l", "infra_via_deslocamento", "aux_moldura_a"];
- O algoritmo RuleStatistics agora tem saídas vetoriais sem geometria para informar o resumo de erros. Tal alteração foi feita para realizar a integração com o workflow;
- Adiciona camada de saída no algoritmo de verificação de ortografia (SpellChecker) para indicar se há erros;
- A Caixa de Ferramentas de Controle de Qualidade agora só limpa as camadas que são flags dos processos, mantendo as entradas;
- Adicionada uma verificação na execução da Caixa de Ferramentas de Controle de Qualidade para evitar que o usuário comece o processo novamente sem querer;
- Adiciona a opção de permitir linhas fechadas no processamento de unir linhas (utilizado para fechar curvas de nível em processamentos específicos de estilos na edição);
- Altera o valor default da ferramenta de revisão para Pan to Next;
- Adiciona a melhoria no menu de reclassificação para puxar os campos idênticos da camada de origem;
- Workflow refatorado para corrigir constantes crashes durante a utilização;
- Alterada a forma de importar e exportar os modelos de dentro do workflow;
- Alterada a interface de gerência de flags na construção do workflow (combo box selecionando as saídas);
- Melhoria de desempenho no deaggregator (aproximadamente 10x mais rápido após a atualização);
- Melhoria de desempenho no remove geometria nula;
- Melhoria na interface de construção do workflow, agora existe a opção de abrir a interface de edição do modelo do qgis após a exportação no workflow;
- Melhoria na interface do workflow: agora é possível voltar a execução para um determinado passo já executado;
- Melhoria na interface do workflow: agora quando o usuário clica em rodar com um fluxo já em execução, a caixa de ferramentas pergunta se o usuário quer de fato reiniciar;
- Adiciona compatibilidade com o novo formato do workflow ao guardar estado no projeto;


Correção de bug:

- Corrige bug no modo não paralelo do algoritmo de generalizar linhas por comprimento;
- Corrige bug oriundo do merge feito errado no lançamento da última versão nos processos de identificar e unir linhas;
- Corrige bug no cálculo em paralelo da rotina de extrair pontos cotados;
- Corrige bug no sink de unicodeFilterAlgorithm;
- Corrige bug na construção do texto da flag do Clean;
- Corrige bug nos algoritmos de remover linhas pequenas e polígonos pequenos;
- Corrige bug na leitura do arquivo .json na ferramenta de carregar temas;
- Corrige bug no BatchRunAlgorithm quando é utilizada uma expressão de filtro que resulta em string vazia;
- Corrige bug no snap hierárquico configurado em modelo, quando uma camada prevista não está carregada;
- Corrige bug no enforce spatial rules no caso de uso de preenchimento por meio do model do QGIS;
- Corrige bug no merge lines de arestas paralelas no grafo;
- Corrige bug no merge lines que formava linhas fechadas na saída: agora o algoritmo identifica se a saída será uma linha fechada e caso seja, quebra em duas, utilizando o início/fim de uma das linhas participantes e o início/fim com maior número de intersecções (maior grau no grafo);
- Corrige bug de linha fechada no identify unmerged lines (o algoritmo agora não aponta linha não unida quando a união de duas linhas resultar numa linha fechada, que é geometria inválida);
- Corrige bug nas saídas de processos que estavam ocasionando crashes no MacOS;
- Corrige bug de flags não carregadas no workflow;
- Corrige comportamentos estranhos do workflow ao carregar camada (havia manipulação de grupos, que não é thread safe, na thread secundária em que o QgsTask roda);
- Corrige bug de estado guardado no projeto no workflow;
- Corrige crashes no dsgtools nos processings (versão 4.13.35, para referência em caso de problemas);
- Corrige bug com camada vazia em models do workflow ao executar o processo de identificar linhas não cobertas por outras linhas (IdentifyUncoveredStartAndEndPointsAlgorithm);
- Corrige bug em Update Runway Altitude;
- Corrige bug em Identify Intertwined Lines para tratar caso de Geometry Collection (linhas que se cruzam e se sobrepõem);
- Corrige bug nos Batch Run, valor padrão removido para compatibilidade com models nas versões mais atuais do QGIS (a partir da 3.30), não afeta versões mais antigas do QGIS;
- Corrige bug no snap hierárquico de não funcionar com camadas de primitiva ponto (bug introduzido quando foi adaptado para restringir as alterações somente dentro da camada de moldura);
- Corrige bug ao salvar o workflow (introduzido na versão 4.13.50);
- Corrige crash no workflow quando executa uma grande quantidade de processos em um mesmo passo (acionado o garbage collector antes de rodar cada item do workflow);
- Corrige o action que não estava mais funcionando na ferramenta de inventário;
- Corrige o bug de não carregar múltiplas saídas no workflow;

## 4.12.0 - 2023-12-13

Novas Funcionalidades:

- Novo processo de corrigir erros de segmentação em linhas (barragem versus rodovias);
- Novo processo para validar a estrutura do banco de dados em relação ao masterfile;
- Novo processo de detectar as mudanças entre dois banco de dados, realizados em dias distintos;
- Novo processo de identificar erros de intersecção entre curvas de nível e massas d'água;
- Novo processo de criar grid por meio de informar as coordenadas dos extremos;
- Adicionado atalho para ativar/desativar modo reclassificação;
- Novo processo de criar pacote de shapefile (utilizado normalmente para preparar a carga no BDGEx);
- Novo processo de generalizar trechos de drenagem de acordo com o comprimento;
- Adicionado o modelo EDGV 3.0 Orto;

Melhorias:

- O estado do Menu de classificação agora é salvo no projeto;
- Adiciona parâmetros opcionais na rotina de extração de pontos cotados;
- Melhoria de desempenho na extração de pontos cotados;
- O seletor genérico agora ignora camadas somente leitura;
- Melhoria de desempenho no processo Unir Linhas com Mesmo Conjunto de Atributos (Merge Lines With Same Attribute Set): Código refatorado para usar busca utilizando grafo. Além disso, o processo pega casos que não eram unidos anteriormente (linhas com mesmo conjunto de atributos e encadeadas);
- Melhoria de desempenho no processo Identify Unmerged Lines With Same Attribute Set: Código refatorado para usar busca utilizando grafo;
- O detecta nula agora indica quais camadas tem que ser verificadas;
- Algoritmos da caixa de ferramentas reorganizados por temática para facilitar o uso;
- A interface de carregamento agora filtra também na coluna de categoria da camada;
- O menu de aquisição agora mantém a camada ativa quando reclassifica uma feição no modo de reclassificação;
- Adicionado botão de selecionar a camada ativa na barra de ferramentas de revisão;
- Adicionada a opção de uso da tag "NULL" no atributo do botão do menu para preencher o campo com o valor nulo na atributação e reclassificação do menu de aquisição;
- O processo de carregar shapefiles agora agrupa por pasta, caso seja dado como entrada uma pasta que possui pastas com shapefiles;
- Melhoria de desempenho no processo de generalizar trechos de drenagem;

Correção de bug:

- Corrige bug de quando o usuário tenta reclassificar primitivas não compatíveis utilizando o menu de classificação;
- Corrige bug na rotina de extração de pontos cotados;
- Corrige bug de flags incorretas na rotina de identificar erros de segmentação em linhas (Identify Segment Errors Between Lines);
- Corrige bug de número de conexões ativas na ferramenta de setar estilo do banco (os métodos nativos do QGIS abrem conexão e não fecham, dessa forma derrubando todo mundo da produção por exceder o número máximo de conexões defindo no postgres.conf);
- Corrige bug no processo de verificar atributo unicode;
- Corrige bug no processo de identificar pontas soltas (retira distância mínima na busca, agora pega erro até no "mundo quântico");
- Corrige bug na ferramenta de inverter o sentido de linhas (flip lines) quando é uma camada não salva do banco de dados;
- Corrige bug na geração de moldura relativo a camada (Generate Systematic Grid Related to Layer) quando se usa memory layer (o memory layer não atualiza seu extent automaticamente, logo foi necessário colocar um layer.updateExtents() no código antes de calcular o extent);
- Corrige bug no processo de calcular azimute (estava sendo calculado com +90 graus);
- Corrige bug no ClipAndCopyFeaturesBetweenDatabasesAlgorithm;
- Corrige bug no VerifyAdjacentGeographicBoundaryDataAlgorithm (verifica interseção na moldura, não apenas no boundingbox);
- Corrige bug na rotina de extrair automaticamente pontos cotados (Extract Spot Elevation);
- Corrige bug da interface de carregamento não listar camadas do tipo GEOMETRY (genéricas normalmente criadas pelo FME). A camada que tiver esse tipo vai ser carregada em um nó chamado Geometry;
- Corrige bug dos parâmetros do clean não permitirem casas decimais o suficiente;
- Corrige bug de crash no qgis no algoritmo AddUnsharedVertexOnIntersectionsAlgorithm;
- Corrige bug de quando o usuário tenta reclassificar primitivas não compatíveis utilizando o menu de classificação;
- Corrige bug de quando o usuário tenta classificar com o formulário suprimido;
- Corrige bug de quando o usuário tenta classificar e o camada do botão não estava mudando;
- Corrige bug na interface do carregamento de feições, em bancos não EDGV;
- Corrige bug no processo de geometria inválida quando há geometria nula ou vazia;
- Corrige bug no processo de verificar atributo unicode (não estava gerando flag por erro de definição de geometria da camada);
- Corrige bug em parâmetro do algoritmo de verificação de regras de construção do terreno;
- Correção de bug no modelo EDGV 3.0 Pro;
- Correção de bug no modelo EDGV 3.0;

## 4.10.1 - 2023-10-02

Melhoria:

- Adicionado o modelo EDGV 3.0 Pro;

Correção de Bug:

- Correção de erro ao criar banco EDGV 3.0;

## 4.10.0 - 2023-09-08

Novas Funcionalidades:

- Novo processo de identificar erros de construção em linhas que devem se sobrepor (exemplo, barragem e rodovia);
- Novo processo de identificar linhas entrelaçadas;
- Novo processo de identificar linhas cruzando outra camada (exemplo: trecho de drenagem e barragem);
- Novo processo de consertar o direcionamento de rios (funcionamento diferente do direcionamento que existia: mudado o comportamento para não levar em consideração os ângulos de digitalização);
- Novo processo de carregar temas;
- Nova ferramenta para indicar tamanho da feição durante aquisição;
- Novo processo para verificar feições próximas;
- Novo processo para identificar objetos pequenos (identifica pequenas linhas e pequenas áreas ao mesmo tempo);
- Novo processo de adicionar feições a uma camada (AppendFeaturesToLayerAlgorithm);
- O DSGTools agora guarda o estado das ferramentas no projeto: quando o usuário abrir um projeto no qual estão salvos os estados das ferramentas, automaticamente cada ferramenta é ajustada com os parâmetros necessários para que o usuário retome o trabalho de onde parou. Guarda o estado do inspetor de feições, ferramenta de grid e ferramenta de centróides;
- Novo processo de ajustar parâmetros do seletor genérico (integração com o FP/SAP);
- Novo processo de ajustar parâmetros da ferramenta de aquisição com ângulos retos (integração com o FP/SAP);
- Novo processo de converter entre bancos de mesma modelagem, clipando com um polígono feito para integração com FP/SAP (ClipAndCopyFeaturesBetweenDatabasesAlgorithm);
- Novo processo de verificar ligação na moldura;
- Novo processo de cálculo do azimute;

Melhorias:

- Melhoria de desempenho na construção de polígonos quando se utiliza polígonos na entrada que contém linhas que podem delimitar (caso área edificada versus via deslocamento);
- Adicionado registro de alteração do tile na barra de ferramentas de revisão;
- Adicionada uma verificação antes de excluir um menu no menu de aquisição;
- Adicionado ao processo de identificar geometrias inválidas a verificação de vértices com coordenadas infinitas ou nulas;
- Adicionado ao processo de identificar geometrias inválidas a correção de vértices com coordenadas infinitas ou nulas;
- O processo de criar camada temporária agora carrega a camada com a contagem de elementos ativada;
- Alterado o default do número de pontos na criação da moldura, de 12 para 4 (o algoritmo continua com a opção de densificar mais, caso o usuário queira);
- Alterados os inputs da ferramenta de extração de pontos cotados;
- Correção de bug com área sem dados na ferramenta de extração de pontos cotados;
- Adicionado ao processo de extrair elevação de MDS utilizando geometria da camada de entrada a opção de arredondar as casas decimais;
- Novos helps integrados aos processos de identificação do provedor de algoritmos;
- O snap hierárquico agora adiciona vértice tanto na referência, quanto na camada atraída;

Correção de bug:

- Correção de bug no rubberband da ferramenta de ângulos retos no QGIS 3.30;
- Correção de bug na reclassificação do menu de aquisição;
- Correção de bug no processo de construir polígonos por linha e centroides (Build Polygons From Center Points and Boundary): com a otimização da versão anterior, o algoritmo estava excluindo as linhas da moldura;
- Correção de bug na ferramenta de trocar a direção da linha (flip) que não funcionava com feição não salva;
- Corrige crash no QGIS 3.32 quando se usa o merge features em um memory layer criado pela ferramenta de copiar feições para camada temporária;
- Correção de bug na ferramenta de aquisição à mão livre que não era ativada ao clicar ou desconectada ao mudar de ferramenta de aquisição;
- Correção de bug na ferramenta de identificação de geometrias inválidas (caso de geometria nula);
- Correção de bug na ferramenta de identificação de feições próximas (medida inválida, melhoria do texto da flag);
- Correção de bug no processo de extrair pontos cotados;
- Correção de bug na ferramenta de ângulos retos (quando está ativado o trace digitizing);
- Correção de bug no linux no carrega camada (o QGIS mudou a assinatura do atribute duration do QgsMessageBarItem para inteiro e só dava o bug no linux);
- Correção de bug na ferramenta de medição (não dá mais erro ao ligar e desligar a ferramenta sem selecionar ferramenta de digitalização);
- Correção de bug no seletor genérico (agora funciona com mais de uma camada com mesmo nome);

## 4.8.0 - 2023-06-14

Novas Funcionalidades:

- Novo processo de identificar inconsistências entre os elementos da rede de drenagem;
- Nova funcionalidade de verificar o fluxo de drenagens com relação às curvas de nível (reescrito a partir de código do ferramentas experimentais);
- Novo processo de extrair pontos cotados segundo as regras da MTM;
- Nova ferramenta de extrair centróides a partir de linhas e polígono digitalizado na tela (Center Point Tool);
- Novo processo de extrair elevação de MDS utilizando geometria da camada de entrada e gravar em campo de elevação;
- Novo processo de carregar camada PostGIS Raster;
- Novo processo de carregar tracks para o banco;
- Novo processo de validar tracks;

Melhorias:

- Adicionada a opção de suprimir o formulário de feição no modo reclassificação do menu de aquisição (particularmente útil quando se está corrigindo flags de áreas sem centroide na construção de polígonos utilizando linha e centróide);
- Adicionada a melhoria de verificar pontos cotados fora da equidistância na ferramenta de validação do terreno;
- Removido o processo de verificação de empilhamento de curvas (a validação de terreno já faz isso);

Correção de bug:

- Corrigido bug na construção do texto da flag de identificar geometria inválida, quando a chave primária tem tipo inteiro;
- Corrigido bug de feições geradas com vértices duplicados na ferramenta de criação de grid sistemático;
- Corrigido bug de erro na precisão dos vértices gerados na ferramenta de criação de grid sistemático;
- Corrigido bug de flag incorreta de delimitador não utilizado no processo de construir polígonos;
- Corrigido bug no processo de identificar vértice duplicado com camadas do tipo polígono (o primeiro ponto de cada linear ring era indicado como flag);

## 4.7.1 - 2023-05-10

Correção de bug:

- Correção de bug no menu (filtro de geometria estava quebrado);

## 4.7.0 - 2023-05-09

Novas funcionalidades:

- Novo processo de selecionar feições no canvas de camadas selecionadas;
- Novo processo de filtrar lista de camadas no processing por tipo geométrico;
- Novo processo de remover holes pequenos de camadas de cobertura;
- Novo processo de dissolver polígonos para vizinhos (heurística pelo maior comprimento da intersecção);
- Novo processo de construir grid de pontos dentro de polígonos;
- Novo processo de dividir polígonos;
- Novo processo de dividir polígonos por grid;
- Novo processo de selecionar por DE9IM;
- Novo processo de extrair feições por DE9IM;
- Processo de converter linha para multilinha portado do ferramentas experimentais;


Melhorias:

- Adicionada a opção de dar pan na barra de ferramentas de revisão;
- Adicionada mudanca de ferramenta atual nos icones das ferramentas de filtro;
- Processing de construção do diagrama de elevação portado para o Ferramentas de Edição;
- Adicionado o comportamento no seletor genérico de selecionar somente na camada ativa quando a tecla Alt estiver selecionada;
- Adicionada a opção de rodar a construção de polígonos por polígono de área geográfica (por MI);
- Melhoria de desempenho na construção de polígonos (adicionado paralelismo em thread);
- Melhoria de desempenho na verificação de delimitadores não utilizados no processo de construção de polígonos;
- Adicionada a opção de verificar ou não delimitadores não utilizados no processo de construção de polígonos;
- Melhoria de desempenho na identificação de erros de construção do terreno (roda em thread por área geográfica);
- A ferramenta de verificação de erros de relacionamentos espaciais agora permite regras com de9im e relacionamentos espaciais simultaneamente;
- Adicionada a opção de desligar todas as imagens ativas na ferramenta de seleção de raster;
- Adicionado o id da geometria na flag do identificar geometrias inválidas;
- O menu de aquisição agora permite reclassificação de polígono para ponto (particularmente útil quando se está corrigindo flags de áreas sem centroide na construção de polígonos utilizando linha e centroide);

Correção de bug:

- Corrigido o bug de sempre apontar flags quando a geometria tem buraco do processo de identificar geometrias com densidade incorreta de vértices;
- Correção de bug no processo de adicionar vértice em segmento compartilhado;
- Correção de bug no processo de dissolver polígonos com mesmo conjunto de atributos quando é passada uma área mínima para o dissolve;
- Correção de bug no acesso ao BDGEx (a url do serviço mudou e o código teve de ser atualizado, mudando a url do serviço de https para http);

## 4.6.0 - 2022-12-19

Novas funcionalidades:

- Novo processo de estender linhas próximas da moldura;
- Novo algoritmo de detecção de geometrias nulas;
- Novo processo de adicionar vértices não compartilhados nas intersecções (processo de correção associado ao processo de Identificar vértices não compartilhados na intersecção);
- Novo processo de adicionar vértices não compartilhados nos segmentos compartilhados (processo de correção associado ao processo de Identificar vértices não compartilhados nos segmentos compartilhados);
- Adicionada integração da Ferramenta de Controle de Qualidade (QA Toolbox) com o Ferramentas de Produção. Dessa forma, a QA Toolbox pode ser integrada à produção utilizando o Sistema de Apoio à Produção;
- Nova funcionalidade de adicionar filtro espacial às camadas (portado do ferramentas experimentais);
- Nova funcionalidade de filtrar por selecionados (portado do ferramentas experimentais);
- Nova funcionalidade de filtrar todos por geometria de selecionados (portado do ferramentas experimentais);
- Nova funcionalidade de remover filtros (portado do ferramentas experimentais);
- Nova funcionalidade de copiar geometrias selecionadas como WKT (portado do ferramentas experimentais);

Melhorias:

- Adicionada a opção de atribuir um id de atividade para o grid de revisão criado no processo de criar grid de edição;
- Melhorado o estilo do grid utilizado pela barra de ferramentas de revisão;
- Adicionada a funcionalidade de resetar o grid na barra ferramentas de revisão;
- Adicionado o caso de snap dentro da camada no snap hierárquico. Agora para cada camada de entrada, primeiramente é feito o snap dentro da camada de referência antes de atrair os elementos com hierarquia menor;
- Barra de atalhos refatorada. Alguns atalhos não utilizados frequentemente foram retirados e foram criadas novas barras para dar a opção do usuário escolher quais ele quer ativar.

Correção de bug:

- Correção de bug no identificar pontas soltas (o algoritmo estava levantando flag em vértice ocupado dentro do raio de busca);
- Correção de bug no identificar erros no terreno (o algoritmo estava levantando a geometria da flag confusa);
- Correção de crash ao rodar o snap hierárquico (o algoritmo agora só transmite as mudanças para o banco ao final do processo, mantendo os cálculos intermediários em camada de cache gravadas em camada temporária do processing do QGIS, ativado por meio da flag is_child_algorithm=True ao rodar o processo);

## 4.5.0 - 2022-09-08

Novas funcionalidades:

- Novo processo de identificar undershoot de polígonos;
- Novo processo de identificar erros de construção de redes (linhas que compartilham vértices não segmentadas dentro da camada, linhas não segmentadas com as camadas de filtro);
- Novo processo de identificar linhas com mesmo conjunto de atributos não unidas;
- Novo processo de carregamento de primeira camada com elemento de um csv (utilizado na construção de modelos);
- Novo processo de identificação de problemas no fluxo de drenagens;
- Novo processo de construir fatiamento do terreno segundo as regras do MTM;
- Novo processo de ativar a remoção automática de vértices nas camadas;
- Novo processo de bloquear a edição de atributos;
- Novo processo de identificar loops em drenagens;
- Novo processo de identificar problemas de direcionamento com elementos da rede (massas d'água com e sem fluxo, oceano, vala, sumidouro e vertedouro);
- Novo processo de identificar problemas nos ângulos entre os trechos de drenagem (verificar deltas);
- Nova barra de ferramentas de revisão;
- Novo processo de construir grid de revisão;

Melhorias:

- Melhoria de desempenho no identificar Z;
- Melhoria de desempenho no identificar geometrias inválidas;
- Melhoria de desempenho no identificar dangles;
- Melhoria no processo de validação do terreno (removidos os falso-positivos com a moldura);

Correção de bug:

- Tratamento de geometria nula no Identify Out Of Bounds Angles in Coverage;

## 4.4.0 - 2022-07-12

Novas funcionalidades:

- Nova ferramenta de alternar visibilidade de raster;
- Novo processo de remover camadas vazias do projeto (portado do Ferramentas Experimentais);
- Novo processo de identificar vértices duplicados;
- Novo processo de identificar feições com densidade alta de vértices;

Melhorias:

- Refatoração da interface de carregamento de camadas (remoção de funcionalidades não utilizadas e melhoria no filtro de camadas);
- Adicionadas flags de delimitador não utilizado no algoritmo Construir Polígonos com Delimitadores e Centroides;
- Adicionada a opção de verificar geometrias inválidas nos polígonos montados no algoritmo Construir Polígonos com Delimitadores e Centroides;
- Adicionada a opção de unir os polígonos com mesmo conjunto de atributos na saída do Construir Polígonos com Delimitadores e Centroides;
- Adicionado botão de mudar camada da barra de inspeção de raster pela camada ativa;
- Ferramenta de controle de qualidade agora agrupa as camadas carregadas em grupos;
- Ferramenta de contole de qualidade agora diferencia camadas carregadas nos processos de flags, por meio de parâmetro de configuração;
- Adicionada a opção de ignorar feições circulares no processo de identificar ângulos errados em edificações;
- Refatorado o processo de atribuir regras de atributação ao formulário de feições;
- Refatorado o processo de identificar overlaps. Agora ele também pega overlaps de linhas;
- Adicionada a opção de ordenar no inspetor de feições por um atributo;

Correção de Bug:

- Filtro de expressão do inspetor de feições agora é limpo quando o botão de trocar para a camada ativa é acionado;
- Corrigido o bug da ferramenta de aliases retirando os mapas de valores;

## 4.3.2 - 2022-05-30

Correção de bugs:

- Correção do proxy para os serviços https do BDGEx

## 4.3.1 - 2022-05-30

Novas funcionalidades:

- Adicionado processo de verificação de caracteres unicode;
- Adicionados parâmetros de densidade de pontos na criação de molduras;
- Adicionados novos casos no processo de identificação de geometrias inválidas (buraco intersectando fronteira de polígono);

Correção de bugs:

- Correção no template da EDGV 3.0;
- Correção nos endereços do BDGEx;
- Correção na janela de opções do DSGTools;
- Ajustado o número de casas decimais no snap hierárquico;
- Corrigido bug na SQL de filtragem do carregamento de camadas com elementos quando se utiliza o postgres mais novo;

## 4.3.0 - 2022-01-20

Novas funcionalidades:

- Novo menu de classificação

Novos algoritmos:

- Corretor ortográfico
- Verifica o UUID das feições
- Verifica a sobreposição de curvas de nível
- Identifica pequenos buracos
- Identifica interseções entre curvas de nível e linhas de drenagem
- Carrega um shapefile

Melhorias:

- Adequação dos processings de camadas para ser compatível com o SAP
- Compatibilidade com QGIS 3.22

Correção de bugs:

- Ferramenta de inspeção de feições, agora mostra a aproximação correta quando utilizado em linha ou áreas em latlong com porcentagem inferior a 100%
- O problema onde a Ferramenta de Aquisição com Ângulos Retos e a Ferramenta de Aquisição à Mão Livre não atribuíam os valores padrões nos formulários da feição foi corrigido
- Correção nos processings de geração de MI: remover MI que não existem

Changelog completo: <https://github.com/dsgoficial/DsgTools/wiki/Changelog-4.3>
