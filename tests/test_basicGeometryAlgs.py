# -*- coding: utf-8 -*-
"""
Algoritmos geométricos pequenos do provider, sobre camadas de memória com
poucas feições: cada teste diz a geometria ou a contagem que espera, em WKT,
sem saída gravada em arquivo.
"""
import os
import shutil
import tempfile
import unittest

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransformContext,
    QgsVectorFileWriter,
    QgsFeature,
    QgsGeometry,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProcessingUtils,
    QgsProject,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.testing import start_app

start_app()

import processing  # noqa: E402
from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import (  # noqa: E402
    DSGToolsProcessingAlgorithmProvider,
)

CRS = "EPSG:31982"


def camada(tipo, wkts, campos=None, valores=None, nome="entrada"):
    """
    Camada de memória com uma feição por WKT; campos no formato do URI
    ("nome:string"), valores uma lista por feição.
    """
    uri = "{0}?crs={1}".format(tipo, CRS)
    for campo in campos or []:
        uri += "&field={0}".format(campo)
    lyr = QgsVectorLayer(uri, nome, "memory")
    assert lyr.isValid(), uri
    feats = []
    for i, wkt in enumerate(wkts):
        feat = QgsFeature(lyr.fields())
        if wkt is not None:
            feat.setGeometry(QgsGeometry.fromWkt(wkt))
        if valores is not None:
            feat.setAttributes(list(valores[i]))
        feats.append(feat)
    lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    return lyr


def wkts(lyr, precisao=6):
    return sorted(f.geometry().asWkt(precisao) for f in lyr.getFeatures())


class AlgTestCase(unittest.TestCase):
    """Base sem testes: registra o provider e roda algoritmos dele."""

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
        # o contexto guarda as camadas de saída: fica vivo até o fim do teste
        self.contexto = QgsProcessingContext()
        self.contexto.setProject(QgsProject.instance())

    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()

    def rodar(self, alg, parametros, feedback=None):
        """Roda o algoritmo e troca o id de camada de saída pela camada."""
        resultado = processing.run(
            "dsgtools:" + alg,
            parametros,
            context=self.contexto,
            feedback=feedback or QgsProcessingFeedback(),
        )
        saida = {}
        for chave, valor in resultado.items():
            if isinstance(valor, str):
                lyr = QgsProcessingUtils.mapLayerFromString(valor, self.contexto)
                saida[chave] = lyr if lyr is not None else valor
            else:
                saida[chave] = valor
        return saida

    def assertMesmaGeometria(self, obtida, esperada):
        g1 = obtida if isinstance(obtida, QgsGeometry) else QgsGeometry.fromWkt(obtida)
        g2 = (
            esperada
            if isinstance(esperada, QgsGeometry)
            else QgsGeometry.fromWkt(esperada)
        )
        self.assertTrue(
            g1.isGeosEqual(g2), "{0} != {1}".format(g1.asWkt(6), g2.asWkt(6))
        )


