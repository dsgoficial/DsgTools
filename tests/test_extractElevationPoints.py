# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2026-07-16
        git sha              : $Format:%H$
        copyright            : (C) 2026 by Philipe Borba - Cartographic Engineer @ Brazilian Army
        email                : borba.philipe@eb.mil.br
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

import math
import os
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict

import numpy as np
from osgeo import gdal
from qgis.PyQt.QtCore import QVariant
from qgis.core import (
    QgsFeature,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsVectorLayer,
)

from DsgTools.core.GeometricTools.affine import Affine
from DsgTools.core.GeometricTools.rasterHandler import (
    createFeatureWithPixelValueFromPixelCoordinates,
    createMaxPointFeatFromRasterLayer,
    createMaxPointFeatListFromRasterLayer,
    createMinPointFeatFromRasterLayer,
    findNearbyNonMultiplePixel,
    maskContourIntervalMultiples,
    readAsNumpy,
    elevationDecimals,
    elevationValue,
    isContourIntervalMultiple,
    roundElevations,
)
from DsgTools.core.DSGToolsProcessingAlgs.Algs.GeometricAlgs.extractElevationPoints import (
    ExtractElevationPoints,
)

INTERVAL = 10


NODATA = -9999

# o mesmo mapa que o algoritmo monta no processAlgorithm
DEFAULT_ATTR_MAP = {
    "cota_mais_alta": 2,
    "cota_comprovada": 2,
    "ancora_horizontal": 1,
    "ancora_vertical": 1,
    "suprimir_simbologia": 2,
    "visivel": 1,
}


def cotaFields():
    fields = QgsFields()
    fields.append(QgsField("cota", QVariant.Int))
    return fields


def edgvFields():
    """Os sete campos que o algoritmo escreve no sink."""
    fields = QgsFields()
    fields.append(QgsField("cota", QVariant.Int))
    for name in DEFAULT_ATTR_MAP:
        fields.append(QgsField(name, QVariant.Int))
    return fields


def writeRaster(path, array, nodata=None):
    """Grava um GeoTIFF de uma banda, com o nodata declarado na banda."""
    rows, cols = array.shape
    ds = gdal.GetDriverByName("GTiff").Create(path, cols, rows, 1, gdal.GDT_Float32)
    ds.SetGeoTransform((0.0, 1.0, 0.0, float(rows), 0.0, -1.0))
    band = ds.GetRasterBand(1)
    if nodata is not None:
        band.SetNoDataValue(float(nodata))
    band.WriteArray(array)
    band.FlushCache()
    ds = None
    return path


def identityTransform():
    return Affine(1.0, 0.0, 0.0, 0.0, -1.0, 0.0)


class FindNearbyNonMultiplePixelTestCase(unittest.TestCase):
    """
    Um ponto cotado nunca pode ter o valor de uma curva de nível, então um pixel
    que caia num múltiplo da equidistância é deslocado para o vizinho não múltiplo
    mais próximo. Quando não existe vizinho utilizável, a resposta correta é "não
    há ponto a gerar aqui", e não o múltiplo original.
    """

    def test_pixel_que_nao_e_multiplo_fica_onde_esta(self):
        npRaster = np.full((11, 11), 104.0)
        self.assertEqual(findNearbyNonMultiplePixel((5, 5), npRaster, INTERVAL), (5, 5))

    def test_desloca_para_vizinho_nao_multiplo(self):
        npRaster = np.full((11, 11), 100.0)
        npRaster[5, 6] = 104.0
        coords = findNearbyNonMultiplePixel((5, 5), npRaster, INTERVAL)
        self.assertEqual(coords, (5, 6))
        self.assertNotEqual(int(npRaster[coords]) % INTERVAL, 0)

    def test_plato_plano_em_cota_redonda_nao_gera_ponto(self):
        """
        Regressão: devolvia o próprio pixel múltiplo, gerando a cota proibida.
        """
        npRaster = np.full((11, 11), 100.0)
        self.assertIsNone(findNearbyNonMultiplePixel((5, 5), npRaster, INTERVAL))

    def test_nao_multiplo_fora_do_raio_de_busca_nao_gera_ponto(self):
        npRaster = np.full((31, 31), 100.0)
        npRaster[0, 0] = 105.0
        self.assertIsNone(findNearbyNonMultiplePixel((15, 15), npRaster, INTERVAL))

    def test_intervalo_zero_desliga_a_regra(self):
        npRaster = np.full((11, 11), 100.0)
        self.assertEqual(findNearbyNonMultiplePixel((5, 5), npRaster, 0), (5, 5))


