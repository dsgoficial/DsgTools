# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2023-05-23
        git sha              : $Format:%H$
        copyright            : (C) 2023 by Philipe Borba - Cartographic Engineer @ Brazilian Army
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

import os
import shutil
import sys
import tempfile
import unittest

import numpy as np
from osgeo import gdal
from qgis.core import (
    QgsFeature,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsPoint,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant
from qgis.testing import start_app

from DsgTools.core.GeometricTools import rasterHandler
from DsgTools.core.GeometricTools.affine import Affine

start_app()

# raster 2x2 com origem em (0, 0) e pixel de 1 m; linha 0 = [1, 2], linha 1 = [3, 4]
GEOTRANSFORM = (0, 1, 0, 0, 0, -1)
VALUES = np.array([[1, 2], [3, 4]])


class TestRasterHandler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tempDir = tempfile.mkdtemp()
        cls.rasterPath = os.path.join(cls.tempDir, "raster.tif")
        ds = gdal.GetDriverByName("GTiff").Create(
            cls.rasterPath, 2, 2, 1, gdal.GDT_Int16
        )
        ds.SetGeoTransform(GEOTRANSFORM)
        ds.GetRasterBand(1).WriteArray(VALUES)
        ds = None
        cls.rasterLayer = QgsRasterLayer(cls.rasterPath, "raster")
        assert cls.rasterLayer.isValid()

    @classmethod
    def tearDownClass(cls):
        cls.rasterLayer = None
        shutil.rmtree(cls.tempDir, ignore_errors=True)

    def setUp(self):
        self.fieldName = "value"
        self.fields = QgsFields()
        self.fields.append(QgsField(self.fieldName, QVariant.Double))
        # readAsNumpy devolve o array transposto: npRaster[coluna, linha]
        self.npRaster = VALUES.transpose()
        self.transform = Affine.from_gdal(*GEOTRANSFORM)

    def expectedFeature(self, x, y, value):
        feat = QgsFeature(self.fields)
        feat.setGeometry(QgsGeometry(QgsPoint(x, y)))
        feat[self.fieldName] = value
        return feat

    def test_readAsNumpy(self):
        for inputRaster in (self.rasterLayer, self.rasterPath):
            ds, npArray = rasterHandler.readAsNumpy(inputRaster)
            self.assertEqual(ds.GetGeoTransform(), GEOTRANSFORM)
            self.assertTrue(np.array_equal(npArray, self.npRaster))

    def test_getCoordinateTransform(self):
        ds = gdal.Open(self.rasterPath)
        transform = rasterHandler.getCoordinateTransform(ds)
        self.assertEqual(transform, self.transform)

    def test_getMaxCoordinatesFromNpArray(self):
        maxCoords = rasterHandler.getMaxCoordinatesFromNpArray(VALUES)
        self.assertTrue(np.array_equal(maxCoords, np.array([[1, 1]])))

    def test_getMinCoordinatesFromNpArray(self):
        minCoords = rasterHandler.getMinCoordinatesFromNpArray(VALUES)
        self.assertTrue(np.array_equal(minCoords, np.array([[0, 0]])))

    def test_createFeatureWithPixelValueFromPixelCoordinates(self):
        feat = rasterHandler.createFeatureWithPixelValueFromPixelCoordinates(
            (1, 0), self.fieldName, self.fields, self.npRaster, self.transform
        )
        self.assertEqual(feat, self.expectedFeature(1, 0, 2))

    def test_createFeatureWithPixelValueOutsideRasterIsNone(self):
        feat = rasterHandler.createFeatureWithPixelValueFromPixelCoordinates(
            (5, 5), self.fieldName, self.fields, self.npRaster, self.transform
        )
        self.assertIsNone(feat)

    def test_createFeatureListWithPixelValuesFromPixelCoordinatesArray(self):
        featList = (
            rasterHandler.createFeatureListWithPixelValuesFromPixelCoordinatesArray(
                np.array([[0, 0], [1, 1], [5, 5]]),
                self.fieldName,
                self.fields,
                self.npRaster,
                self.transform,
            )
        )
        # a coordenada fora do raster é descartada
        self.assertEqual(
            featList,
            [self.expectedFeature(0, 0, 1), self.expectedFeature(1, -1, 4)],
        )

    def test_createFeatureWithPixelValueFromTerrainCoordinates(self):
        # (1.5, -0.5) cai no pixel da coluna 1, linha 0
        feat = rasterHandler.createFeatureWithPixelValueFromTerrainCoordinates(
            (1.5, -0.5), self.fieldName, self.fields, self.npRaster, self.transform
        )
        self.assertEqual(feat, self.expectedFeature(1.5, -0.5, 2))

    def test_buildNumpyNodataMask(self):
        vectorLayer = QgsVectorLayer("Polygon", "mask", "memory")
        feat = QgsFeature()
        # cobre só a coluna da esquerda do raster
        feat.setGeometry(QgsGeometry.fromWkt("POLYGON ((0 0, 1 0, 1 -2, 0 -2, 0 0))"))
        vectorLayer.dataProvider().addFeatures([feat])
        npRaster = rasterHandler.buildNumpyNodataMask(self.rasterLayer, vectorLayer)
        self.assertEqual(npRaster.shape, (2, 2))
        self.assertTrue(np.isnan(npRaster[:, 0]).all())
        self.assertFalse(np.isnan(npRaster[:, 1]).any())

    def test_buildNumpyNodataMaskWithoutFeatures(self):
        vectorLayer = QgsVectorLayer("Polygon", "mask", "memory")
        npRaster = rasterHandler.buildNumpyNodataMask(self.rasterLayer, vectorLayer)
        self.assertEqual(npRaster.shape, (2, 2))
        self.assertFalse(np.isnan(npRaster.astype(float)).any())


def run_all():
    """Default function that is called by the runner if nothing else is specified"""
    suite = unittest.TestSuite()
    suite.addTests(unittest.makeSuite(TestRasterHandler, "test"))
    unittest.TextTestRunner(verbosity=3, stream=sys.stdout).run(suite)