class TestBasicGeometryAlgs(AlgTestCase):
    # ------------------------------------------------------------------ linhas

    def test_line2multiline(self):
        entrada = camada(
            "LineString", ["LineString (0 0, 10 0)", "LineString (0 5, 0 15)"]
        )
        saida = self.rodar("line2multiline", {"INPUT": entrada, "OUTPUT": "memory:"})[
            "OUTPUT"
        ]
        self.assertEqual(saida.wkbType(), QgsWkbTypes.Type.MultiLineString)
        self.assertEqual(
            wkts(saida),
            ["MultiLineString ((0 0, 10 0))", "MultiLineString ((0 5, 0 15))"],
        )

    def test_extractmiddlevertexonline(self):
        """Vértice de índice n//2 de cada parte; com dois vértices, o primeiro."""
        entrada = camada(
            "MultiLineString",
            [
                "MultiLineString ((0 0, 10 0, 20 0))",
                "MultiLineString ((0 10, 1 10, 2 10, 3 10))",
                "MultiLineString ((0 20, 5 20), (0 30, 4 30, 8 30))",
            ],
            ["nome:string"],
            [["a"], ["b"], ["c"]],
        )
        saida = self.rodar(
            "extractmiddlevertexonlinealgorithm",
            {"INPUT": entrada, "OUTPUT": "memory:"},
        )["OUTPUT"]
        obtido = sorted(
            (f["nome"], f["part_id"], f.geometry().asWkt(0))
            for f in saida.getFeatures()
        )
        self.assertEqual(
            obtido,
            [
                ("a", 0, "Point (10 0)"),
                ("b", 0, "Point (2 10)"),
                ("c", 0, "Point (0 20)"),
                ("c", 1, "Point (4 30)"),
            ],
        )

    def test_setlineorientation(self):
        horario = "LineString (0 0, 0 10, 10 10, 10 0, 0 0)"
        antihorario = "LineString (0 0, 10 0, 10 10, 0 10, 0 0)"
        for orientacao, esperado in ((0, horario), (1, antihorario)):
            with self.subTest(orientacao=orientacao):
                entrada = camada("LineString", [horario, antihorario])
                saida = self.rodar(
                    "setlineorientation",
                    {"INPUT": entrada, "ORIENTATION": orientacao, "OUTPUT": "memory:"},
                )["OUTPUT"]
                self.assertEqual(saida.featureCount(), 2)
                for f in saida.getFeatures():
                    self.assertEqual(f.geometry().asWkt(0), esperado)

    def test_splitlinesatmaximumlength(self):
        entrada = camada(
            "LineString", ["LineString (0 0, 25 0)", "LineString (0 10, 4 10)"]
        )
        saida = self.rodar(
            "splitlinesatmaximumlengthalgorithm",
            {"INPUT": entrada, "MAX_LENGTH": 10, "OUTPUT": "memory:"},
        )["OUTPUT"]
        comprimentos = sorted(
            round(f.geometry().length(), 6) for f in saida.getFeatures()
        )
        self.assertEqual(comprimentos, [4, 5, 10, 10])
        self.assertTrue(all(c <= 10 for c in comprimentos))

    def test_identifyduplicatedvertexes(self):
        entrada = camada(
            "LineString",
            ["LineString (0 0, 5 0, 5 0, 10 0)", "LineString (0 10, 5 10, 10 10)"],
        )
        flags = self.rodar(
            "identifyduplicatedvertexesalgorithm",
            {"INPUT": entrada, "SELECTED": False, "FLAGS": "memory:"},
        )["FLAGS"]
        self.assertEqual(wkts(flags, 0), ["Point (5 0)"])

    def test_removeduplicatevertexes(self):
        """Edita a entrada no lugar."""
        entrada = camada(
            "LineString",
            ["LineString (0 0, 5 0, 5 0, 10 0)", "LineString (0 10, 5 10, 10 10)"],
        )
        self.rodar(
            "removeduplicatevertexesalgorithm",
            {"INPUT": entrada, "SELECTED": False, "TOLERANCE": 0.001},
        )
        self.assertEqual(
            wkts(entrada, 0),
            ["LineString (0 0, 5 0, 10 0)", "LineString (0 10, 5 10, 10 10)"],
        )

    def test_snaptogridandupdate(self):
        """Edita a entrada no lugar, com a grade do tamanho da tolerância."""
        entrada = camada("LineString", ["LineString (0.4 0.4, 10.6 -0.2)"])
        self.rodar(
            "snaptogridandupdate",
            {"INPUT": entrada, "SELECTED": False, "TOLERANCE": 1},
        )
        self.assertEqual(wkts(entrada, 3), ["LineString (0 0, 11 0)"])

    def test_identifygeometrieswithlargevertexdensity(self):
        """Só os vértices a menos do raio de outro vértice da mesma feição."""
        entrada = camada(
            "LineString",
            [
                "LineString (0 0, 0.3 0, 0.6 0, 10 0)",
                "LineString (0 10, 5 10, 10 10)",
            ],
        )
        flags = self.rodar(
            "identifygeometrieswithlargevertexdensityalgorithm",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "SEARCH_RADIUS": 1,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(
            wkts(flags, 1), ["Point (0 0)", "Point (0.3 0)", "Point (0.6 0)"]
        )

    # ---------------------------------------------------------------- polígonos

    def test_donutholeextractor(self):
        com_furo = "Polygon ((0 0, 10 0, 10 10, 0 10, 0 0), (2 2, 4 2, 4 4, 2 4, 2 2))"
        sem_furo = "Polygon ((20 0, 30 0, 30 10, 20 10, 20 0))"
        entrada = camada("Polygon", [com_furo, sem_furo])
        saida = self.rodar(
            "donutholeextractor",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "OUTERSHELL": "memory:",
                "DONUTHOLE": "memory:",
            },
        )
        cascas = sorted(
            (f.geometry() for f in saida["OUTERSHELL"].getFeatures()),
            key=lambda g: g.boundingBox().xMinimum(),
        )
        self.assertEqual(len(cascas), 2)
        self.assertMesmaGeometria(cascas[0], "Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))")
        self.assertMesmaGeometria(cascas[1], sem_furo)
        furos = list(saida["DONUTHOLE"].getFeatures())
        self.assertEqual(len(furos), 1)
        self.assertMesmaGeometria(
            furos[0].geometry(), "Polygon ((2 2, 4 2, 4 4, 2 4, 2 2))"
        )

    def test_identifymultigeometries(self):
        entrada = camada(
            "MultiPolygon",
            [
                "MultiPolygon (((0 0, 1 0, 1 1, 0 1, 0 0)))",
                "MultiPolygon (((5 0, 6 0, 6 1, 5 1, 5 0)), ((8 0, 9 0, 9 1, 8 1, 8 0)))",
            ],
        )
        flags = self.rodar(
            "identifymultigeometries",
            {"INPUT": entrada, "SELECTED": False, "FLAGS": "memory:"},
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)
        flag = next(flags.getFeatures()).geometry()
        self.assertTrue(
            flag.intersects(QgsGeometry.fromWkt("Polygon ((5 0, 9 0, 9 1, 5 1, 5 0))"))
        )

    def test_creategridfromcoordinates(self):
        saida = self.rodar(
            "creategridfromcoordinatesalgorithm",
            {
                "X_MIN": 0,
                "Y_MIN": 0,
                "X_MAX": 10,
                "Y_MAX": 10,
                "N_TILES_X": 2,
                "N_TILES_Y": 2,
                "CRS": CRS,
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        celulas = [f.geometry() for f in saida.getFeatures()]
        self.assertEqual(len(celulas), 4)
        self.assertEqual(sorted(round(g.area(), 6) for g in celulas), [25] * 4)
        self.assertMesmaGeometria(
            QgsGeometry.unaryUnion(celulas), "Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"
        )

    def test_numberpolygons(self):
        """Norte para sul e, na mesma linha, oeste para leste."""
        quadrado = "Polygon (({0} {1}, {2} {1}, {2} {3}, {0} {3}, {0} {1}))"
        entrada = camada(
            "Polygon",
            [
                quadrado.format(10, 0, 20, 10),  # sudeste
                quadrado.format(0, 10, 10, 20),  # noroeste
                quadrado.format(0, 0, 10, 10),  # sudoeste
                quadrado.format(10, 10, 20, 20),  # nordeste
            ],
            ["nome:string"],
            [["SE"], ["NO"], ["SO"], ["NE"]],
        )
        saida = self.rodar(
            "numberpolygons",
            {
                "INPUT_LAYER": entrada,
                "DIRECTION": 0,
                "ATTRIBUTE_NAME": "ord",
                "OUTPUT_LAYER": "memory:",
            },
        )["OUTPUT_LAYER"]
        ordem = [f["nome"] for f in sorted(saida.getFeatures(), key=lambda f: f["ord"])]
        self.assertEqual(ordem, ["NO", "NE", "SO", "SE"])

    # ---------------------------------------------------------------- seleção

    def test_extractbyde9im(self):
        """
        A matriz é a da feição de INTERSECT em relação à de INPUT
        (engine.relatePattern(intersect, entrada)): 'T*****FF*' é 'contém',
        e o ponto na borda não entra.
        """
        quadrado = camada("Polygon", ["Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"])
        pontos = camada(
            "Point",
            ["Point (5 5)", "Point (0 5)", "Point (20 20)"],
            ["nome:string"],
            [["dentro"], ["borda"], ["fora"]],
        )
        saida = self.rodar(
            "extractbyde9im",
            {
                "INPUT": pontos,
                "INTERSECT": quadrado,
                "DE9IM": "T*****FF*",
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        self.assertEqual([f["nome"] for f in saida.getFeatures()], ["dentro"])

    def test_selectbyde9im(self):
        quadrado = camada("Polygon", ["Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"])
        pontos = camada(
            "Point",
            ["Point (5 5)", "Point (0 5)", "Point (20 20)"],
            ["nome:string"],
            [["dentro"], ["borda"], ["fora"]],
        )
        QgsProject.instance().addMapLayers([pontos, quadrado])
        self.rodar(
            "selectbyde9im",
            {"INPUT": pontos, "INTERSECT": quadrado, "DE9IM": "T*****FF*", "METHOD": 0},
        )
        self.assertEqual([f["nome"] for f in pontos.selectedFeatures()], ["dentro"])

    # --------------------------------------------------------------- atributos

    def test_exportfeaturesbyattribute(self):
        entrada = camada(
            "Point",
            ["Point (0 0)", "Point (1 0)", "Point (2 0)"],
            ["tipo:integer"],
            [[1], [2], [1]],
        )
        saida = self.rodar(
            "exportfeaturesbyattribute",
            {
                "INPUT": entrada,
                "FIELD": "tipo",
                "OPERATOR": 0,
                "VALUE": "1",
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        self.assertEqual(wkts(saida, 0), ["Point (0 0)", "Point (2 0)"])

    def test_azimuthcalculation(self):
        """
        Grava no campo o ângulo do menor retângulo orientado; com
        FEATURES_SELECTED falso, não sobrescreve o que já está preenchido.
        """
        retangulo = QgsGeometry.fromWkt("Polygon ((0 0, 20 0, 20 2, 0 2, 0 0))")
        girado = QgsGeometry(retangulo)
        girado.rotate(30, retangulo.centroid().asPoint())
        entrada = camada(
            "Polygon",
            [girado.asWkt(), girado.asWkt()],
            ["azimute:integer"],
            [[None], [7]],
        )
        self.rodar(
            "azimuthcalculation",
            {
                "INPUT_LAYER": entrada,
                "FEATURES_SELECTED": False,
                "ATTRIBUTE": "azimute",
            },
        )
        valores = sorted(f["azimute"] for f in entrada.getFeatures())
        self.assertEqual(valores[0], 7)
        self.assertIn(valores[1] % 180, (30, 120))

    def test_filterlayerlistbygeometrytype(self):
        ponto = camada("Point", ["Point (0 0)"], nome="p")
        linha = camada("LineString", ["LineString (0 0, 1 1)"], nome="l")
        poligono = camada("Polygon", ["Polygon ((0 0, 1 0, 1 1, 0 0))"], nome="a")
        QgsProject.instance().addMapLayers([ponto, linha, poligono])
        saida = self.rodar(
            "filterlayerlistbygeometrytype",
            {"INPUT_LAYERS": [poligono, ponto, linha]},
        )
        self.assertEqual(saida["POINT_OUTPUT"], [ponto.id()])
        self.assertEqual(saida["LINE_OUTPUT"], [linha.id()])
        self.assertEqual(saida["POLYGON_OUTPUT"], [poligono.id()])

    def test_stringcsvtolayerlist(self):
        """Nomes exatos e curinga; camada inexistente é ignorada."""
        a = camada("Point", ["Point (0 0)"], nome="hid_ponto_p")
        b = camada("LineString", ["LineString (0 0, 1 1)"], nome="hid_trecho_l")
        c = camada("Polygon", ["Polygon ((0 0, 1 0, 1 1, 0 0))"], nome="veg_campo_a")
        QgsProject.instance().addMapLayers([a, b, c])
        saida = self.rodar(
            "stringcsvtolayerlistalgorithm",
            {"INPUTLAYERS": "veg_campo_a, hid_*, nao_existe"},
        )
        self.assertEqual(sorted(saida["OUTPUT"]), sorted([a.id(), b.id(), c.id()]))
        saida = self.rodar("stringcsvtolayerlistalgorithm", {"INPUTLAYERS": "hid_*_l"})
        self.assertEqual(saida["OUTPUT"], [b.id()])

    def test_stringcsvtofirstlayerwithelements(self):
        vazia = camada("Point", [], nome="vazia")
        cheia = camada("Point", ["Point (0 0)"], nome="cheia")
        QgsProject.instance().addMapLayers([vazia, cheia])
        saida = self.rodar(
            "stringcsvtofirstlayerwithelementsalgorithm",
            {"INPUTLAYERS": "vazia, cheia"},
        )
        self.assertEqual(saida["OUTPUT"].id(), cheia.id())

    # ---------------------------------------------------------------- drenagem

    def test_identifydrainageflowissues(self):
        """
        Nó com só saídas (duas nascentes juntas), só chegadas (duas linhas
        terminando juntas, sem continuação) e nó de 4 linhas viram flag; a
        confluência normal (2 chegam, 1 sai) e as pontas soltas não.
        """
        entrada = camada(
            "LineString",
            [
                # confluência normal em (10 0)
                "LineString (0 5, 10 0)",
                "LineString (0 -5, 10 0)",
                "LineString (10 0, 20 0)",
                # duas linhas saindo de (30 0) e nada chegando
                "LineString (30 0, 40 5)",
                "LineString (30 0, 40 -5)",
                # duas linhas chegando em (60 0) e nada saindo
                "LineString (50 5, 60 0)",
                "LineString (50 -5, 60 0)",
                # quatro linhas em (80 0)
                "LineString (70 5, 80 0)",
                "LineString (70 -5, 80 0)",
                "LineString (80 0, 90 5)",
                "LineString (80 0, 90 -5)",
            ],
        )
        flags = self.rodar(
            "identifydrainageflowissues", {"INPUT": entrada, "FLAGS": "memory:"}
        )["FLAGS"]
        self.assertEqual(
            wkts(flags, 0), ["Point (30 0)", "Point (60 0)", "Point (80 0)"]
        )

    def test_identifydrainageangleissues(self):
        """Mudança de direção maior que 90 graus no nó vira flag."""
        entrada = camada(
            "LineString",
            [
                # segue reto em (10 0)
                "LineString (0 0, 10 0)",
                "LineString (10 0, 20 0)",
                # volta para trás em (40 0)
                "LineString (30 0, 40 0)",
                "LineString (40 0, 31 1)",
            ],
        )
        flags = self.rodar(
            "identifydrainageangleissues", {"INPUT": entrada, "FLAGS": "memory:"}
        )["FLAGS"]
        self.assertEqual(wkts(flags, 0), ["Point (40 0)"])

    def test_streamorder(self):
        """
        Toda linha sai com stream_order >= 1, as nascentes com 1, e a ordem
        nunca cai rio abaixo.
        """
        entrada = camada(
            "LineString",
            [
                "LineString (0 10, 10 0)",
                "LineString (0 -10, 10 0)",
                "LineString (10 0, 20 0)",
                "LineString (15 10, 20 0)",
                "LineString (20 0, 30 0)",
            ],
            ["nome:string"],
            [["n1"], ["n2"], ["m1"], ["n3"], ["foz"]],
        )
        saida = self.rodar("streamorder", {"INPUT": entrada, "OUTPUT": "memory:"})[
            "OUTPUT"
        ]
        ordem = {f["nome"]: f["stream_order"] for f in saida.getFeatures()}
        self.assertEqual(set(ordem), {"n1", "n2", "m1", "n3", "foz"})
        self.assertEqual((ordem["n1"], ordem["n2"], ordem["n3"]), (1, 1, 1))
        self.assertGreater(ordem["m1"], ordem["n1"])
        self.assertGreaterEqual(ordem["foz"], max(ordem["m1"], ordem["n3"]))

    # ------------------------------------------------------------- polígonos 2

    def entradaFuros(self):
        """
        Polígono tipo 1 com dois furos, cada um preenchido por uma ilha: a
        pequena (área 4, tipo 2) e a grande (área 400, tipo 3).
        """
        return camada(
            "Polygon",
            [
                "Polygon ((0 0, 100 0, 100 100, 0 100, 0 0),"
                " (10 10, 12 10, 12 12, 10 12, 10 10),"
                " (50 50, 70 50, 70 70, 50 70, 50 50))",
                "Polygon ((10 10, 12 10, 12 12, 10 12, 10 10))",
                "Polygon ((50 50, 70 50, 70 70, 50 70, 50 50))",
            ],
            ["tipo:integer"],
            [[1], [2], [3]],
        )

    def test_smallholeremover(self):
        """
        A ilha num furo menor que a área máxima recebe os atributos do
        polígono de fora; a do furo grande fica como está.
        """
        saida = self.rodar(
            "smallholeremoveralgorithm",
            {
                "INPUT": self.entradaFuros(),
                "SELECTED": False,
                "DISSOLVE_OUTPUT": False,
                "MAX_HOLE_AREA_TO_ELIMINATE": 50,
                "OUPUT": "memory:",
            },
        )["OUPUT"]
        tipos = sorted(
            (round(f.geometry().area()), f["tipo"]) for f in saida.getFeatures()
        )
        self.assertEqual(tipos, [(4, 1), (400, 3), (10000 - 404, 1)])

    def test_smallholeremover_dissolve(self):
        """Com dissolve por tipo, a ilha pequena some dentro do polígono de fora."""
        saida = self.rodar(
            "smallholeremoveralgorithm",
            {
                "INPUT": self.entradaFuros(),
                "SELECTED": False,
                "DISSOLVE_OUTPUT": True,
                "DISSOLVE_ATTRIBUTE_LIST": ["tipo"],
                "MAX_HOLE_AREA_TO_ELIMINATE": 50,
                "OUPUT": "memory:",
            },
        )["OUPUT"]
        porTipo = {f["tipo"]: f.geometry() for f in saida.getFeatures()}
        self.assertEqual(saida.featureCount(), 2)
        self.assertMesmaGeometria(
            porTipo[1],
            "Polygon ((0 0, 100 0, 100 100, 0 100, 0 0),"
            " (50 50, 70 50, 70 70, 50 70, 50 50))",
        )
        self.assertMesmaGeometria(
            porTipo[3], "Polygon ((50 50, 70 50, 70 70, 50 70, 50 50))"
        )

    def test_identifywrongbuildingangles(self):
        """Retângulo passa; paralelogramo de 60 graus tem os 4 cantos marcados."""
        entrada = camada(
            "Polygon",
            [
                "Polygon ((0 0, 20 0, 20 10, 0 10, 0 0))",
                "Polygon ((100 0, 120 0, 125 8.660254, 105 8.660254, 100 0))",
            ],
        )
        flags = self.rodar(
            "identifywrongbuildinganglesalgorithm",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "TOLERANCE": 5,
                "IGNORE_CIRCLES": False,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(
            wkts(flags, 0),
            ["Point (100 0)", "Point (105 9)", "Point (120 0)", "Point (125 9)"],
        )

    def test_findsmallclosedlines(self):
        """Remove da entrada o anel pequeno; linha aberta e anel grande ficam."""
        entrada = camada(
            "LineString",
            [
                "LineString (0 0, 1 0, 1 1, 0 1, 0 0)",
                "LineString (10 0, 11 0)",
                "LineString (20 0, 40 0, 40 20, 20 20, 20 0)",
            ],
            ["nome:string"],
            [["anel_pequeno"], ["aberta"], ["anel_grande"]],
        )
        self.rodar(
            "findsmallclosedlinesalgorithm",
            {"INPUT": entrada, "MIN_LENGTH": 10, "METHOD": 0},
        )
        self.assertEqual(
            sorted(f["nome"] for f in entrada.getFeatures()),
            ["aberta", "anel_grande"],
        )

    def test_detectnullgeometries(self):
        """Avisa a camada com geometria nula e põe estilo condicional em todas."""

        class Avisos(QgsProcessingFeedback):
            def __init__(self):
                super().__init__()
                self.avisos = []

            def pushWarning(self, texto):
                self.avisos.append(texto)

        com_nula = camada("Point", ["Point (0 0)", None], nome="com_nula")
        sem_nula = camada("Point", ["Point (0 0)"], nome="sem_nula")
        avisos = Avisos()
        self.rodar(
            "detectnullgeometriesalgorithm",
            {"INPUT_LAYERS": [com_nula, sem_nula], "RUN_CHECK_ON_INPUT": True},
            feedback=avisos,
        )
        texto = " ".join(avisos.avisos)
        self.assertIn("com_nula", texto)
        self.assertNotIn("sem_nula", texto)
        for lyr in (com_nula, sem_nula):
            self.assertEqual(len(lyr.conditionalStyles().rowStyles()), 1)

    # ------------------------------------------------ interseções que faltam

    def linhasEmCruz(self):
        """Horizontal cruzada por duas verticais: interseções em (3 0) e (7 0)."""
        horizontal = camada("LineString", ["LineString (0 0, 10 0)"], nome="h")
        verticais = camada(
            "LineString",
            ["LineString (3 -5, 3 5)", "LineString (7 -5, 7 5)"],
            ["tipo:integer"],
            [[1], [2]],
            nome="v",
        )
        return horizontal, verticais

    def test_identifymissingpointsonlineintersections(self):
        """Cruzamento sem ponto vira flag; o que tem ponto não."""
        horizontal, verticais = self.linhasEmCruz()
        pontos = camada("Point", ["Point (3 0)"])
        flags = self.rodar(
            "identifymissingpointsonlineintersections",
            {
                "INPUT_LINES_1": horizontal,
                "INPUT_LINES_2": verticais,
                "INPUT_INTERSECTION": pontos,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(wkts(flags, 0), ["Point (7 0)"])

    def test_identifymissingpointsonlineintersections_expressao(self):
        """A expressão das linhas 2 deixa só a vertical de tipo 2 na conta."""
        horizontal, verticais = self.linhasEmCruz()
        pontos = camada("Point", [])
        flags = self.rodar(
            "identifymissingpointsonlineintersections",
            {
                "INPUT_LINES_1": horizontal,
                "INPUT_LINES_2": verticais,
                "EXPRESSION_LINES_2": '"tipo" = 2',
                "INPUT_INTERSECTION": pontos,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(wkts(flags, 0), ["Point (7 0)"])

    def test_identifymissinglineintersectionsonpoints(self):
        """Ponto que não está num cruzamento das linhas vira flag."""
        horizontal, verticais = self.linhasEmCruz()
        pontos = camada("Point", ["Point (3 0)", "Point (5 0)"])
        flags = self.rodar(
            "identifymissinglineintersectionsonpoints",
            {
                "INPUT_LINES_1": horizontal,
                "INPUT_LINES_2": verticais,
                "INPUT_INTERSECTION": pontos,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(wkts(flags, 0), ["Point (5 0)"])

    def linhaEPoligono(self):
        """Linha de 0 a 30 atravessa o quadrado de 10 a 20: dentro, 10 a 20."""
        linhas = camada("LineString", ["LineString (0 5, 30 5)"], nome="linhas")
        poligonos = camada(
            "Polygon",
            ["Polygon ((10 0, 20 0, 20 10, 10 10, 10 0))"],
            ["tipo:integer"],
            [[1]],
            nome="poligonos",
        )
        return linhas, poligonos

    def test_identifymissinglinesonpolygonlineintersections(self):
        """O trecho da linha dentro do polígono sem linha de interseção vira flag."""
        linhas, poligonos = self.linhaEPoligono()
        intersecao = camada("LineString", ["LineString (10 5, 15 5)"])
        flags = self.rodar(
            "identifymissinglinesonpolygonlineintersections",
            {
                "INPUT_LINES": linhas,
                "INPUT_POLYGONS": poligonos,
                "INPUT_INTERSECTION": intersecao,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)
        self.assertMesmaGeometria(
            next(flags.getFeatures()).geometry(), "LineString (15 5, 20 5)"
        )

    def test_identifymissingpolygonlineintersectionsonlines(self):
        """A linha de interseção fora do trecho linha x polígono vira flag."""
        linhas, poligonos = self.linhaEPoligono()
        intersecao = camada(
            "LineString", ["LineString (10 5, 20 5)", "LineString (40 5, 50 5)"]
        )
        flags = self.rodar(
            "identifymissingpolygonlineintersectionsonlines",
            {
                "INPUT_LINES": linhas,
                "INPUT_POLYGONS": poligonos,
                "INPUT_INTERSECTION": intersecao,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)
        self.assertMesmaGeometria(
            next(flags.getFeatures()).geometry(), "LineString (40 5, 50 5)"
        )

    def test_identifymissinglinesonpolygonlineintersections_expressao(self):
        """
        Cada expressão filtra a própria camada: a dos polígonos ('"tipo" = 1')
        não se aplica à camada de interseção, que não tem o campo tipo.
        """
        linhas, poligonos = self.linhaEPoligono()
        intersecao = camada(
            "LineString",
            ["LineString (10 5, 15 5)", "LineString (15 5, 20 5)"],
            ["classe:integer"],
            [[1], [2]],
        )
        flags = self.rodar(
            "identifymissinglinesonpolygonlineintersections",
            {
                "INPUT_LINES": linhas,
                "INPUT_POLYGONS": poligonos,
                "EXPRESSION_POLYGONS": '"tipo" = 1',
                "INPUT_INTERSECTION": intersecao,
                "EXPRESSION_INTERSECTION": '"classe" = 1',
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)
        self.assertMesmaGeometria(
            next(flags.getFeatures()).geometry(), "LineString (15 5, 20 5)"
        )

    # ------------------------------------------------------------ camadas

    def destinoGeopackage(self):
        """Camada multilinha de GeoPackage (com chave primária fid)."""
        pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, pasta, True)
        memoria = camada(
            "MultiLineString",
            ["MultiLineString ((5 5, 6 6))"],
            ["nome:string"],
            [["antiga"]],
        )
        caminho = os.path.join(pasta, "destino.gpkg")
        opcoes = QgsVectorFileWriter.SaveVectorOptions()
        opcoes.driverName = "GPKG"
        opcoes.layerName = "destino"
        erro = QgsVectorFileWriter.writeAsVectorFormatV3(
            memoria, caminho, QgsCoordinateTransformContext(), opcoes
        )
        self.assertEqual(erro[0], QgsVectorFileWriter.WriterError.NoError)
        destino = QgsVectorLayer(caminho + "|layername=destino", "destino", "ogr")
        self.assertTrue(destino.isValid())
        return destino

    def origemAppend(self):
        return camada(
            "LineString",
            ["LineString (0 0, 1 0)", "LineString (0 1, 1 1)", None],
            ["nome:string", "extra:integer"],
            [["a", 1], ["b", 2], ["nula", 3]],
        )

    def test_appendfeaturestolayer(self):
        """
        Copia as feições para a camada de destino (no buffer de edição),
        convertendo para multi quando o destino é multi, casando atributos
        pelo nome, sem copiar a chave primária e pulando geometria nula.
        """
        origem = self.origemAppend()
        destino = self.destinoGeopackage()
        self.rodar(
            "appendfeaturestolayeralgorithm",
            {"LAYER_WITH_FEATURES_TO_APPEND": origem, "DESTINATION_LAYER": destino},
        )
        obtido = sorted(
            (f["nome"], f.geometry().asWkt(0)) for f in destino.getFeatures()
        )
        self.assertEqual(
            obtido,
            [
                ("a", "MultiLineString ((0 0, 1 0))"),
                ("antiga", "MultiLineString ((5 5, 6 6))"),
                ("b", "MultiLineString ((0 1, 1 1))"),
            ],
        )
        destino.rollBack()

    def test_appendfeaturestolayer_destino_sem_chave(self):
        """
        Destino sem chave primária (memória, shapefile) também recebe.
        """
        destino = camada("MultiLineString", [], ["nome:string"])
        self.rodar(
            "appendfeaturestolayeralgorithm",
            {
                "LAYER_WITH_FEATURES_TO_APPEND": self.origemAppend(),
                "DESTINATION_LAYER": destino,
            },
        )
        self.assertEqual(sorted(f["nome"] for f in destino.getFeatures()), ["a", "b"])

    def test_appendfeaturestolayer_tipo_diferente(self):
        origem = camada("Point", ["Point (0 0)"])
        destino = camada("LineString", [])
        with self.assertRaises(Exception):
            self.rodar(
                "appendfeaturestolayeralgorithm",
                {"LAYER_WITH_FEATURES_TO_APPEND": origem, "DESTINATION_LAYER": destino},
            )
        self.assertEqual(destino.featureCount(), 0)

    def test_setremoveduplicatenodeproperty(self):
        a = camada("LineString", [], nome="a")
        b = camada("Polygon", [], nome="b")
        self.assertFalse(a.geometryOptions().removeDuplicateNodes())
        saida = self.rodar(
            "setremoveduplicatenodepropertyonlayers", {"INPUT_LAYERS": [a, b]}
        )
        self.assertTrue(a.geometryOptions().removeDuplicateNodes())
        self.assertTrue(b.geometryOptions().removeDuplicateNodes())
        self.assertEqual(sorted(saida["OUTPUT"]), sorted([a.id(), b.id()]))


if __name__ == "__main__":
    unittest.main()