class CreateFeatureWithPixelValueTestCase(unittest.TestCase):
    def test_feicao_descartada_quando_nao_ha_pixel_valido(self):
        npRaster = np.full((11, 11), 100.0)
        feat = createFeatureWithPixelValueFromPixelCoordinates(
            (5, 5),
            "cota",
            cotaFields(),
            npRaster,
            identityTransform(),
            contourHeightInterval=INTERVAL,
        )
        self.assertIsNone(feat)

    def test_feicao_criada_no_vizinho_valido(self):
        npRaster = np.full((11, 11), 100.0)
        npRaster[5, 6] = 104.0
        feat = createFeatureWithPixelValueFromPixelCoordinates(
            (5, 5),
            "cota",
            cotaFields(),
            npRaster,
            identityTransform(),
            contourHeightInterval=INTERVAL,
        )
        self.assertIsNotNone(feat)
        self.assertEqual(feat["cota"], 104)


class MaskContourIntervalMultiplesTestCase(unittest.TestCase):
    def test_multiplos_viram_nan(self):
        npRaster = np.array([[100.0, 103.0], [107.0, 110.0]])
        out = maskContourIntervalMultiples(npRaster, INTERVAL)
        self.assertTrue(np.isnan(out[0, 0]))
        self.assertTrue(np.isnan(out[1, 1]))
        self.assertEqual(out[0, 1], 103.0)
        self.assertEqual(out[1, 0], 107.0)

    def test_intervalo_zero_devolve_intacto(self):
        npRaster = np.array([[100.0, 110.0]])
        out = maskContourIntervalMultiples(npRaster, 0)
        self.assertTrue(np.array_equal(out, npRaster))


class DropContourIntervalMultiplesTestCase(unittest.TestCase):
    """
    Rede final antes da única escrita no sink: mesmo que uma proteção a montante
    deixe passar (a máscara desiste quando todo pixel é múltiplo), a saída não pode
    conter cota múltipla da equidistância.
    """

    def setUp(self):
        self.alg = ExtractElevationPoints()
        self.fields = cotaFields()

    def featList(self, cotas):
        out = []
        for cota in cotas:
            feat = QgsFeature(self.fields)
            feat["cota"] = cota
            out.append(feat)
        return out

    def test_descarta_multiplos_e_mantem_o_resto(self):
        kept = self.alg.dropContourIntervalMultiples(
            self.featList([100, 105, 110, 97, 120]), INTERVAL
        )
        self.assertEqual([f["cota"] for f in kept], [105, 97])

    def test_nada_a_descartar(self):
        kept = self.alg.dropContourIntervalMultiples(
            self.featList([101, 105, 109]), INTERVAL
        )
        self.assertEqual([f["cota"] for f in kept], [101, 105, 109])

    def test_todos_multiplos_resulta_em_lista_vazia(self):
        kept = self.alg.dropContourIntervalMultiples(
            self.featList([100, 110, 120]), INTERVAL
        )
        self.assertEqual(kept, [])

    def test_intervalo_zero_nao_descarta(self):
        kept = self.alg.dropContourIntervalMultiples(self.featList([100, 110]), 0)
        self.assertEqual([f["cota"] for f in kept], [100, 110])

    def test_cota_nula_nao_quebra(self):
        kept = self.alg.dropContourIntervalMultiples(
            self.featList([None, 105]), INTERVAL
        )
        self.assertEqual([f["cota"] for f in kept], [None, 105])


