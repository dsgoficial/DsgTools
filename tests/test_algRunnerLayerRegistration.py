# -*- coding: utf-8 -*-
"""
Como o algRunner entrega camadas ao Processing (sanitizeProcessingParams e
runProcessing): no Qt6 o processing.run não aceita QgsMapLayer no dicionário,
e a camada vai como id. A camada tem de ser achada pelo contexto, e o
algoritmo filho que edita no lugar tem de editar a camada de quem chamou.
"""
import concurrent.futures
import unittest

from qgis.core import (
    QgsApplication,
    QgsFeature,
    QgsGeometry,
    QgsMapLayerStore,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProject,
    QgsVectorLayer,
)
from qgis.testing import start_app

start_app()

from DsgTools.core.DSGToolsProcessingAlgs.algRunner import (  # noqa: E402
    runProcessing,
    sanitizeProcessingParams,
)
from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import (  # noqa: E402
    DSGToolsProcessingAlgorithmProvider,
)


def camada(wkts, nome="entrada"):
    lyr = QgsVectorLayer("Polygon?crs=EPSG:31982", nome, "memory")
    feats = []
    for wkt in wkts:
        feat = QgsFeature(lyr.fields())
        feat.setGeometry(QgsGeometry.fromWkt(wkt))
        feats.append(feat)
    lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    return lyr


QUADRADOS = [
    "Polygon ((0 0, 1 0, 1 1, 0 1, 0 0))",
    "Polygon ((10 0, 11 0, 11 1, 10 1, 10 0))",
]
JANELA = ["Polygon ((-1 -1, 2 -1, 2 2, -1 2, -1 -1))"]


