# -*- coding: utf-8 -*-
"""
Algoritmos que alteram a camada de entrada (acrescentam vértice, ajustam ou
limpam geometrias) ou a dividem em outra, sobre camadas de memória com poucas
feições.
"""
import unittest

from qgis.core import QgsApplication, QgsGeometry, QgsProject

from tests.test_basicGeometryAlgs import AlgTestCase, camada, wkts


class TestEditAlgs(AlgTestCase):
    def assertGeometrias(self, lyr, esperadas):
        """Mesmas geometrias e mesmos vértices, sem depender do vértice inicial."""
        obtidas = [f.geometry() for f in lyr.getFeatures()]
        self.assertEqual(len(obtidas), len(esperadas))
        for obtida, wkt in zip(obtidas, esperadas):
            esperada = QgsGeometry.fromWkt(wkt)
            self.assertMesmaGeometria(obtida, esperada)
            self.assertEqual(
                {v.asWkt(6) for v in obtida.vertices()},
                {v.asWkt(6) for v in esperada.vertices()},
            )

    # ------------------------------------------------- vértice em aresta comum

    def test_addunsharedvertexonsharededges(self):
        """O vértice que só um dos vizinhos tem entra na aresta do outro."""
        areas = camada(
            "Polygon",
            [
                "Polygon ((0 0, 5 0, 5 5, 0 5, 0 0))",
                "Polygon ((5 0, 10 0, 10 5, 5 5, 5 2.5, 5 0))",
            ],
        )
        self.rodar(
            "addunsharedvertexonsharededgesalgorithm",
            {
                "INPUT_LINES": [],
                "INPUT_POLYGONS": [areas],
                "SELECTED": False,
                "SEARCH_RADIUS": 0.1,
            },
        )
        # a mudança fica na edição da camada, sem gravar
        self.assertTrue(areas.isEditable())
        self.assertGeometrias(
            areas,
            [
                "Polygon ((0 0, 5 0, 5 2.5, 5 5, 0 5, 0 0))",
                "Polygon ((5 0, 10 0, 10 5, 5 5, 5 2.5, 5 0))",
            ],
        )
        areas.rollBack()

    def test_addunsharedvertexonsharededges_linhas(self):
        """A ponta que chega no meio de outra linha vira vértice dela."""
        linhas = camada(
            "LineString", ["LineString (0 0, 10 0)", "LineString (5 0, 5 5)"]
        )
        self.rodar(
            "addunsharedvertexonsharededgesalgorithm",
            {
                "INPUT_LINES": [linhas],
                "INPUT_POLYGONS": [],
                "SELECTED": False,
                "SEARCH_RADIUS": 0.1,
            },
        )
        self.assertGeometrias(
            linhas, ["LineString (0 0, 5 0, 10 0)", "LineString (5 0, 5 5)"]
        )
        linhas.rollBack()

    # ---------------------------------------------------- vértice em cruzamento

    def test_addunsharedvertexonintersections(self):
        """Cruzamento de linhas, e de linha com contorno, vira vértice dos dois."""
        linhas = camada(
            "LineString",
            [
                "LineString (0 0, 10 0)",
                "LineString (5 -5, 5 5)",
                "LineString (0 20, 10 20)",
            ],
            nome="linhas",
        )
        # o anel começa no meio da base para a linha não cruzar a aresta que o
        # fecha: o snap do QGIS não insere vértice nela, e no 4.2 o algoritmo
        # termina sem esse vértice (no 4.4 ele entra)
        area = camada(
            "Polygon",
            ["Polygon ((7.5 15, 8 15, 8 25, 7 25, 7 15, 7.5 15))"],
            nome="area",
        )
        self.rodar(
            "addunsharedvertexonintersectionsalgorithm",
            {
                "INPUT_POINTS": [],
                "INPUT_LINES": [linhas],
                "INPUT_POLYGONS": [area],
                "SELECTED": False,
                "SEARCH_RADIUS": 0.1,
            },
        )
        self.assertGeometrias(
            linhas,
            [
                "LineString (0 0, 5 0, 10 0)",
                "LineString (5 -5, 5 0, 5 5)",
                "LineString (0 20, 7 20, 8 20, 10 20)",
            ],
        )
        self.assertGeometrias(
            area, ["Polygon ((7.5 15, 8 15, 8 20, 8 25, 7 25, 7 20, 7 15, 7.5 15))"]
        )
        linhas.rollBack()
        area.rollBack()

    def test_identifyunsharedvertexonintersections_pontos(self):
        """
        Ponto sobre a linha, sem vértice ali, é flag; sobre um vértice não é.
        A condição ficou invertida desde 55858cd0, e ponto nunca virava flag.
        """
        pontos = camada("Point", ["Point (3 0)", "Point (6 0)"], nome="pontos")
        linhas = camada("LineString", ["LineString (0 0, 6 0, 10 0)"], nome="linhas")
        flags = self.rodar(
            "identifyunsharedvertexonintersectionsalgorithm",
            {
                "INPUT_POINTS": [pontos],
                "INPUT_LINES": [linhas],
                "INPUT_POLYGONS": [],
                "SELECTED": False,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(wkts(flags), ["Point (3 0)"])

    def test_addunsharedvertexonintersections_pontos(self):
        """Ponto sobre a linha vira vértice dela."""
        pontos = camada("Point", ["Point (3 0)"], nome="pontos")
        linhas = camada("LineString", ["LineString (0 0, 10 0)"], nome="linhas")
        self.addCleanup(linhas.rollBack)
        self.addCleanup(pontos.rollBack)
        self.rodar(
            "addunsharedvertexonintersectionsalgorithm",
            {
                "INPUT_POINTS": [pontos],
                "INPUT_LINES": [linhas],
                "INPUT_POLYGONS": [],
                "SELECTED": False,
                "SEARCH_RADIUS": 0.1,
            },
        )
        self.assertGeometrias(linhas, ["LineString (0 0, 3 0, 10 0)"])

    # ------------------------------------------------------ segmentos de linhas

    def test_identifysegmenterrorsbetweenlines_por_id(self):
        """
        Camadas do projeto passadas pelo id, como faz a toolbox: só são
        achadas com o contexto da execução ("Could not load source layer for
        INPUT"). Com o objeto da camada (test_flagAlgs) o erro não aparece.
        """
        entrada = camada("LineString", ["LineString (0 0, 10 0)"], nome="entrada")
        referencia = camada(
            "LineString", ["LineString (0 0, 5 0.1, 10 0)"], nome="referencia"
        )
        QgsProject.instance().addMapLayers([entrada, referencia])
        flags = self.rodar(
            "identifysegmenterrorsbetweenlines",
            {
                "INPUT": entrada.id(),
                "REFERENCE_LINE": referencia.id(),
                "SEARCH_RADIUS": 1,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)

    def test_fixsegmenterrorsbetweenlines_sem_erro(self):
        """Linhas iguais: nada muda."""
        wkt = ["LineString (0 10, 10 10)"]
        entrada = camada("LineString", wkt, nome="entrada")
        referencia = camada("LineString", wkt, nome="referencia")
        self.rodar(
            "fixsegmenterrorsbetweenlines",
            {"INPUT": entrada, "REFERENCE_LINE": referencia, "SEARCH_RADIUS": 0.5},
        )
        self.assertEqual(wkts(entrada), wkts(referencia))

    def test_fixsegmenterrorsbetweenlines(self):
        """A referência é ajustada aos vértices da entrada dentro do raio."""
        entrada = camada("LineString", ["LineString (0 0, 10 0)"], nome="entrada")
        referencia = camada(
            "LineString", ["LineString (0 0.1, 10 0)"], nome="referencia"
        )
        self.addCleanup(entrada.rollBack)
        self.addCleanup(referencia.rollBack)
        self.rodar(
            "fixsegmenterrorsbetweenlines",
            {"INPUT": entrada, "REFERENCE_LINE": referencia, "SEARCH_RADIUS": 0.5},
        )
        self.assertEqual(wkts(entrada), ["LineString (0 0, 10 0)"])
        self.assertEqual(wkts(referencia), ["LineString (0 0, 10 0)"])

    # ------------------------------------------------------- dividir polígonos

    def _dividir(self, fator, sobreposicao):
        entrada = camada(
            "Polygon",
            ["Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"],
            ["nome:string"],
            [["a"]],
        )
        return list(
            self.rodar(
                "splitpolygons",
                {
                    "INPUT": entrada,
                    "PARAM": fator,
                    "OVERLAP": sobreposicao,
                    "OUTPUT": "memory:",
                },
            )["OUTPUT"].getFeatures()
        )

    def test_splitpolygons(self):
        """Fator 1 = 4 partes, com prioridade de cima para baixo e da esquerda."""
        partes = {f["priority"]: f.geometry() for f in self._dividir(1, 0)}
        esperadas = {
            1: "Polygon ((0 5, 5 5, 5 10, 0 10, 0 5))",
            2: "Polygon ((5 5, 10 5, 10 10, 5 10, 5 5))",
            3: "Polygon ((0 0, 5 0, 5 5, 0 5, 0 0))",
            4: "Polygon ((5 0, 10 0, 10 5, 5 5, 5 0))",
        }
        self.assertEqual(set(partes), set(esperadas))
        for prioridade, wkt in esperadas.items():
            self.assertMesmaGeometria(partes[prioridade], wkt)

    def test_splitpolygons_sobreposicao(self):
        """Cada parte avança OVERLAP sobre as vizinhas, sem sair do polígono."""
        partes = [f.geometry() for f in self._dividir(1, 1)]
        self.assertEqual(len(partes), 4)
        for parte in partes:
            caixa = parte.boundingBox()
            self.assertAlmostEqual(caixa.width(), 6)
            self.assertAlmostEqual(caixa.height(), 6)
        self.assertMesmaGeometria(
            QgsGeometry.unaryUnion(partes), "Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"
        )

    def test_splitpolygons_atributos(self):
        """
        As partes guardam os atributos do polígono: no PyQGIS o
        setFields(fields) tem initAttributes=True e os apaga.
        """
        self.assertEqual([f["nome"] for f in self._dividir(1, 0)], ["a"] * 4)

    # ------------------------------------------------------------ limpeza GRASS

    def _limpar(self, algoritmo, entrada):
        """
        Dois polígonos que se sobrepõem em x de 5 a 6: o v.clean quebra a
        sobreposição, que vira flag, e a área coberta continua a mesma.
        """
        alg = QgsApplication.processingRegistry().algorithmById("grass7:v.clean")
        if alg is None or not alg.canExecute()[0]:
            self.skipTest("GRASS não está instalado neste QGIS")
        areas = camada(
            "Polygon",
            [
                "Polygon ((0 0, 6 0, 6 5, 0 5, 0 0))",
                "Polygon ((5 0, 10 0, 10 5, 5 5, 5 0))",
            ],
            ["nome:string"],
            [["a"], ["b"]],
        )
        self.addCleanup(areas.rollBack)
        flags = self.rodar(
            algoritmo,
            {
                entrada: [areas] if entrada == "INPUTLAYERS" else areas,
                "SELECTED": False,
                "TOLERANCE": 0.01,
                "MINAREA": 0.0001,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        uniao = QgsGeometry.unaryUnion([f.geometry() for f in flags.getFeatures()])
        self.assertAlmostEqual(uniao.area(), 5, places=3)
        coberta = QgsGeometry.unaryUnion([f.geometry() for f in areas.getFeatures()])
        self.assertAlmostEqual(coberta.area(), 50, places=3)

    def test_cleangeometries(self):
        self._limpar("cleangeometries", "INPUT")

    def test_topologicalclean(self):
        self._limpar("topologicalclean", "INPUTLAYERS")


if __name__ == "__main__":
    unittest.main()