class RasterNodataTestCase(unittest.TestCase):
    """
    O algoritmo recorta o MDE com `nodata=-9999`, e o candidato menor que a célula
    do MDE devolve um recorte sem pixel válido. O sentinela entrava como altitude:
    no máximo só quando a janela inteira era vazia, mas no mínimo sempre que
    houvesse UM pixel sem dado, porque -9999 ganha de qualquer cota real.
    """

    def setUp(self):
        self.tmpDir = tempfile.mkdtemp(prefix="dsgtools_nodata_")
        self.fields = edgvFields()

    def tearDown(self):
        shutil.rmtree(self.tmpDir, ignore_errors=True)

    def raster(self, name, array, nodata=NODATA):
        return writeRaster(
            os.path.join(self.tmpDir, name), np.array(array, dtype=float), nodata
        )

    def test_nodata_declarado_na_banda_vira_nan(self):
        path = self.raster("misto.tif", [[10.0, NODATA], [12.0, 11.0]])
        _ds, npRaster = readAsNumpy(path)
        self.assertEqual(int(np.isnan(npRaster).sum()), 1)
        self.assertEqual(float(np.nanmax(npRaster)), 12.0)
        self.assertEqual(float(np.nanmin(npRaster)), 10.0)

    def test_dtype_inteiro_pedido_pelo_chamador_e_respeitado(self):
        """
        O reclassifyGroupsOfPixels pede int16 e faz aritmética de classe: NaN não
        cabe em inteiro, então ali nada é mascarado.
        """
        path = self.raster("classes.tif", [[1.0, NODATA], [2.0, 3.0]])
        _ds, npRaster = readAsNumpy(path, dtype=np.int16)
        self.assertEqual(npRaster.dtype, np.int16)
        self.assertEqual(int(npRaster.min()), NODATA)

    def test_janela_sem_pixel_valido_nao_gera_ponto(self):
        """Regressão: devolvia uma feição com cota -9999."""
        path = self.raster("vazio.tif", [[NODATA, NODATA], [NODATA, NODATA]])
        self.assertIsNone(
            createMaxPointFeatFromRasterLayer(
                inputRaster=path, fields=self.fields, fieldName="cota"
            )
        )
        self.assertIsNone(
            createMinPointFeatFromRasterLayer(
                inputRaster=path, fields=self.fields, fieldName="cota"
            )
        )
        self.assertEqual(
            createMaxPointFeatListFromRasterLayer(
                inputRaster=path, fields=self.fields, fieldName="cota"
            ),
            [],
        )

    def test_o_minimo_ignora_o_nodata_e_pega_a_cota_real(self):
        """
        Regressão: bastava UM pixel sem dado na janela para o mínimo (o caso da
        depressão) sair -9999.
        """
        path = self.raster("com_buraco.tif", [[10.0, NODATA], [12.0, 11.0]])
        feat = createMinPointFeatFromRasterLayer(
            inputRaster=path, fields=self.fields, fieldName="cota"
        )
        self.assertIsNotNone(feat)
        self.assertEqual(feat["cota"], 10)

    def test_o_maximo_ignora_o_nodata(self):
        path = self.raster("com_buraco2.tif", [[10.0, NODATA], [12.0, 11.0]])
        feat = createMaxPointFeatFromRasterLayer(
            inputRaster=path, fields=self.fields, fieldName="cota"
        )
        self.assertIsNotNone(feat)
        self.assertEqual(feat["cota"], 12)

    def test_lista_de_maximos_carimba_os_atributos_padrao(self):
        """
        É o mecanismo do defeito da área plana: sem o defaultAtributeMap, os seis
        atributos saem NULL, e foi assim que 24 pontos foram parar na carta.
        """
        path = self.raster("plana.tif", [[10.0, 11.0], [12.0, 11.0]])
        semMapa = createMaxPointFeatListFromRasterLayer(
            inputRaster=path, fields=self.fields, fieldName="cota"
        )
        self.assertTrue(semMapa)
        for attr in DEFAULT_ATTR_MAP:
            self.assertFalse(
                bool(semMapa[0][attr]), f"{attr} deveria vir vazio sem o mapa"
            )
        comMapa = createMaxPointFeatListFromRasterLayer(
            inputRaster=path,
            fields=self.fields,
            fieldName="cota",
            defaultAtributeMap=dict(DEFAULT_ATTR_MAP),
        )
        self.assertTrue(comMapa)
        for attr, value in DEFAULT_ATTR_MAP.items():
            self.assertEqual(comMapa[0][attr], value)


