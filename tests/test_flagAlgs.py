# -*- coding: utf-8 -*-
"""
Algoritmos de identificação (flags) do provider, sobre camadas de memória com
poucas feições: cada teste monta o erro que o algoritmo deve achar, ao lado de
um caso parecido que ele não deve apontar.
"""
import os
import tempfile
import unittest
import uuid

from qgis.core import (
    QgsCoordinateTransformContext,
    QgsGeometry,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

from tests.test_basicGeometryAlgs import AlgTestCase, camada, wkts

U1 = "3f2504e0-4f89-41d3-9a0c-0305e82c3301"
U2 = "9b2f8c1e-6d3a-4b7e-8f21-5a6c7d8e9f00"


def pontos(lyr):
    """Conjunto dos pontos das flags, abrindo multipontos."""
    saida = set()
    for feat in lyr.getFeatures():
        for parte in feat.geometry().constParts():
            saida.add(QgsGeometry(parte.clone()).asWkt(6))
    return saida


class TestFlagAlgs(AlgTestCase):
    # ------------------------------------------------------------ cruzamentos

    def test_identifycrossinglines(self):
        """
        Aponta onde a linha cruza ou recebe outra linha (ou o contorno de um
        polígono) fora das suas pontas; a ponta que toca não é erro.
        """
        entrada = camada(
            "LineString", ["LineString (0 0, 10 0)", "LineString (0 20, 10 20)"]
        )
        linhas = camada(
            "LineString",
            [
                "LineString (5 -5, 5 5)",  # cruza no meio
                "LineString (10 0, 10 10)",  # toca a ponta: não é flag
                "LineString (2 -5, 2 0)",  # chega no meio da linha
            ],
            nome="linhas",
        )
        area = camada(
            "Polygon", ["Polygon ((7 15, 8 15, 8 25, 7 25, 7 15))"], nome="area"
        )
        flags = self.rodar(
            "identifycrossinglines",
            {"INPUT": entrada, "COMPARE_INPUT": [linhas, area], "FLAGS": "memory:"},
        )["FLAGS"]
        self.assertEqual(
            pontos(flags),
            {"Point (5 0)", "Point (2 0)", "Point (7 20)", "Point (8 20)"},
        )

    def test_identifyintertwinedlines(self):
        """Flag quando as linhas se cruzam pelo menos TOLERANCE vezes."""
        entrada = camada(
            "LineString", ["LineString (0 0, 10 0)", "LineString (0 20, 10 20)"]
        )
        outra = camada(
            "LineString",
            [
                "LineString (1 -1, 3 1, 5 -1, 7 1, 9 -1)",  # cruza 4 vezes
                "LineString (5 15, 5 25)",  # cruza 1 vez
            ],
            nome="outra",
        )
        parametros = {"INPUT": entrada, "COMPARE_INPUT": outra, "FLAGS": "memory:"}
        flags = self.rodar("identifyintertwinedlines", dict(parametros, TOLERANCE=2))[
            "FLAGS"
        ]
        self.assertEqual(flags.featureCount(), 1)
        self.assertEqual(
            pontos(flags),
            {"Point (2 0)", "Point (4 0)", "Point (6 0)", "Point (8 0)"},
        )
        flags = self.rodar("identifyintertwinedlines", dict(parametros, TOLERANCE=5))[
            "FLAGS"
        ]
        self.assertEqual(flags.featureCount(), 0)

    # ------------------------------------------------------------------- uuid

    def test_identifyinvaliduuids(self):
        """Aponta uuid inválido (inclusive em maiúsculas) e repetido."""
        pts = camada(
            "Point",
            ["Point (0 0)", "Point (1 1)", "Point (2 2)", "Point (3 3)"],
            ["uuid:string"],
            [[U1], [U1], ["abc"], [U2.upper()]],
            nome="pts",
        )
        linha = camada(
            "LineString",
            ["LineString (0 0, 1 0, 2 0)"],
            ["uuid:string"],
            [[U2]],
            nome="linha",
        )
        flags = self.rodar(
            "identifyinvaliduuidsalgorithm",
            {
                "INPUT_LAYERS": [pts, linha],
                "ATTRIBUTE_NAME": "uuid",
                "CORRECT": False,
                "COMPARE_LAYER": False,
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        self.assertEqual(
            sorted(
                (f.geometry().asWkt(6), f["erro"], f["classe"], f["feature_id"])
                for f in flags.getFeatures()
            ),
            [
                ("Point (1 1)", "duplicate uuid", "pts", 2),
                ("Point (2 2)", "invalid uuid", "pts", 3),
                ("Point (3 3)", "invalid uuid", "pts", 4),
            ],
        )

    def test_identifyinvaliduuids_em_linha(self):
        """
        Erro em camada de linha: a flag fica no vértice do meio. No QGIS 4
        parava com TypeError, porque getFlagGeometry passava 0 no lugar de
        Qgis.GeometryType.Point.
        """
        linha = camada(
            "LineString",
            ["LineString (0 0, 1 0, 2 0)", "LineString (0 5, 1 5, 2 5)"],
            ["uuid:string"],
            [[U2], [U2]],
            nome="linha",
        )
        flags = self.rodar(
            "identifyinvaliduuidsalgorithm",
            {
                "INPUT_LAYERS": [linha],
                "ATTRIBUTE_NAME": "uuid",
                "CORRECT": False,
                "COMPARE_LAYER": False,
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        self.assertEqual(
            [(f.geometry().asWkt(6), f["erro"]) for f in flags.getFeatures()],
            [("Point (1 5)", "duplicate uuid")],
        )

    def test_identifyinvaliduuids_por_camada(self):
        """O mesmo uuid em camadas diferentes só é repetido sem COMPARE_LAYER."""
        a = camada("Point", ["Point (0 0)"], ["uuid:string"], [[U1]], nome="a")
        b = camada("Point", ["Point (1 1)"], ["uuid:string"], [[U1]], nome="b")
        parametros = {
            "INPUT_LAYERS": [a, b],
            "ATTRIBUTE_NAME": "uuid",
            "CORRECT": False,
            "OUTPUT": "memory:",
        }
        saida = self.rodar(
            "identifyinvaliduuidsalgorithm", dict(parametros, COMPARE_LAYER=False)
        )["OUTPUT"]
        self.assertEqual(
            [(f["erro"], f["classe"]) for f in saida.getFeatures()],
            [("duplicate uuid", "b")],
        )
        # sem erro o algoritmo não cria a camada de flags
        saida = self.rodar(
            "identifyinvaliduuidsalgorithm", dict(parametros, COMPARE_LAYER=True)
        )["OUTPUT"]
        self.assertEqual(saida, "")

    def test_identifyinvaliduuids_corrige(self):
        """Com CORRECT troca só os inválidos e repetidos, na edição da camada."""
        pts = camada(
            "Point",
            ["Point (0 0)", "Point (1 1)", "Point (2 2)"],
            ["uuid:string"],
            [[U1], [U1], ["abc"]],
        )
        saida = self.rodar(
            "identifyinvaliduuidsalgorithm",
            {
                "INPUT_LAYERS": [pts],
                "ATTRIBUTE_NAME": "uuid",
                "CORRECT": True,
                "COMPARE_LAYER": False,
                "OUTPUT": "memory:",
            },
        )["OUTPUT"]
        self.assertEqual(saida, "")
        # o algoritmo deixa a camada em edição, sem gravar
        self.assertTrue(pts.isEditable())
        valores = [f["uuid"] for f in pts.getFeatures()]
        self.assertEqual(valores[0], U1)
        self.assertEqual(len(set(valores)), 3)
        for valor in valores:
            self.assertEqual(str(uuid.UUID(valor, version=4)), valor)
        pts.rollBack()

    # ------------------------------------------------------------- undershoot

    def test_identifypolygonundershoots(self):
        """
        Aponta os segmentos do contorno que chegam a menos de TOLERANCE da
        moldura sem tocá-la; quem toca a moldura ou fica longe não é flag.
        """
        moldura = camada(
            "Polygon", ["Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))"], nome="moldura"
        )
        entrada = camada(
            "Polygon",
            [
                "Polygon ((5 2, 9.99995 2, 9.99995 8, 5 8, 5 2))",  # quase toca
                "Polygon ((0 2, 3 2, 3 8, 0 8, 0 2))",  # toca
                "Polygon ((4 4, 6 4, 6 6, 4 6, 4 4))",  # longe
            ],
        )
        flags = self.rodar(
            "identifypolygonundershoots",
            {
                "INPUT": entrada,
                "REFERENCE": moldura,
                "TOLERANCE": 0.0001,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(
            wkts(flags, 5),
            sorted(
                [
                    "LineString (5 2, 9.99995 2)",
                    "LineString (9.99995 2, 9.99995 8)",
                    "LineString (9.99995 8, 5 8)",
                ]
            ),
        )

    # ------------------------------------------------------------- não unidas

    def _linhas_nao_unidas(self):
        return camada(
            "LineString",
            [
                "LineString (0 0, 5 0)",
                "LineString (5 0, 10 0)",  # une com a anterior em (5 0)
                "LineString (10 0, 15 0)",  # atributo diferente
                "LineString (0 5, 5 5)",
                "LineString (5 5, 10 5)",  # une com a anterior em (5 5)
                "LineString (0 10, 5 10)",
                "LineString (5 10, 10 10)",
                "LineString (5 10, 5 15)",  # três linhas no nó: não une
            ],
            ["nome:string"],
            [["a"], ["a"], ["b"], ["a"], ["a"], ["a"], ["a"], ["a"]],
        )

    def _rodar_nao_unidas(self, pontos_filtro=(), linhas_filtro=()):
        return self.rodar(
            "identifyunmergedlineswithsameattributeset",
            {
                "INPUT": self._linhas_nao_unidas(),
                "SELECTED": False,
                "ATTRIBUTE_BLACK_LIST": [],
                "IGNORE_VIRTUAL_FIELDS": True,
                "IGNORE_PK_FIELDS": True,
                "POINT_FILTER_LAYERS": list(pontos_filtro),
                "LINE_FILTER_LAYERS": list(linhas_filtro),
                "FLAGS": "memory:",
            },
        )["FLAGS"]

    def test_identifyunmergedlines(self):
        flags = self._rodar_nao_unidas()
        self.assertEqual(pontos(flags), {"Point (5 0)", "Point (5 5)"})

    def test_identifyunmergedlines_filtro_de_linhas(self):
        """Linha do filtro passando pelo nó justifica a quebra."""
        filtro = camada("LineString", ["LineString (5 3, 5 7)"], nome="filtro")
        flags = self._rodar_nao_unidas(linhas_filtro=[filtro])
        self.assertEqual(pontos(flags), {"Point (5 0)"})

    def test_identifyunmergedlines_filtro_de_pontos(self):
        """
        Ponto do filtro no nó justifica a quebra. O filtro comparava o WKB dos
        pontos com os ids dos nós e nunca casava (a correção 92b782dc tinha
        sido desfeita pelo revert 6a1d9a52).
        """
        filtro = camada("Point", ["Point (5 5)"], nome="filtro")
        flags = self._rodar_nao_unidas(pontos_filtro=[filtro])
        self.assertEqual(pontos(flags), {"Point (5 0)"})

    def test_identifyunmergedpolygons(self):
        """
        Polígonos vizinhos com os mesmos atributos: a flag é a aresta comum,
        a não ser que uma linha do filtro passe por ela.
        """
        entrada = camada(
            "Polygon",
            [
                "Polygon ((0 0, 5 0, 5 5, 0 5, 0 0))",
                "Polygon ((5 0, 10 0, 10 5, 5 5, 5 0))",
                "Polygon ((10 0, 15 0, 15 5, 10 5, 10 0))",  # atributo diferente
                "Polygon ((0 10, 5 10, 5 15, 0 15, 0 10))",
                "Polygon ((5 10, 10 10, 10 15, 5 15, 5 10))",
            ],
            ["nome:string"],
            [["a"], ["a"], ["b"], ["a"], ["a"]],
        )
        filtro = camada("LineString", ["LineString (5 10, 5 15)"], nome="filtro")
        flags = self.rodar(
            "identifyunmergedpolygonswithsameattributesetalgorithm",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "ATTRIBUTE_BLACK_LIST": [],
                "IGNORE_VIRTUAL_FIELDS": True,
                "IGNORE_PK_FIELDS": True,
                "LINE_FILTER_LAYERS": [filtro],
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(wkts(flags), ["LineString (5 0, 5 5)"])

    # ---------------------------------------------------------------- pontas

    def test_identifyuncoveredstartandendpoints(self):
        """
        Ponta solta: não é dividida com outra linha da entrada nem toca as
        linhas do filtro.
        """
        entrada = camada(
            "LineString",
            [
                "LineString (0 0, 5 0)",
                "LineString (5 0, 10 0)",
                "LineString (0 5, 10 5)",
            ],
        )
        filtro = camada("LineString", ["LineString (10 -5, 10 10)"], nome="filtro")
        flags = self.rodar(
            "identifyuncoveredstartandendpointsalgorithm",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "FILTER_EXPRESSION": "",
                "FILTER_LINE_LIST": [filtro],
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(pontos(flags), {"Point (0 0)", "Point (0 5)"})

    def test_identifyunsharedvertexonsharededges(self):
        """Vértice de um polígono no meio da aresta comum do vizinho."""
        areas = camada(
            "Polygon",
            [
                "Polygon ((0 0, 5 0, 5 5, 0 5, 0 0))",
                "Polygon ((5 0, 10 0, 10 5, 5 5, 5 2.5, 5 0))",
            ],
        )
        flags = self.rodar(
            "identifyunsharedvertexonsharededgesalgorithm",
            {
                "INPUT_LINES": [],
                "INPUT_POLYGONS": [areas],
                "SELECTED": False,
                "SEARCH_RADIUS": 0.5,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        # o vértice está em dois segmentos, mas a flag é uma só
        self.assertEqual(wkts(flags), ["Point (5 2.5)"])
        self.assertIn("LineString (5 0, 5 5)", next(flags.getFeatures())[0])

    def test_identifysegmenterrorsbetweenlines(self):
        """
        Linha que não coincide com a de referência ganha flag nos vértices;
        a linha igual à referência não.
        """
        entrada = camada(
            "LineString", ["LineString (0 0, 10 0)", "LineString (0 10, 10 10)"]
        )
        referencia = camada(
            "LineString",
            ["LineString (0 0, 5 0.1, 10 0)", "LineString (0 10, 10 10)"],
            nome="referencia",
        )
        flags = self.rodar(
            "identifysegmenterrorsbetweenlines",
            {
                "INPUT": entrada,
                "REFERENCE_LINE": referencia,
                "SEARCH_RADIUS": 1,
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 1)
        self.assertEqual(pontos(flags), {"Point (0 0)", "Point (10 0)"})
        self.assertIn("id=1 ", next(flags.getFeatures())[0])

    # ---------------------------------------------------------------- ângulos

    def test_identifyzanglesbetweenfeatures(self):
        """Linha em Z (duas voltas agudas seguidas) é flag; ângulos retos não."""
        linhas = camada(
            "LineString",
            [
                "LineString (0 0, 10 0, 1 0.5, 11 1)",
                "LineString (0 10, 10 10, 10 20, 20 20)",
            ],
        )
        saida = self.rodar(
            "identifyzanglesbetweenfeatures",
            {"INPUT": linhas, "ANGLE": 300, "OUTPUT": "memory:"},
        )["OUTPUT"]
        self.assertEqual(wkts(saida), ["LineString (0 0, 10 0, 1 0.5, 11 1)"])

    # ---------------------------------------------- parâmetros por camada

    def test_identifysmallobjectsonlayers(self):
        """Linha mais curta e área menor que a tolerância de cada camada."""
        linhas = camada(
            "LineString",
            ["LineString (0 0, 0.5 0)", "LineString (0 5, 10 5)"],
            nome="linhas",
        )
        areas = camada(
            "Polygon",
            [
                "Polygon ((0 0, 1 0, 1 1, 0 1, 0 0))",
                "Polygon ((0 10, 10 10, 10 20, 0 20, 0 10))",
            ],
            nome="areas",
        )
        # o algoritmo acha as camadas pelo nome no projeto
        QgsProject.instance().addMapLayers([linhas, areas])
        saida = self.rodar(
            "identifysmallobjectsonlayersalgorithm",
            {
                "SMALL_OBJECTS_PARAMETERS": [
                    {"layer": "linhas", "tol": 1},
                    {"layer": "areas", "tol": 2},
                ],
                "LINE_FLAGS": "memory:",
                "POLYGON_FLAGS": "memory:",
            },
        )
        self.assertEqual(wkts(saida["LINE_FLAGS"]), ["LineString (0 0, 0.5 0)"])
        self.assertEqual(
            wkts(saida["POLYGON_FLAGS"]), ["Polygon ((0 0, 1 0, 1 1, 0 1, 0 0))"]
        )

    def test_identifyclosefeatures(self):
        """
        Pontos a menos da distância: a flag liga os dois. Na mesma camada o par
        sai uma vez só, e o ponto não é comparado com ele mesmo.
        """
        pa = camada("Point", ["Point (0 0)", "Point (100 0)"], nome="pa")
        pb = camada("Point", ["Point (0.5 0)", "Point (50 0)"], nome="pb")
        pc = camada(
            "Point", ["Point (0 50)", "Point (0.3 50)", "Point (9 50)"], nome="pc"
        )
        QgsProject.instance().addMapLayers([pa, pb, pc])
        flags = self.rodar(
            "identifyclosefeaturesalgorithm",
            {
                "DISTANCE_BETWEEN_LAYERS": [
                    {"layerA": "pa", "layerB": "pb", "distance": 1},
                    {"layerA": "pc", "layerB": "pc", "distance": 1},
                ],
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(flags.featureCount(), 2)
        self.assertEqual(
            {
                frozenset(
                    QgsGeometry.fromPointXY(p).asWkt(6)
                    for p in f.geometry().asPolyline()
                )
                for f in flags.getFeatures()
            },
            {
                frozenset({"Point (0 0)", "Point (0.5 0)"}),
                frozenset({"Point (0 50)", "Point (0.3 50)"}),
            },
        )

        self.assertIn(
            "Feature from layer pa with id=1 has distance smaller than 1 from "
            "feature from layer pb with id=1",
            {f[0] for f in flags.getFeatures()},
        )

    def test_identifyclosefeatures_chaves_diferentes(self):
        """Cada feição é citada pela chave primária da sua própria camada."""
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.addCleanup(QgsProject.instance().removeAllMapLayers)
        for nome, chave, wkt in [
            ("ga", "id_a", ["Point (0 0)"]),
            ("gb", "id_b", ["Point (50 0)", "Point (0.5 0)"]),
        ]:
            opcoes = QgsVectorFileWriter.SaveVectorOptions()
            opcoes.driverName = "GPKG"
            opcoes.layerName = nome
            opcoes.layerOptions = ["FID=" + chave]
            arquivo = os.path.join(pasta.name, nome + ".gpkg")
            erro = QgsVectorFileWriter.writeAsVectorFormatV3(
                camada("Point", wkt), arquivo, QgsCoordinateTransformContext(), opcoes
            )
            self.assertEqual(erro[0], QgsVectorFileWriter.WriterError.NoError, erro)
            lyr = QgsVectorLayer(arquivo + "|layername=" + nome, nome, "ogr")
            self.assertTrue(lyr.isValid())
            QgsProject.instance().addMapLayer(lyr)
        flags = self.rodar(
            "identifyclosefeaturesalgorithm",
            {
                "DISTANCE_BETWEEN_LAYERS": [
                    {"layerA": "ga", "layerB": "gb", "distance": 1}
                ],
                "FLAGS": "memory:",
            },
        )["FLAGS"]
        self.assertEqual(
            [f[0] for f in flags.getFeatures()],
            [
                "Feature from layer ga with id_a=1 has distance smaller than 1 "
                "from feature from layer gb with id_b=2"
            ],
        )


if __name__ == "__main__":
    unittest.main()
