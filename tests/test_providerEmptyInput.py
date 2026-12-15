# -*- coding: utf-8 -*-
"""
Todo algoritmo do provider dsgtools roda com camadas vazias sem exceção Python.

Os parâmetros são montados a partir da declaração de cada algoritmo: camada
vetorial vazia do tipo pedido, raster 2x2, saída em memória ou em pasta
temporária, e o valor padrão ou um valor neutro para o resto. Com isso o
processAlgorithm roda de verdade em quase todos os algoritmos, não só a
declaração. Terminar bem ou recusar com QgsProcessingException (uma mensagem
para o usuário) é aceito; um traceback de Python não é.

Ficam de fora os algoritmos cujo parâmetro obrigatório não dá para inventar
(arquivo, conexão, tipos próprios) e os listados em FORA, com o motivo.
"""
import os
import shutil
import tempfile
import unittest

from osgeo import gdal
from qgis.core import (
    QgsApplication,
    QgsProcessing,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsProcessingParameterDefinition,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterMapLayer,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterVectorDestination,
    QgsProcessingParameterVectorLayer,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.testing import start_app

start_app()

import processing  # noqa: E402
from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import (  # noqa: E402
    DSGToolsProcessingAlgorithmProvider,
)

SRC = "EPSG:31982"

FORA = {
    # usam o iface (canvas, barra de mensagens), que não existe fora da interface
    "grouplayers": "iface",
    "identifysmallholes": "iface",
    "remove_empty_layers": "iface",
    "selectfeaturesoncurrentcanvas": "iface",
    "unicodefilter": "iface",
}

TIPO_GEOMETRIA = {
    QgsProcessing.SourceType.TypeVectorPoint: "Point",
    QgsProcessing.SourceType.TypeVectorLine: "LineString",
    QgsProcessing.SourceType.TypeVectorPolygon: "Polygon",
}


class TestProviderEmptyInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registro = QgsApplication.processingRegistry()
        cls.provider = registro.providerById("dsgtools")
        cls.criado_aqui = cls.provider is None
        if cls.criado_aqui:
            cls.provider = DSGToolsProcessingAlgorithmProvider()
            registro.addProvider(cls.provider)
        cls.pasta = tempfile.mkdtemp()
        cls.caminhoRaster = os.path.join(cls.pasta, "raster.tif")
        ds = gdal.GetDriverByName("GTiff").Create(
            cls.caminhoRaster, 2, 2, 1, gdal.GDT_Float32
        )
        ds.SetGeoTransform((0, 1, 0, 2, 0, -1))
        ds.SetProjection(SRC)
        ds.GetRasterBand(1).WriteArray(__import__("numpy").array([[1, 2], [3, 4]]))
        ds = None

    @classmethod
    def tearDownClass(cls):
        QgsProject.instance().removeAllMapLayers()
        shutil.rmtree(cls.pasta, ignore_errors=True)
        if cls.criado_aqui:
            QgsApplication.processingRegistry().removeProvider(cls.provider)

    def camadaVazia(self, tipos):
        geometria = next(
            (TIPO_GEOMETRIA[t] for t in tipos if t in TIPO_GEOMETRIA), "Point"
        )
        camada = QgsVectorLayer(
            "%s?crs=%s&field=id:integer&field=nome:string" % (geometria, SRC),
            "vazia_%s" % geometria,
            "memory",
        )
        QgsProject.instance().addMapLayer(camada)
        return camada

    def raster(self):
        camada = QgsRasterLayer(self.caminhoRaster, "raster")
        QgsProject.instance().addMapLayer(camada)
        return camada

    def parametros(self, alg):
        """Os parâmetros com entrada vazia, ou None se algum não dá para montar."""
        opcional = QgsProcessingParameterDefinition.Flag.FlagOptional
        valores = {}
        for d in alg.parameterDefinitions():
            ehOpcional = bool(d.flags() & opcional)
            if isinstance(
                d,
                (
                    QgsProcessingParameterFeatureSource,
                    QgsProcessingParameterVectorLayer,
                ),
            ):
                valores[d.name()] = self.camadaVazia(d.dataTypes())
            elif isinstance(d, QgsProcessingParameterMultipleLayers):
                if d.layerType() in (
                    QgsProcessing.SourceType.TypeRaster,
                    QgsProcessing.SourceType.TypeFile,
                ):
                    if not ehOpcional:
                        return None
                    valores[d.name()] = []
                else:
                    valores[d.name()] = [self.camadaVazia([d.layerType()])]
            elif isinstance(
                d,
                (
                    QgsProcessingParameterFeatureSink,
                    QgsProcessingParameterVectorDestination,
                ),
            ):
                valores[d.name()] = "memory:"
            elif isinstance(
                d,
                (
                    QgsProcessingParameterRasterDestination,
                    QgsProcessingParameterFileDestination,
                ),
            ):
                extensao = d.defaultFileExtension()
                valores[d.name()] = os.path.join(
                    self.pasta,
                    "%s_%s%s"
                    % (alg.name(), d.name(), "." + extensao if extensao else ""),
                )
            elif isinstance(d, QgsProcessingParameterFolderDestination):
                valores[d.name()] = self.pasta
            elif isinstance(d, QgsProcessingParameterRasterLayer):
                valores[d.name()] = self.raster()
            elif isinstance(d, QgsProcessingParameterMapLayer):
                valores[d.name()] = self.camadaVazia([])
            elif d.defaultValue() is not None:
                valores[d.name()] = d.defaultValue()
            elif d.type() == "boolean":
                valores[d.name()] = False
            elif d.type() in ("number", "distance"):
                valores[d.name()] = max(d.minimum(), 1)
            elif d.type() == "field":
                valores[d.name()] = "id"
            elif d.type() == "string":
                valores[d.name()] = ""
            elif d.type() == "crs":
                valores[d.name()] = SRC
            elif d.type() == "extent":
                valores[d.name()] = "0,1,0,1 [%s]" % SRC
            elif not ehOpcional:
                return None
        return valores

    def test_entrada_vazia_sem_excecao_python(self):
        rodados = 0
        for alg in sorted(self.provider.algorithms(), key=lambda a: a.name()):
            if alg.name() in FORA:
                continue
            valores = self.parametros(alg)
            if valores is None:
                continue
            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            if not alg.checkParameterValues(valores, context)[0]:
                continue
            feedback = QgsProcessingFeedback()
            rodados += 1
            with self.subTest(alg.name()):
                try:
                    processing.run(
                        alg.id(), valores, context=context, feedback=feedback
                    )
                except Exception as e:  # noqa: BLE001
                    # a exceção Python do algoritmo chega com o traceback no
                    # texto; a recusa com QgsProcessingException, só com a mensagem
                    self.assertNotIn("Traceback (most recent call last)", str(e))
            QgsProject.instance().removeAllMapLayers()
        # garante que a montagem automática segue cobrindo o grosso do provider
        self.assertGreater(rodados, 120)


if __name__ == "__main__":
    unittest.main()