class DropNodataElevationsTestCase(unittest.TestCase):
    """
    Rede final antes da única escrita no sink: nenhuma cota pode sair valendo o
    sentinela de sem-dado do recorte.
    """

    def setUp(self):
        self.alg = ExtractElevationPoints()
        self.fields = cotaFields()

    def featList(self, cotas):
        out = []
        for cota in cotas:
            feat = QgsFeature(self.fields)
            feat["cota"] = cota
            out.append(feat)
        return out

    def test_descarta_o_sentinela_e_mantem_o_resto(self):
        kept = self.alg.dropNodataElevations(self.featList([105, NODATA, 97]))
        self.assertEqual([f["cota"] for f in kept], [105, 97])

    def test_nada_a_descartar(self):
        kept = self.alg.dropNodataElevations(self.featList([105, 97]))
        self.assertEqual([f["cota"] for f in kept], [105, 97])

    def test_cota_nula_nao_quebra(self):
        kept = self.alg.dropNodataElevations(self.featList([None, 105]))
        self.assertEqual([f["cota"] for f in kept], [None, 105])

    def test_cota_negativa_legitima_nao_e_descartada(self):
        """Depressão abaixo do nível do mar existe; só o sentinela sai."""
        kept = self.alg.dropNodataElevations(self.featList([-3, NODATA]))
        self.assertEqual([f["cota"] for f in kept], [-3])


class DropPointsOutsideBoundaryTestCase(unittest.TestCase):
    """
    As grades são montadas sobre o extent() da moldura em lon/lat, e a moldura é
    retângulo em UTM, não em lon/lat: as células de canto sobram para fora.
    """

    def setUp(self):
        self.alg = ExtractElevationPoints()
        self.fields = cotaFields()
        self.boundary = QgsGeometry.fromWkt("Polygon ((0 0, 10 0, 10 10, 0 10, 0 0))")

    def pointFeat(self, x, y):
        feat = QgsFeature(self.fields)
        feat["cota"] = 100
        feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
        return feat

    def test_ponto_fora_da_moldura_e_descartado(self):
        kept = self.alg.dropPointsOutsideBoundary(
            [self.pointFeat(5, 5), self.pointFeat(11, 5), self.pointFeat(-0.5, 5)],
            self.boundary,
        )
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].geometry().asPoint(), QgsPointXY(5, 5))

    def test_ponto_na_borda_fica(self):
        kept = self.alg.dropPointsOutsideBoundary(
            [self.pointFeat(10, 5)], self.boundary
        )
        self.assertEqual(len(kept), 1)

    def test_moldura_vazia_nao_descarta_nada(self):
        kept = self.alg.dropPointsOutsideBoundary(
            [self.pointFeat(100, 100)], QgsGeometry()
        )
        self.assertEqual(len(kept), 1)

    def test_extent_nao_serve_de_criterio(self):
        """
        O ponto está DENTRO do extent do polígono e FORA do polígono. É o caso do
        canto da moldura reprojetada, e o filtro por extent o aprovaria.
        """
        boundary = QgsGeometry.fromWkt("Polygon ((0 0, 10 0, 10 10, 0 0))")
        pointInsideExtent = self.pointFeat(1, 9)
        self.assertTrue(boundary.boundingBox().contains(QgsPointXY(1, 9)))
        kept = self.alg.dropPointsOutsideBoundary([pointInsideExtent], boundary)
        self.assertEqual(kept, [])


