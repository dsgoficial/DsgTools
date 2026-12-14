# -*- coding: utf-8 -*-
"""
SAP 3.0 (obra de 03 DEZ 2026): algoritmos de correção que editam camadas do
projeto têm de preservar a identidade das feições (no provedor versionado
`dsgversioning` a chave é o `dsg_id`, e apagar e reinserir quebra a linhagem)
e gravar pelo buffer de edição, com desfazer, sem escrita direta no provedor.

1. reclassifyAdjacentPolygons, `_writeBackToSingleLayer`: atualiza as
   feições existentes (geometria e classe) e só insere ou apaga o que nasce
   ou some, num único comando de edição. Como reprova o código antigo: ele
   apagava TODAS as feições e inseria o resultado, então o buffer tem a
   feição C (inalterada) entre as apagadas, tem feições adicionadas para A e
   C, e a fid de A some; as asserções de fid preservada, de nenhuma exclusão
   de C e de uma única adição falham. Em `test_unchanged_result_writes_nothing`
   o código antigo abre a edição e substitui tudo mesmo sem mudança, e a
   asserção de camada fora de edição falha.

2. updateRunwayAltitude, `updateLyrs`: grava a altitude no buffer da camada,
   um comando desfazível, sem commit. Como reprova o código antigo: ele
   gravava direto no provedor (`dataProvider().changeAttributeValues`), então
   o provedor já tem as altitudes antes de qualquer commit, a camada não está
   em edição e a pilha de desfazer está vazia.

Rodar (python do QGIS, sem tela):
    QT_QPA_PLATFORM=offscreen python-qgis tests/run_local.py tests.test_sap3CorrectionAlgs
"""
import os
import shutil
import tempfile
import unittest

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsProcessingFeedback,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.testing import start_app

start_app()

from DsgTools.core.DSGToolsProcessingAlgs.algRunner import AlgRunner
from DsgTools.core.DSGToolsProcessingAlgs.Algs.GeneralizationAlgs.reclassifyAdjacentPolygonsAlgorithm import (
    ReclassifyAdjacentPolygonsAlgorithm,
)
from DsgTools.core.DSGToolsProcessingAlgs.Algs.OtherAlgs.updateRunwayAltitudeAlgorithm import (
    UpdateRunwayAltitudeAlgorithm,
)


def square(x0, x1):
    return QgsGeometry.fromWkt(
        f"POLYGON(({x0} 0, {x1} 0, {x1} 10, {x0} 10, {x0} 0))"
    )


class ReclassifyWriteBackTest(unittest.TestCase):
    def setUp(self):
        self.layer = QgsVectorLayer(
            "Polygon?crs=EPSG:31982&field=dsg_id:string&field=classe:integer"
            "&field=nome:string",
            "cb_veg_a",
            "memory",
        )
        feats = []
        for dsgId, (x0, x1), classe in (
            ("a", (0, 10), 601),
            ("b", (10, 20), 901),
            ("c", (20, 30), 601),
        ):
            feat = QgsFeature(self.layer.fields())
            feat.setGeometry(square(x0, x1))
            feat["dsg_id"] = dsgId
            feat["classe"] = classe
            feat["nome"] = "nome " + dsgId
            feats.append(feat)
        self.layer.dataProvider().addFeatures(feats)
        self.fidOf = {f["dsg_id"]: f.id() for f in self.layer.getFeatures()}
        QgsProject.instance().addMapLayer(self.layer)

    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()

    def results(self):
        cache = QgsVectorLayer(
            "Polygon?crs=EPSG:31982&field=classe:integer", "cache", "memory"
        )
        out = []
        # A absorbs B (B was too small); C changes class; D is a new polygon.
        for geom, classe in (
            (square(0, 20), 601),
            (square(20, 30), 901),
            (square(40, 50), 601),
        ):
            feat = QgsFeature(cache.fields())
            feat.setGeometry(geom)
            feat["classe"] = classe
            out.append(feat)
        return out

    def test_write_back_updates_instead_of_replacing(self):
        alg = ReclassifyAdjacentPolygonsAlgorithm()
        alg._writeBackToSingleLayer(
            self.layer, self.results(), "classe", "vegetation", QgsProcessingFeedback()
        )
        buffer = self.layer.editBuffer()
        self.assertIsNotNone(buffer)
        fidA, fidB, fidC = self.fidOf["a"], self.fidOf["b"], self.fidOf["c"]
        # identities kept: A and C survive with their fids (and dsg_id)
        self.assertEqual(set(buffer.deletedFeatureIds()), {fidB})
        self.assertEqual(len(buffer.addedFeatures()), 1)
        current = {f.id(): f for f in self.layer.getFeatures()}
        self.assertIn(fidA, current)
        self.assertIn(fidC, current)
        self.assertEqual(current[fidA]["dsg_id"], "a")
        self.assertEqual(current[fidC]["dsg_id"], "c")
        self.assertEqual(current[fidA]["nome"], "nome a")
        # A took the merged geometry; C kept its geometry and changed class
        self.assertTrue(current[fidA].geometry().isGeosEqual(square(0, 20)))
        self.assertIn(fidA, buffer.changedGeometries())
        self.assertNotIn(fidC, buffer.changedGeometries())
        self.assertEqual(current[fidC]["classe"], 901)
        self.assertEqual(current[fidA]["classe"], 601)
        # one edit command for the whole write-back
        self.assertEqual(self.layer.undoStack().count(), 1)
        # nothing written to the provider (no commit requested)
        self.assertEqual(self.layer.dataProvider().featureCount(), 3)

    def test_unchanged_result_writes_nothing(self):
        cache = QgsVectorLayer(
            "Polygon?crs=EPSG:31982&field=classe:integer", "cache", "memory"
        )
        same = []
        for f in self.layer.getFeatures():
            feat = QgsFeature(cache.fields())
            feat.setGeometry(f.geometry())
            feat["classe"] = f["classe"]
            same.append(feat)
        alg = ReclassifyAdjacentPolygonsAlgorithm()
        alg._writeBackToSingleLayer(
            self.layer, same, "classe", "vegetation", QgsProcessingFeedback()
        )
        # no edit session opened, nothing to save (no empty versioned write)
        self.assertFalse(self.layer.isEditable())
        self.assertFalse(self.layer.isModified())


class UpdateRunwayAltitudeBufferTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dsgtools_runway_")
        path = os.path.join(self.tmp, "mde.asc")
        with open(path, "w", encoding="ascii") as f:
            f.write(
                "ncols 3\nnrows 1\nxllcorner 0\nyllcorner 0\ncellsize 10\n"
                "NODATA_value -9999\n100.5 200.25 300\n"
            )
        self.raster = QgsRasterLayer(path, "mde", "gdal")
        self.assertTrue(self.raster.isValid())
        # the .asc has no CRS: same as the vector layer, so no transform
        self.raster.setCrs(QgsCoordinateReferenceSystem("EPSG:31982"))
        self.layer = QgsVectorLayer(
            "Point?crs=EPSG:31982&field=altitude:double", "infra_pista_pouso_p", "memory"
        )
        feats = []
        for x in (5, 15, 25):
            feat = QgsFeature(self.layer.fields())
            feat.setGeometry(QgsGeometry.fromWkt(f"POINT({x} 5)"))
            feats.append(feat)
        self.layer.dataProvider().addFeatures(feats)
        QgsProject.instance().addMapLayer(self.layer)

    def tearDown(self):
        QgsProject.instance().removeAllMapLayers()
        self.raster = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def providerAltitudes(self):
        return sorted(
            (f.geometry().asPoint().x(), f["altitude"])
            for f in self.layer.dataProvider().getFeatures()
        )

    def test_altitude_goes_to_edit_buffer_with_undo(self):
        before = self.providerAltitudes()
        alg = UpdateRunwayAltitudeAlgorithm()
        alg.algRunner = AlgRunner()  # the old code used it inside updateLyrs
        alg.updateLyrs(
            [self.layer], "altitude", self.raster, -1, None, QgsProcessingFeedback()
        )
        # provider untouched until the operator saves
        self.assertEqual(self.providerAltitudes(), before)
        self.assertTrue(self.layer.isEditable())
        self.assertTrue(self.layer.isModified())
        self.assertEqual(self.layer.undoStack().count(), 1)
        buffered = sorted(
            (f.geometry().asPoint().x(), f["altitude"]) for f in self.layer.getFeatures()
        )
        self.assertEqual([v for _, v in buffered], [100.5, 200.25, 300.0])
        # undo restores the former values
        self.layer.undoStack().undo()
        self.assertFalse(self.layer.isModified())
        self.layer.undoStack().redo()
        self.assertTrue(self.layer.commitChanges())
        self.assertEqual(
            [v for _, v in self.providerAltitudes()], [100.5, 200.25, 300.0]
        )


if __name__ == "__main__":
    unittest.main()
