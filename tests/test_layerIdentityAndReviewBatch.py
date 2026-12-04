# -*- coding: utf-8 -*-
"""
SAP 3.0 (obra de 03 DEZ 2026): camadas versionadas (`dsgversioning`) e de
GeoPackage de campo (`ogr`) nas ferramentas do DSGTools.

1. `DsgTools.core.Utils.layerIdentity`: reconhecimento de schema e tabela de
   uma camada PostGIS, versionada (endereço do `make_uri` do SAP Operador e o
   endereço antigo urlencoded) e ogr (propriedade `sap_versionamento/campo`,
   `layername` da fonte, nome da camada), e o filtro espacial na linguagem de
   cada provedor. Como reprova o código antigo: o módulo não existe
   (ImportError, todos os testes da classe falham), e os pontos de chamada
   descartavam a camada versionada por `dataProvider().name() != 'postgres'`
   (filterTools, spatialFilter, assignFormatRules, assignBoundingBoxFilter).

2. ReviewToolbar (D15): nos provedores versionados as marcas de quadrícula
   ficam no buffer de edição e são salvas UMA vez (botão "salvar revisão",
   desligar a barra, fechar a janela do QGIS), em vez de um commit (um POST,
   uma geração do clone) por clique. Como reprova o código antigo: duas
   marcas produzem dois commits (afterCommitChanges dispara duas vezes) e o
   reset produz um commit, então as asserções de zero commit antes do
   salvamento falham; `savePendingMarks` também não existe. O teste
   `test_other_providers_commit_each_mark` é guarda de regressão do
   comportamento PostGIS/ogr (um commit por clique) e passa também no código
   antigo.

O provedor `dsgversioning` real não é registrado aqui (ele mora no SAP
Operador): a identidade usa uma camada fictícia com o endereço no formato do
`make_uri`, e a barra de revisão usa uma camada memory tratada como
versionada pela troca de `BUFFERED_MARK_PROVIDERS`.

Rodar (python do QGIS, sem tela):
    QT_QPA_PLATFORM=offscreen python-qgis tests/run_local.py tests.test_layerIdentityAndReviewBatch
"""
import json
import os
import shutil
import tempfile
import unittest

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsDataSourceUri,
    QgsExpression,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas, QgsMessageBar
from qgis.PyQt.QtCore import QCoreApplication, QSettings
from qgis.PyQt.QtGui import QCloseEvent
from qgis.PyQt.QtWidgets import QMainWindow, QMessageBox
from qgis.testing import start_app

start_app()

try:
    from DsgTools.core.Utils import layerIdentity
except ImportError:  # código anterior à obra
    layerIdentity = None

from DsgTools.gui.ProductionTools.Toolbars.ReviewTools import reviewToolbar

SQUARES = [
    "POLYGON((0 0, 10 0, 10 10, 0 10, 0 0))",
    "POLYGON((10 0, 20 0, 20 10, 10 10, 10 0))",
    "POLYGON((20 0, 30 0, 30 10, 20 10, 20 0))",
]


def memoryGrid(visited=False):
    layer = QgsVectorLayer(
        "Polygon?crs=EPSG:31982&field=rank:integer&field=visited:boolean"
        "&field=data_atualizacao:datetime",
        "aux_grid_revisao_a",
        "memory",
    )
    feats = []
    for rank, wkt in enumerate(SQUARES):
        feat = QgsFeature(layer.fields())
        feat.setGeometry(QgsGeometry.fromWkt(wkt))
        feat["rank"] = rank
        feat["visited"] = visited
        feats.append(feat)
    layer.dataProvider().addFeatures(feats)
    return layer


class _Uri:
    def __init__(self, text):
        self._uri = QgsDataSourceUri(text)

    def __call__(self):
        return self._uri


class FakeProvider:
    def __init__(self, uriText):
        self.uri = _Uri(uriText)


class FakeLayer:
    """Duck-typed layer: provider key, source, name and custom properties."""

    def __init__(self, provider, source, name="camada", crs="EPSG:31982"):
        self._provider = provider
        self._source = source
        self._name = name
        self._props = {}
        self._crs = QgsCoordinateReferenceSystem(crs)
        self._dp = FakeProvider(source)

    def providerType(self):
        return self._provider

    def source(self):
        return self._source

    def name(self):
        return self._name

    def customProperty(self, key, default=None):
        return self._props.get(key, default)

    def setCustomProperty(self, key, value):
        self._props[key] = value

    def dataProvider(self):
        return self._dp

    def crs(self):
        return self._crs