class TestAlgRunnerLayerRegistration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registro = QgsApplication.processingRegistry()
        cls.provider = registro.providerById("dsgtools")
        cls.criado_aqui = cls.provider is None
        if cls.criado_aqui:
            cls.provider = DSGToolsProcessingAlgorithmProvider()
            registro.addProvider(cls.provider)

    @classmethod
    def tearDownClass(cls):
        if cls.criado_aqui:
            QgsApplication.processingRegistry().removeProvider(cls.provider)

    def setUp(self):
        self.contexto = QgsProcessingContext()
        self.contexto.setProject(QgsProject.instance())

    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()

    def selecionar(self, entrada, janela, **kwargs):
        """native:selectbylocation edita a seleção da própria entrada."""
        return runProcessing(
            "native:selectbylocation",
            {"INPUT": entrada, "PREDICATE": [0], "INTERSECT": janela, "METHOD": 0},
            context=self.contexto,
            feedback=QgsProcessingFeedback(),
            **kwargs,
        )

    def guardada(self, lyr):
        return self.contexto.temporaryLayerStore().mapLayer(lyr.id()) is not None

    # ------------------------------------------------- camada do projeto

    def test_camada_do_projeto_vai_pelo_id(self):
        entrada = camada(QUADRADOS)
        QgsProject.instance().addMapLayer(entrada)
        self.assertEqual(
            sanitizeProcessingParams({"INPUT": entrada}, self.contexto),
            {"INPUT": entrada.id()},
        )
        self.assertEqual(self.contexto.temporaryLayerStore().count(), 0)

    def test_camada_do_projeto_editada_no_lugar(self):
        entrada = camada(QUADRADOS)
        QgsProject.instance().addMapLayer(entrada)
        self.selecionar(entrada, camada(JANELA, "janela"))
        self.assertEqual(entrada.selectedFeatureCount(), 1)

    # ------------------------------------------------ camada sem dono

    def test_camada_sem_dono_editada_no_lugar(self):
        """Camada intermediária (fora do projeto): a edição chega nela."""
        entrada = camada(QUADRADOS)
        self.selecionar(entrada, camada(JANELA, "janela"))
        self.assertEqual(entrada.selectedFeatureCount(), 1)

    def test_camada_sem_dono_volta_para_quem_chamou(self):
        """Depois da execução ela sai do store, sem dono, e continua usável."""
        entrada = camada(QUADRADOS)
        janela = camada(JANELA, "janela")
        self.selecionar(entrada, janela)
        for lyr in (entrada, janela):
            self.assertFalse(self.guardada(lyr))
            self.assertIsNone(lyr.parent())
            self.assertTrue(lyr.isValid())
        self.assertEqual(entrada.featureCount(), 2)
        # e serve para uma segunda execução
        entrada.removeSelection()
        self.selecionar(entrada, janela)
        self.assertEqual(entrada.selectedFeatureCount(), 1)

    def test_camada_sem_dono_volta_mesmo_com_erro(self):
        entrada = camada(QUADRADOS)
        with self.assertRaises(QgsProcessingException):
            runProcessing(
                "native:selectbylocation",
                {"INPUT": entrada, "PREDICATE": [0], "METHOD": 0},
                context=self.contexto,
                feedback=QgsProcessingFeedback(),
            )
        self.assertFalse(self.guardada(entrada))
        self.assertIsNone(entrada.parent())
        self.assertEqual(entrada.featureCount(), 2)

    def test_saida_igual_a_entrada(self):
        """
        native:createspatialindex devolve a própria entrada como OUTPUT: fora
        do modo filho o processing.run tira a camada do store e a devolve; é
        o mesmo objeto, inteiro.
        """
        entrada = camada(QUADRADOS)
        saida = runProcessing(
            "native:createspatialindex",
            {"INPUT": entrada},
            context=self.contexto,
            feedback=QgsProcessingFeedback(),
        )["OUTPUT"]
        self.assertEqual(saida.id(), entrada.id())
        self.assertFalse(self.guardada(entrada))
        self.assertEqual(entrada.featureCount(), 2)

    def test_mesma_camada_em_dois_parametros(self):
        """A mesma camada em dois parâmetros vira o mesmo id."""
        entrada = camada(QUADRADOS)
        tratados = sanitizeProcessingParams(
            {"INPUT": entrada, "LINES": entrada, "LISTA": [entrada]},
            self.contexto,
            [],
        )
        self.assertEqual(tratados["INPUT"], tratados["LINES"])
        self.assertEqual(tratados["LISTA"], [tratados["INPUT"]])

    # ------------------------------------------------- camada com dono

    def test_camada_de_outro_store_vai_clonada(self):
        """
        Camada que outro store segura (outro contexto) não é tirada dele: vai
        um clone, como antes.
        """
        outro = QgsMapLayerStore()
        entrada = camada(QUADRADOS)
        outro.addMapLayer(entrada)
        emprestadas = []
        tratados = sanitizeProcessingParams(
            {"INPUT": entrada}, self.contexto, emprestadas
        )
        self.assertNotEqual(tratados["INPUT"], entrada.id())
        self.assertEqual(emprestadas, [])
        self.assertIs(outro.mapLayer(entrada.id()), entrada)

    # ---------------------------------------------------------- threads

    def test_camada_de_outra_thread_vai_clonada(self):
        """
        Thread com contexto local recebendo camada criada na thread principal
        (compartilhada entre as threads): cada uma usa um clone, como antes.
        """
        compartilhada = camada(QUADRADOS)

        def tratar():
            contexto = QgsProcessingContext()
            emprestadas = []
            tratados = sanitizeProcessingParams(
                {"INPUT": compartilhada}, contexto, emprestadas
            )
            return tratados["INPUT"], len(emprestadas)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            resultados = [f.result() for f in [pool.submit(tratar) for _ in range(2)]]
        for id_entregue, n_emprestadas in resultados:
            self.assertNotEqual(id_entregue, compartilhada.id())
            self.assertEqual(n_emprestadas, 0)
        self.assertIsNone(compartilhada.parent())

    def test_camada_criada_na_propria_thread_editada_no_lugar(self):
        """Intermediária criada dentro da thread: a edição chega nela."""

        def rodar():
            contexto = QgsProcessingContext()
            local = camada(QUADRADOS, "local")
            janela = camada(JANELA, "janela")
            runProcessing(
                "native:selectbylocation",
                {
                    "INPUT": local,
                    "PREDICATE": [0],
                    "INTERSECT": janela,
                    "METHOD": 0,
                },
                context=contexto,
                feedback=QgsProcessingFeedback(),
            )
            return (
                local.selectedFeatureCount(),
                contexto.temporaryLayerStore().mapLayer(local.id()) is None,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            selecionadas, fora_do_store = pool.submit(rodar).result()
        self.assertEqual(selecionadas, 1)
        self.assertTrue(fora_do_store)


if __name__ == "__main__":
    unittest.main()