class DeterminismTestCase(unittest.TestCase):
    """
    A mesma entrada tem que dar SEMPRE a mesma saída.

    O corte por célula do teto de densidade é um `islice`, que fica com o que vier
    primeiro, e a lista que ele percorre vinha de um `set` de QgsFeature. A ordem
    de um set desses é a ordem de identidade do objeto, que muda a cada processo:
    três execuções da mesma carta deram 59, 59 e 61 pontos, com só 39 comuns às
    três. A ordem passa a sair do VALOR (cota decrescente, depois posição).
    """

    CRS = "EPSG:31981"

    def setUp(self):
        self.alg = ExtractElevationPoints()

    def pointLayer(self, pontos):
        lyr = QgsVectorLayer(f"Point?crs={self.CRS}", "candidatos", "memory")
        provider = lyr.dataProvider()
        provider.addAttributes(edgvFields().toList())
        lyr.updateFields()
        feats = []
        for x, y, cota in pontos:
            feat = QgsFeature(lyr.fields())
            feat["cota"] = cota
            feat["cota_mais_alta"] = 2
            feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
            feats.append(feat)
        provider.addFeatures(feats)
        lyr.updateExtents()
        return lyr

    def gridLayer(self, wkts):
        lyr = QgsVectorLayer(f"Polygon?crs={self.CRS}", "grade", "memory")
        feats = []
        for wkt in wkts:
            feat = QgsFeature()
            feat.setGeometry(QgsGeometry.fromWkt(wkt))
            feats.append(feat)
        lyr.dataProvider().addFeatures(feats)
        lyr.updateExtents()
        return lyr

    def runFilter(self, pontos, wkts, teto):
        saida = self.alg.filterPointsAgainstGrid(
            pointLyr=self.pointLayer(pontos),
            gridLyr=self.gridLayer(wkts),
            gridDict=defaultdict(int),
            maxPointsPerGridUnit=teto,
            feedback=None,
        )
        return [
            (
                f["cota"],
                round(f.geometry().asPoint().x(), 6),
                round(f.geometry().asPoint().y(), 6),
            )
            for f in saida
        ]

    UMA_CELULA = ["Polygon ((0 0, 100 0, 100 100, 0 100, 0 0))"]
    CINCO_PONTOS = [
        (10.0, 10.0, 101),
        (20.0, 20.0, 105),
        (30.0, 30.0, 103),
        (40.0, 40.0, 107),
        (50.0, 50.0, 99),
    ]

    def test_a_chave_ordena_por_cota_decrescente_e_posicao(self):
        lyr = self.pointLayer(self.CINCO_PONTOS)
        ordenados = self.alg.sortFeaturesStably(lyr.getFeatures())
        self.assertEqual([f["cota"] for f in ordenados], [107, 105, 103, 101, 99])

    def test_a_mesma_entrada_da_a_mesma_saida(self):
        primeira = self.runFilter(self.CINCO_PONTOS, self.UMA_CELULA, 3)
        segunda = self.runFilter(self.CINCO_PONTOS, self.UMA_CELULA, 3)
        self.assertEqual(primeira, segunda)

    def test_entrada_embaralhada_da_a_mesma_saida(self):
        """
        Reprova o código anterior: o `islice` ficava com os TRÊS PRIMEIROS da ordem
        de inserção, então inverter a entrada trocava os pontos escolhidos.
        """
        direta = self.runFilter(self.CINCO_PONTOS, self.UMA_CELULA, 3)
        invertida = self.runFilter(
            list(reversed(self.CINCO_PONTOS)), self.UMA_CELULA, 3
        )
        embaralhada = self.runFilter(
            [self.CINCO_PONTOS[i] for i in (2, 4, 0, 3, 1)], self.UMA_CELULA, 3
        )
        self.assertEqual(direta, invertida)
        self.assertEqual(direta, embaralhada)

    def test_o_teto_fica_com_as_maiores_cotas(self):
        """A ordem é defensável na carta: sob teto, sobrevive a cota mais alta."""
        saida = self.runFilter(self.CINCO_PONTOS, self.UMA_CELULA, 3)
        self.assertEqual([cota for cota, _x, _y in saida], [107, 105, 103])

    def test_ponto_na_divisa_de_duas_celulas_sai_uma_vez(self):
        """
        Duas células vizinhas colhem o mesmo ponto da divisa, em objetos
        diferentes, então o `set` de antes não os unia.
        """
        celulas = [
            "Polygon ((0 0, 50 0, 50 100, 0 100, 0 0))",
            "Polygon ((50 0, 100 0, 100 100, 50 100, 50 0))",
        ]
        saida = self.runFilter([(50.0, 10.0, 101)], celulas, 5)
        self.assertEqual(saida, [(101, 50.0, 10.0)])