def versioningSource(schema, table, repo="7", subset=""):
    """Same construction as make_uri of the SAP Operador provider."""
    uri = QgsDataSourceUri()
    uri.setDataSource(schema, table, "", subset)
    uri.setParam("service", "http://servico.invalido/api/versionamento/servico")
    uri.setParam("repo", repo)
    uri.setParam("dataset", table)
    return uri.uri(False).strip()


class LayerIdentityTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(
            layerIdentity, "DsgTools.core.Utils.layerIdentity ausente (código antigo)"
        )
        self.tmp = tempfile.mkdtemp(prefix="dsgtools_identity_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def gpkg(self, tableName="f_abc123"):
        source = memoryGrid()
        path = os.path.join(self.tmp, f"campo_{tableName}.gpkg")
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = tableName
        error = QgsVectorFileWriter.writeAsVectorFormatV3(
            source, path, QgsProject.instance().transformContext(), options
        )
        self.assertEqual(error[0], QgsVectorFileWriter.WriterError.NoError, error)
        layer = QgsVectorLayer(f"{path}|layername={tableName}", "Vegetação", "ogr")
        self.assertTrue(layer.isValid())
        return layer

    def test_versioned_layer_make_uri_form(self):
        layer = FakeLayer("dsgversioning", versioningSource("edgv", "aux_grid_revisao_a"))
        self.assertEqual(
            layerIdentity.layerSchemaTable(layer), ("edgv", "aux_grid_revisao_a")
        )
        self.assertEqual(
            layerIdentity.layerQualifiedName(layer), "edgv.aux_grid_revisao_a"
        )
        self.assertTrue(layerIdentity.hasSchemaTable(layer))
        self.assertEqual(layerIdentity.layerSourceName(layer), "versionamento 7")
        # The service address never becomes the source name.
        self.assertNotIn("servico.invalido", layerIdentity.layerSourceName(layer))

    def test_versioned_layer_legacy_urlencoded_form(self):
        layer = FakeLayer(
            "dsgversioning",
            "service=http%3A%2F%2Fservico.invalido&repo=7&dataset=cb_veg_a",
        )
        self.assertEqual(layerIdentity.layerSchemaTable(layer), (None, "cb_veg_a"))
        self.assertEqual(layerIdentity.layerQualifiedName(layer), "cb_veg_a")

    def test_postgres_layer(self):
        layer = FakeLayer(
            "postgres", "dbname='bd' table=\"edgv\".\"cb_veg_a\" (geom)"
        )
        self.assertEqual(layerIdentity.layerSchemaTable(layer), ("edgv", "cb_veg_a"))
        subset = layerIdentity.postgisSubset(
            layer, QgsGeometry.fromWkt(SQUARES[0])
        )
        self.assertIn("SRID=31982", subset)
        self.assertIn("ST_INTERSECTS(geom,", subset)

    def test_ogr_layer_field_package_and_fallbacks(self):
        layer = self.gpkg()
        # layername of the source wins over the (display) layer name
        self.assertEqual(layerIdentity.layerSchemaTable(layer), (None, "f_abc123"))
        layer.setCustomProperty(
            layerIdentity.FIELD_PACKAGE_PROPERTY,
            json.dumps({"schema": "edgv", "nome": "cb_veg_a"}),
        )
        self.assertEqual(layerIdentity.layerSchemaTable(layer), ("edgv", "cb_veg_a"))
        self.assertEqual(layerIdentity.layerQualifiedName(layer), "edgv.cb_veg_a")

    def test_other_providers_have_no_table(self):
        layer = memoryGrid()
        self.assertEqual(layerIdentity.layerSchemaTable(layer), (None, None))
        self.assertFalse(layerIdentity.hasSchemaTable(layer))
        self.assertEqual(layerIdentity.filterableLayers([layer]), [])

    def test_filterable_layers_take_ogr_and_honour_blacklist(self):
        kept = self.gpkg("f_abc123")
        blocked = self.gpkg("aux_moldura_a")
        memory = memoryGrid()
        self.assertEqual(
            layerIdentity.filterableLayers([kept, blocked, memory], ["aux_moldura_a"]),
            [kept],
        )

    def test_expression_subset_filters_like_the_versioned_provider(self):
        # The dsgversioning provider evaluates its subset as a QGIS
        # expression; the memory provider does the same, so it measures it.
        layer = memoryGrid()
        selector = QgsGeometry.fromWkt("POLYGON((5 2, 15 2, 15 8, 5 8, 5 2))")
        subset = layerIdentity.expressionSubset(selector)
        self.assertFalse(QgsExpression(subset).hasParserError(), subset)
        self.assertTrue(layer.setSubsetString(subset))
        self.assertEqual(layer.featureCount(), 2)
        # Touching only along an edge: kept by intersects, dropped by the
        # interior predicate of "filter by selected geometries".
        touching = QgsGeometry.fromWkt("POLYGON((20 0, 25 0, 25 10, 20 10, 20 0))")
        self.assertTrue(
            layer.setSubsetString(
                layerIdentity.expressionSubset(
                    touching, layerIdentity.INTERIOR_INTERSECTS
                )
            )
        )
        self.assertEqual(layer.featureCount(), 1)
        self.assertTrue(
            layer.setSubsetString(layerIdentity.expressionSubset(touching))
        )
        self.assertEqual(layer.featureCount(), 2)

    def test_spatial_subset_versioned_is_expression_in_layer_crs(self):
        layer = FakeLayer(
            "dsgversioning", versioningSource("edgv", "cb_veg_a"), crs="EPSG:31982"
        )
        geographic = QgsGeometry.fromWkt(
            "POLYGON((-51 -30, -50.99 -30, -50.99 -29.99, -51 -29.99, -51 -30))"
        )
        subset = layerIdentity.spatialFilterSubset(
            layer, geographic, QgsCoordinateReferenceSystem("EPSG:4326")
        )
        self.assertTrue(subset.startswith("intersects($geometry, geom_from_wkt("))
        self.assertFalse(QgsExpression(subset).hasParserError(), subset)
        # transformed to UTM: eastings in the hundreds of thousands
        self.assertNotIn("-51", subset)

    def test_ogr_subset_is_id_list_over_unfiltered_layer(self):
        layer = self.gpkg()
        selector = QgsGeometry.fromWkt("POLYGON((5 2, 15 2, 15 8, 5 8, 5 2))")
        self.assertTrue(layer.setSubsetString('"rank" = 2'))
        subset = layerIdentity.spatialFilterSubset(
            layer, selector, QgsCoordinateReferenceSystem("EPSG:31982")
        )
        self.assertIn(" IN (", subset)
        self.assertTrue(layer.setSubsetString(subset))
        self.assertEqual(layer.featureCount(), 2)
        nothing = QgsGeometry.fromWkt("POLYGON((100 100, 110 100, 110 110, 100 100))")
        self.assertTrue(
            layer.setSubsetString(
                layerIdentity.spatialFilterSubset(layer, nothing, layer.crs())
            )
        )
        self.assertEqual(layer.featureCount(), 0)


class FakeIface:
    def __init__(self):
        self.canvas = QgsMapCanvas()
        self.bar = QgsMessageBar()
        self.window = QMainWindow()

    def mapCanvas(self):
        return self.canvas

    def messageBar(self):
        return self.bar

    def mainWindow(self):
        return self.window

    def registerMainWindowAction(self, *args):
        return True

    def unregisterMainWindowAction(self, *args):
        return True


class _OkBox:
    StandardButton = QMessageBox.StandardButton

    @staticmethod
    def question(*args, **kwargs):
        return QMessageBox.StandardButton.Ok


class ReviewToolbarBatchTest(unittest.TestCase):
    def setUp(self):
        QSettings().setValue("PythonPlugins/DsgTools/Options/valueList", "")
        self.savedProviders = getattr(reviewToolbar, "BUFFERED_MARK_PROVIDERS", None)
        self.savedBox = reviewToolbar.QMessageBox
        self.iface = FakeIface()
        self.toolbar = reviewToolbar.ReviewToolbar(self.iface)
        self.commits = 0

    def tearDown(self):
        try:
            self.toolbar.unload()
        except Exception:
            pass
        reviewToolbar.QMessageBox = self.savedBox
        if self.savedProviders is None:
            if hasattr(reviewToolbar, "BUFFERED_MARK_PROVIDERS"):
                del reviewToolbar.BUFFERED_MARK_PROVIDERS
        else:
            reviewToolbar.BUFFERED_MARK_PROVIDERS = self.savedProviders
        QgsProject.instance().removeAllMapLayers()

    def prepare(self, buffered, visited=False):
        reviewToolbar.BUFFERED_MARK_PROVIDERS = {"memory"} if buffered else set()
        layer = memoryGrid(visited=visited)
        QgsProject.instance().addMapLayer(layer)
        self.toolbar.mMapLayerComboBox.setLayer(layer)
        self.toolbar.visitedFieldComboBox.setLayer(layer)
        self.toolbar.rankFieldComboBox.setLayer(layer)
        self.toolbar.visitedFieldComboBox.setField("visited")
        self.toolbar.rankFieldComboBox.setField("rank")
        self.assertEqual(self.toolbar.visitedFieldComboBox.currentField(), "visited")
        layer.afterCommitChanges.connect(self.countCommit)
        return layer

    def countCommit(self):
        self.commits += 1

    def providerValues(self, layer):
        return {f["rank"]: f["visited"] for f in layer.dataProvider().getFeatures()}

    def test_versioned_marks_stay_in_buffer_and_save_once(self):
        layer = self.prepare(buffered=True)
        feats = sorted(layer.getFeatures(), key=lambda f: f["rank"])
        self.toolbar.setFeaturesAsVisited([feats[0]])
        self.toolbar.setFeaturesAsVisited([feats[1]])
        self.assertEqual(self.commits, 0, "each mark was a commit (one POST each)")
        self.assertTrue(layer.isModified())
        self.assertEqual(self.providerValues(layer), {0: False, 1: False, 2: False})
        self.assertTrue(layer.getFeature(feats[0].id())["visited"])
        self.assertTrue(layer.customProperty(reviewToolbar.PENDING_MARKS_PROPERTY))
        # one undo command per click, undoable locally
        self.assertEqual(layer.undoStack().count(), 2)
        self.assertTrue(self.toolbar.savePendingMarks(quiet=True))
        self.assertEqual(self.commits, 1)
        self.assertEqual(self.providerValues(layer), {0: True, 1: True, 2: False})
        self.assertFalse(layer.isEditable())
        self.assertFalse(layer.customProperty(reviewToolbar.PENDING_MARKS_PROPERTY))

    def test_other_providers_commit_each_mark(self):
        # Regression guard for PostGIS/ogr (passes on the old code too).
        layer = self.prepare(buffered=False)
        feats = sorted(layer.getFeatures(), key=lambda f: f["rank"])
        self.toolbar.setFeaturesAsVisited([feats[0]])
        self.toolbar.setFeaturesAsVisited([feats[1]])
        self.assertEqual(self.commits, 2)
        self.assertEqual(self.providerValues(layer), {0: True, 1: True, 2: False})
        self.assertFalse(layer.isEditable())

    def test_deactivating_the_bar_saves_pending_marks(self):
        layer = self.prepare(buffered=True)
        feat = next(layer.getFeatures())
        self.toolbar.setFeaturesAsVisited([feat])
        self.assertEqual(self.commits, 0)
        self.toolbar.toggleBar(False)
        self.assertEqual(self.commits, 1)
        self.assertFalse(layer.isModified())

    def test_closing_qgis_window_saves_pending_marks(self):
        layer = self.prepare(buffered=True)
        feat = next(layer.getFeatures())
        self.toolbar.setFeaturesAsVisited([feat])
        self.assertEqual(self.commits, 0)
        QCoreApplication.sendEvent(self.iface.mainWindow(), QCloseEvent())
        self.assertEqual(self.commits, 1)
        self.assertFalse(layer.isEditable())

    def test_reset_is_one_buffered_command(self):
        layer = self.prepare(buffered=True, visited=True)
        reviewToolbar.QMessageBox = _OkBox
        self.toolbar.on_resetPushButton_clicked()
        self.assertEqual(self.commits, 0, "reset committed at once")
        self.assertEqual(layer.undoStack().count(), 1)
        self.assertEqual(
            {f["rank"]: f["visited"] for f in layer.getFeatures()},
            {0: False, 1: False, 2: False},
        )
        self.assertTrue(self.toolbar.savePendingMarks(quiet=True))
        self.assertEqual(self.commits, 1)


if __name__ == "__main__":
    unittest.main()