class ScaleTableTestCase(unittest.TestCase):
    """
    As réguas por escala saem de uma lista única de denominadores, e o enum SCALE
    é gravado pelo ÍNDICE em modelo .model3, em chamada de linha de comando e no
    fluxo do SAP. Daí as duas metades deste caso:

    1. os índices 0 a 3 têm que continuar valendo EXATAMENTE o que valiam, então
       os valores antigos entram aqui como literais, e não como a fórmula (que
       acompanharia em silêncio uma troca do multiplicador);
    2. os índices 4 a 6, as escalas grandes apensadas, seguem a fórmula linear no
       denominador.
    """

    LEGACY_LABELS = ["1:25.000", "1:50.000", "1:100.000", "1:250.000"]
    NEW_LABELS = ["1:2.000", "1:5.000", "1:10.000"]

    # valores literais lidos do código anterior às escalas grandes
    LEGACY_VALUES = {
        "distances": [500.0, 1000.0, 2000.0, 5000.0],
        "minContourLenghts": [200.0, 400.0, 800.0, 2000.0],
        "gridSpacingDict": [5000, 10000, 20000, 40000],
        "contourBufferLengths": [1.6e-4, 3.2e-4, 6.4e-4, 1.6e-3],
        "planeGridSpacingDict": [500.0, 1000.0, 2000.0, 5000.0],
    }

    NEW_DENOMINATORS = [2_000, 5_000, 10_000]
    # metros no terreno por unidade de denominador (o que a carta impressa mede)
    FACTORS = {
        "distances": 20e-3,
        "minContourLenghts": 8e-3,
        "gridSpacingDict": 0.2,
        "contourBufferLengths": 6.4e-9,
        "planeGridSpacingDict": 20e-3,
    }

    def setUp(self):
        self.alg = ExtractElevationPoints()
        self.alg.initAlgorithm()

    def assertClose(self, got, expected, msg):
        self.assertTrue(
            math.isclose(got, expected, rel_tol=1e-12),
            f"{msg}: esperado {expected}, veio {got}",
        )

    def test_sete_escalas_com_as_grandes_no_fim(self):
        self.assertEqual(self.alg.scales, self.LEGACY_LABELS + self.NEW_LABELS)

    def test_indices_antigos_mantem_os_valores_antigos(self):
        """
        Reprova qualquer intercalação por ordem de grandeza: se 1:2.000 entrasse
        no índice 0, todo dicionário mudaria de sentido aqui.
        """
        for name, values in self.LEGACY_VALUES.items():
            table = getattr(self.alg, name)
            for index, expected in enumerate(values):
                self.assertClose(table[index], expected, f"{name}[{index}]")

    def test_escalas_novas_sao_lineares_no_denominador(self):
        for name, factor in self.FACTORS.items():
            table = getattr(self.alg, name)
            for offset, denominator in enumerate(self.NEW_DENOMINATORS):
                index = len(self.LEGACY_LABELS) + offset
                self.assertClose(table[index], factor * denominator, f"{name}[{index}]")

    def test_toda_regua_cobre_as_sete_escalas(self):
        """Régua com quatro entradas estouraria em KeyError na escala nova."""
        for name in self.FACTORS:
            self.assertEqual(
                sorted(getattr(self.alg, name)), list(range(len(self.alg.scales)))
            )

    def test_cada_regua_sai_do_seu_proprio_dicionario(self):
        """
        Regressão: a grade de áreas planas era alimentada pelo `gridSpacingDict`,
        de modo que o `planeGridSpacingDict` era calculado e nunca usado. Em
        1:25.000 a grade de áreas planas rodava com 5.000 m em vez de 500 m, e em
        1:5.000 com 1.000 m em vez de 100 m: célula grande demais quase nunca fica
        disjunta das curvas, então o critério de área plana rendia quase nada.
        """
        for index in range(len(self.alg.scales)):
            self.alg.setScaleDependentParameters(index)
            self.assertEqual(self.alg.bufferDist, self.alg.distances[index])
            self.assertEqual(
                self.alg.minContourLength, self.alg.minContourLenghts[index]
            )
            self.assertEqual(self.alg.gridSpacing, self.alg.gridSpacingDict[index])
            self.assertEqual(
                self.alg.planeGridSpacing, self.alg.planeGridSpacingDict[index]
            )
            self.assertEqual(
                self.alg.contourBufferLength, self.alg.contourBufferLengths[index]
            )
        # as duas grades são réguas diferentes, e confundi-las é o defeito acima
        self.alg.setScaleDependentParameters(0)
        self.assertEqual(self.alg.gridSpacing, 5000)
        self.assertEqual(self.alg.planeGridSpacing, 500)

    def test_o_espacamento_de_1_250000_nao_segue_a_formula(self):
        """
        Exceção deliberada e a única: a produção fixou 40 km em 1:250.000, e não os
        50 km de 0,2 vez o denominador. Se alguém "consertar" a fórmula, a saída de
        uma escala em uso muda, e este caso reprova.
        """
        self.assertEqual(self.alg.gridSpacingDict[3], 40_000)
        self.assertNotEqual(self.alg.gridSpacingDict[3], 0.2 * 250_000)


class CotaDecimalTestCase(unittest.TestCase):
    """
    Com equidistância abaixo de 2 m (a curva de 1 m da carta 1:2.000) toda cota
    inteira é múltipla da equidistância, e o algoritmo descartava todos os
    candidatos: a folha 1:2.000 do Beira-Rio saiu com zero ponto cotado. A cota
    passa a ter uma casa decimal nesse caso, e só a cota exatamente igual à de
    uma curva é descartada. Com 2 m ou mais nada muda.
    """

    def setUp(self):
        self.tmpDir = tempfile.mkdtemp(prefix="dsgtools_cota_decimal_")
        self.fields = cotaFields()

    def tearDown(self):
        shutil.rmtree(self.tmpDir, ignore_errors=True)

    def test_casas_decimais_pela_equidistancia(self):
        self.assertEqual(elevationDecimals(None), 0)
        self.assertEqual(elevationDecimals(10), 0)
        self.assertEqual(elevationDecimals(2), 0)
        self.assertEqual(elevationDecimals(1), 1)
        self.assertEqual(elevationDecimals(0.5), 1)
        self.assertEqual(elevationDecimals(0), 0)

    def test_arredondamento_inteiro_com_intervalo_largo_e_decimal_com_1_m(self):
        arr = np.array([[23.44, 23.46], [np.nan, 22.96]])
        largo = roundElevations(arr, 10)
        self.assertEqual(largo[0, 0], 23.0)
        self.assertTrue(np.isnan(largo[1, 0]))
        fino = roundElevations(arr, 1)
        self.assertAlmostEqual(fino[0, 0], 23.4)
        self.assertAlmostEqual(fino[0, 1], 23.5)
        self.assertAlmostEqual(fino[1, 1], 23.0)
        self.assertTrue(np.isnan(fino[1, 0]))

    def test_multiplo_com_1_m_e_so_a_cota_redonda(self):
        self.assertTrue(isContourIntervalMultiple(23.0, 1))
        self.assertFalse(isContourIntervalMultiple(23.4, 1))
        self.assertTrue(isContourIntervalMultiple(20, 10))
        self.assertFalse(isContourIntervalMultiple(23, 10))

    def test_mascara_com_1_m_poupa_a_cota_decimal(self):
        out = maskContourIntervalMultiples(np.array([[23.0, 23.4], [24.0, 24.7]]), 1)
        self.assertTrue(np.isnan(out[0, 0]))
        self.assertTrue(np.isnan(out[1, 0]))
        self.assertAlmostEqual(out[0, 1], 23.4)
        self.assertAlmostEqual(out[1, 1], 24.7)

    def test_vizinho_decimal_substitui_a_cota_redonda(self):
        npRaster = np.array(
            [[23.0, 23.0, 23.0], [23.0, 23.0, 23.4], [23.0, 23.0, 23.0]]
        )
        self.assertEqual(findNearbyNonMultiplePixel((1, 1), npRaster, 1), (1, 2))

    def test_valor_gravado_inteiro_ou_com_uma_casa(self):
        self.assertEqual(elevationValue(23.0), 23)
        self.assertIsInstance(elevationValue(23.0), int)
        self.assertEqual(elevationValue(23.4), 23.4)

    def test_descarte_final_com_1_m_mantem_a_cota_decimal(self):
        fields = QgsFields()
        fields.append(QgsField("cota", QVariant.Double))
        feats = []
        for cota in (23.0, 23.4, 24.0, 24.7):
            feat = QgsFeature(fields)
            feat["cota"] = cota
            feats.append(feat)
        kept = ExtractElevationPoints().dropContourIntervalMultiples(feats, 1)
        self.assertEqual([f["cota"] for f in kept], [23.4, 24.7])

    def test_maximo_do_raster_sai_com_uma_casa_a_1_m(self):
        """Pior caso real: o topo em 23,4 m sumia, porque 23 é múltiplo de 1."""
        path = writeRaster(
            os.path.join(self.tmpDir, "topo.tif"),
            np.array([[21.2, 22.1], [23.4, 22.8]], dtype=float),
        )
        fields = QgsFields()
        fields.append(QgsField("cota", QVariant.Double))
        feat = createMaxPointFeatFromRasterLayer(
            inputRaster=path, fields=fields, fieldName="cota", contourHeightInterval=1
        )
        self.assertIsNotNone(feat)
        self.assertAlmostEqual(feat["cota"], 23.4)

    def test_intervalo_largo_segue_inteiro(self):
        path = writeRaster(
            os.path.join(self.tmpDir, "topo10.tif"),
            np.array([[21.2, 22.1], [23.4, 22.8]], dtype=float),
        )
        feat = createMaxPointFeatFromRasterLayer(
            inputRaster=path,
            fields=self.fields,
            fieldName="cota",
            contourHeightInterval=10,
        )
        self.assertEqual(feat["cota"], 23)


def run_all(filterString=None):
    """Default function that is called by the runner if nothing else is specified"""
    filterString = "test_" if filterString is None else filterString
    loader = unittest.TestLoader()
    loader.testMethodPrefix = filterString
    suite = unittest.TestSuite()
    for testCase in (
        FindNearbyNonMultiplePixelTestCase,
        CreateFeatureWithPixelValueTestCase,
        MaskContourIntervalMultiplesTestCase,
        DropContourIntervalMultiplesTestCase,
        RasterNodataTestCase,
        DropNodataElevationsTestCase,
        DropPointsOutsideBoundaryTestCase,
        DeterminismTestCase,
        ScaleTableTestCase,
        CotaDecimalTestCase,
    ):
        suite.addTests(loader.loadTestsFromTestCase(testCase))
    unittest.TextTestRunner(verbosity=3, stream=sys.stdout).run(suite)
