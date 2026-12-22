# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2019-07-04
        git sha              : $Format:%H$
        copyright            : (C) 2019 by João P. Esperidião - Cartographic Engineer @ Brazilian Army
        email                : esperidiao.joao@eb.mil.br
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

"""
Script designed to test each validation algorithm from DSGTools 4.X.
It is supposed to be run through QGIS with DSGTools installed.
* This is merely a prototype for our unit test suite. *
"""

import os
import sys
import warnings
from osgeo import ogr

import processing
from qgis.utils import iface
from qgis.core import QgsApplication, QgsMapLayer, QgsProcessingUtils
from qgis.core import (
    QgsProject,
    QgsVectorLayer,
    QgsLayerTreeLayer,
    QgsProcessingContext,
    QgsProcessingFeedback,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
)

from qgis.testing import unittest


class CamadasSobDemanda(dict):
    """
    Camadas de um banco (SpatiaLite ou GeoPackage) abertas só quando pedidas.
    O banco de capacitação tem centenas de tabelas, e abrir todas a cada teste
    para usar uma ou duas levava minutos.
    """

    def __init__(self, path):
        super().__init__()
        self.path = path
        ds = ogr.Open(path)
        self.nomes = {ds.GetLayer(i).GetName() for i in range(ds.GetLayerCount())}
        ds = None

    def __missing__(self, layername):
        if layername not in self.nomes:
            raise KeyError(layername)
        layer = QgsVectorLayer(
            "{0}|layername={1}".format(self.path, layername), layername, "ogr"
        )
        self[layername] = layer
        return layer


class Tester(unittest.TestCase):

    CURRENT_PATH = os.path.dirname(__file__)
    DEFAULT_ALG_PATH = os.path.join(
        CURRENT_PATH, "..", "core", "DSGToolsProcessingAlgs", "Algs", "ValidationAlgs"
    )

    def setUp(self):
        # Camadas lidas dos datasets, por teste: num dict da classe elas eram
        # compartilhadas, e um teste que limpava o projeto destruía as camadas
        # que o seguinte ainda usava ("Could not load source layer").
        self.datasets = dict()

    def readAvailableAlgs(self, path):
        """
        Reads all available .py files from a path. To get the algorithms,
        the path to the DSGTools algorithms should be passed.
        :param path: (str) path to DSGTools algorithms.
        :return: (list-of-str) list of all found algorithms.
        """
        return [
            "dsgtools:{0}".format(os.path.splitext(x)[0].lower())
            for x in os.popen(
                "ls {path} | grep .py | grep -v __init__ | grep -v pycache".format(
                    path=path
                )
            ).readlines()
        ]

    def readSpatiaLite(self, path):
        """
        Reads a SpatiaLite database and gets its vector layers via OGR.
        :param path: (str) path to the SpatiaLite database.
        :return: (dict) map to the SpatiaLite database's layers.
        """
        return CamadasSobDemanda(path)

    def readGeopackage(self, path):
        """
        Reads a Geopackage database.
        :param path: (str) path do the Geopackage database.
        :return: (dict) map to the Geopackage database's layers.
        """
        return CamadasSobDemanda(path)

    def readGeojson(self, path):
        """
        Reads a folder with Geojson files.
        :param path: (str) path do the geojson folder.
        :return: (dict) map to the geojson folder's layers.
        """
        layers = dict()
        fileList = [f for f in next(os.walk(path))[2] if ".geojson" in f]
        for f in fileList:
            fullPath = os.path.join(path, f)
            for layer in ogr.Open(fullPath):
                layername = os.path.splitext(f)[0]
                layers[layername] = QgsVectorLayer(fullPath, layername, "ogr")
        return layers

    def loadTestingDataset(self, driver, dataset):
        """
        Reads a dataset accordingly to its driver.
        :param driver: (str) driver's to be read.
        :param dataset: (str) dataset's name. If not given, a default one will
                        be given.
        :return: (dict) a map from layer name to vector layer read from database.
        """
        spatiaLitePaths = os.path.join(
            self.CURRENT_PATH, "testing_datasets", "SpatiaLite"
        )
        gpkgPaths = os.path.join(self.CURRENT_PATH, "testing_datasets", "Geopackage")
        geojsonPaths = os.path.join(self.CURRENT_PATH, "testing_datasets", "GeoJSON")
        datasets = {
            "sqlite": {
                "banco_capacitacao": os.path.join(
                    spatiaLitePaths, "banco_capacitacao.sqlite"
                )
            },
            "gpkg": {
                "testes_wgs84": os.path.join(gpkgPaths, "testes_wgs84.gpkg"),
                "testes_sirgas2000_23s": os.path.join(
                    gpkgPaths, "testes_sirgas2000_23s.gpkg"
                ),
                "test_dataset_unbuild_polygons": os.path.join(
                    gpkgPaths, "test_dataset_unbuild_polygons.gpkg"
                ),
            },
            "geojson": {
                "land_cover_layers": os.path.join(geojsonPaths, "land_cover_layers"),
                "terrain_model_layers": os.path.join(
                    geojsonPaths, "terrain_model_layers"
                ),
                "testes_sirgas2000_24s": os.path.join(
                    geojsonPaths, "testes_sirgas2000_24s"
                ),
                "spatial_rules_alg": os.path.join(geojsonPaths, "spatial_rules_alg"),
                "create_frames_layers": os.path.join(
                    geojsonPaths, "create_frames_layers"
                ),
                "identify_angles_in_invalid_range_layers": os.path.join(
                    geojsonPaths, "identify_angles_in_invalid_range_layers"
                ),
                "douglas_peucker": os.path.join(geojsonPaths, "douglas_peucker"),
                "build_polygons_from_center_points": os.path.join(
                    geojsonPaths, "build_polygons_from_center_points"
                ),
                "enforce_attribute_rules": os.path.join(
                    geojsonPaths, "enforce_attribute_rules"
                ),
                "polygon_sliver": os.path.join(geojsonPaths, "polygon_sliver"),
            },
        }
        # switch-case for dataset reading
        funcs = {
            "sqlite": lambda ds: self.readSpatiaLite(datasets["sqlite"][ds]),
            "gpkg": lambda ds: self.readGeopackage(datasets["gpkg"][ds]),
            "geojson": lambda ds: self.readGeojson(datasets["geojson"][ds]),
        }
        layers = dict()
        if driver in datasets and dataset in datasets[driver]:
            key = "{driver}:{dataset}".format(driver=driver, dataset=dataset)
            if key not in self.datasets:
                self.datasets[key] = funcs[driver](dataset)
            else:
                [lyr.rollBack() for lyr in self.datasets[key].values()]
            layers = self.datasets[key]
        return layers

    def getInputLayers(
        self, driver, dataset, layers, addControlKey=False, idsToSelect=None
    ):
        """
        Gets the vector layers from an input dataset.
        :param driver: (str) driver's to be read.
        :param dataset: (str) dataset's name.
        :param layers: (list-of-str) layers to be read.
        :param idsToSelect: (list-of-int) list of feature IDs to be selected on
                            input.
        :return: (list-of-QgsVectorLayer) vector layers read from the dataset.
        """
        out = []
        # (vls) a map from layer name to vector layer read from database.
        vls = self.loadTestingDataset(driver, dataset)
        for l in layers:
            if idsToSelect is not None:
                # vls[l].rollBack()
                lyr = vls[l] if not addControlKey else self.addControlKey(vls[l])
                lyr.select(idsToSelect)
                out.append(lyr)
            else:
                vls[l].rollBack()
                lyr = vls[l] if not addControlKey else self.addControlKey(vls[l])
                out.append(lyr)
        return out

    def skipUnlessGrass(self):
        """O algoritmo roda o v.clean e o v.generalize do GRASS."""
        alg = QgsApplication.processingRegistry().algorithmById("grass7:v.clean")
        if alg is None or not alg.canExecute()[0]:
            self.skipTest("GRASS não está instalado neste QGIS")

    def addControlKey(self, lyr):
        # a camada de saída pertence ao contexto, destruído no retorno: ela é
        # tirada dele para sobreviver
        context = QgsProcessingContext()
        output = processing.run(
            "native:addautoincrementalfield",
            {
                "INPUT": lyr,
                "FIELD_NAME": "AUTO",
                "START": 0,
                "GROUP_FIELDS": [],
                "SORT_EXPRESSION": "",
                "SORT_ASCENDING": True,
                "SORT_NULLS_FIRST": False,
                "OUTPUT": "memory:",
            },
            context=context,
            feedback=QgsProcessingFeedback(),
        )["OUTPUT"]
        if not isinstance(output, QgsMapLayer):
            output = QgsProcessingUtils.mapLayerFromString(output, context)
        context.temporaryLayerStore().takeMapLayer(output)
        return output

    def addLayerToGroup(self, layer, groupname):
        """
        Adds a layer to a group.
        :param layer: (QgsMapLayer) layer to be added to canvas.
        :param groupname: (str) name for group to nest the layer.
        """
        root = QgsProject.instance().layerTreeRoot()
        for g in root.children():
            if g.name() == groupname:
                group = g
                break
        else:
            group = root.addGroup(groupname)
        QgsProject.instance().addMapLayer(layer, False)
        group.insertChildNode(1, QgsLayerTreeLayer(layer))

    def algorithmParameters(self, algName):
        """
        Gets an algorithm's set of parameters for every test registered.
        :param algName: (str) target algorithm's name.
        :return: (list-of-dict) list of sets - maps -  of parameters to an algorithm's
                 tests.
        """
        parameters = {
            "dsgtools:topologicaldouglaspeuckerareasimplification": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUTLAYERS": self.getInputLayers(
                        "geojson",
                        "douglas_peucker",
                        ["cb_veg_campo_a"],
                        addControlKey=True,
                        idsToSelect=None,
                    )[0],
                    "SELECTED": False,
                    "SNAP": 1,
                    "DOUGLASPARAMETER": 150,
                    "FLAGS": "memory:",
                    "OUTPUT": "memory:",
                },
                {
                    "__comment": "Second test: checks if it works with onlySelected=True.",
                    "INPUTLAYERS": self.getInputLayers(
                        "geojson",
                        "douglas_peucker",
                        ["cb_veg_campo_a"],
                        addControlKey=True,
                        idsToSelect=[1, 2],
                    )[0],
                    "SELECTED": True,
                    "SNAP": 1,
                    "DOUGLASPARAMETER": 150,
                    "FLAGS": "memory:",
                    "OUTPUT": "memory:",
                },
            ],
            "dsgtools:topologicaldouglaspeuckerlinesimplification": lambda: [
                {
                    "__comment": "First test: checks if it works.",
                    "INPUTLAYERS": self.getInputLayers(
                        "geojson",
                        "douglas_peucker",
                        ["cb_tra_trecho_rodoviario_l"],
                        addControlKey=True,
                        idsToSelect=None,
                    )[0],
                    "SELECTED": False,
                    "SNAP": 1,
                    "DOUGLASPARAMETER": 2.5,
                    "FLAGS": "memory:",
                    "OUTPUT": "memory:",
                },
                {
                    "__comment": "Second test: checks if it works with onlySelected=True.",
                    "INPUTLAYERS": self.getInputLayers(
                        "geojson",
                        "douglas_peucker",
                        ["cb_tra_trecho_rodoviario_l"],
                        addControlKey=True,
                        idsToSelect=[19, 20, 21],
                    )[0],
                    "SELECTED": True,
                    "SNAP": 1,
                    "DOUGLASPARAMETER": 2.5,
                    "FLAGS": "memory:",
                    "OUTPUT": "memory:",
                },
            ],
            "dsgtools:identifyduplicatedfeatures": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "ATTRIBUTE_BLACK_LIST": [],
                    "FLAGS": "memory:",
                    "IGNORE_PK_FIELDS": True,
                    "IGNORE_VIRTUAL_FIELDS": True,
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_rel_ponto_cotado_altimetrico_p"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifyoutofboundsangles": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_hid_terreno_suj_inundacao_a"],
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 10,
                }
            ],
            "dsgtools:identifyoutofboundsanglesincoverage": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUTLAYERS": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_trecho_drenagem_l"]
                    ),
                    "SELECTED": False,
                    "TOLERANCE": 10,
                }
            ],
            "dsgtools:identifyanglesininvalidrangealgorithm": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "geojson", "identify_angles_in_invalid_range_layers", ["lines1"]
                    )[0],
                    "SELECTED": False,
                    "MIN_ANGLE": 80,
                    "MAX_ANGLE": 100,
                }
            ],
            "dsgtools:identifygaps": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_hid_terreno_suj_inundacao_a"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifyandfixinvalidgeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works. This test does not check fixes!",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_veg_campo_a"]
                    )[0],
                    "IGNORE_CLOSED": False,
                    "SELECTED": False,
                    "TYPE": False,
                }
            ],
            "dsgtools:identifyduplicatedgeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_rel_ponto_cotado_altimetrico_p"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifyduplicatedlinesoncoverage": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUTLAYERS": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_hid_corredeira_l", "cb_hid_trecho_drenagem_l"],
                    ),
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifysmalllines": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_trecho_drenagem_l"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 5,
                }
            ],
            "dsgtools:identifyduplicatedpolygonsoncoverage": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUTLAYERS": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_veg_campo_a", "cb_veg_floresta_a"],
                    ),
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifysmallpolygons": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_veg_campo_a"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 625,
                }
            ],
            "dsgtools:identifydangles": lambda: [
                {
                    # TYPE virou IGNORE_DANGLES_ON_UNSEGMENTED_LINES e IGNOREINNER
                    # saiu (a busca na própria camada roda sempre) na refatoração
                    # 4a563fa3. O algoritmo de então só apontava quase-encontro,
                    # que é o INPUT_IS_BOUDARY_LAYER desligado.
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "IGNORE_DANGLES_ON_UNSEGMENTED_LINES": False,
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_trecho_drenagem_l"]
                    )[0],
                    "INPUT_IS_BOUDARY_LAYER": False,
                    "LINEFILTERLAYERS": "",
                    "POLYGONFILTERLAYERS": "",
                    "SELECTED": False,
                    "TOLERANCE": 2,
                }
            ],
            "dsgtools:identifyduplicatedpointsoncoverage": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUTLAYERS": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        [
                            "cb_adm_edif_pub_civil_p",
                            "cb_rel_ponto_cotado_altimetrico_p",
                        ],
                    ),
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifyoverlaps": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_ilha_a"]
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:identifyvertexnearedges": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works with polygon.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "geojson", "testes_sirgas2000_24s", ["test1_vertexnearedge_a"]
                    )[0],
                    "SEARCH_RADIUS": 1,
                    "SELECTED": False,
                },
                {
                    "__comment": "'Normal' test: checks if it works with line.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "geojson", "testes_sirgas2000_24s", ["test2_vertexnearedge_l"]
                    )[0],
                    "SEARCH_RADIUS": 1,
                    "SELECTED": False,
                },
            ],
            "dsgtools:removeduplicatedfeatures": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "ATTRIBUTE_BLACK_LIST": [],
                    "IGNORE_PK_FIELDS": True,
                    "IGNORE_VIRTUAL_FIELDS": True,
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_rel_ponto_cotado_altimetrico_p"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:removeduplicatedgeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "sqlite",
                        "banco_capacitacao",
                        ["cb_rel_ponto_cotado_altimetrico_p"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:removesmalllines": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_trecho_drenagem_l"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 5,
                }
            ],
            "dsgtools:removesmallpolygons": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_veg_campo_a"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 625,
                }
            ],
            "dsgtools:overlayelementswithareas": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "BEHAVIOR": 0,
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_linha_1"]
                    )[0],
                    "OVERLAY": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_poligono_1"]
                    )[0],
                    "SELECTED": False,
                    "SELECTED_OVERLAY": False,
                }
            ],
            "dsgtools:deaggregategeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "gpkg",
                        "testes_sirgas2000_23s",
                        ["camada_linha_1"],
                        addControlKey=True,
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:dissolvepolygonswithsameattributes": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "ATTRIBUTE_BLACK_LIST": [],
                    "IGNORE_PK_FIELDS": True,
                    "IGNORE_VIRTUAL_FIELDS": True,
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_poligono_1"]
                    )[0],
                    "MIN_AREA": None,
                    "SELECTED": False,
                }
            ],
            "dsgtools:removeemptyandupdate": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_linha_2"]
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:lineonlineoverlayer": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_linha_4"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 1,
                }
            ],
            "dsgtools:mergelineswithsameattributeset": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "ATTRIBUTE_BLACK_LIST": ["OGC_FID"],
                    "IGNORE_NETWORK": True,
                    "IGNORE_PK_FIELDS": True,
                    "IGNORE_VIRTUAL_FIELDS": True,
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_linha_3"]
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:snaplayeronlayer": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "BEHAVIOR": 0,
                    "INPUT": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_poligono_1"]
                    )[0],
                    "REFERENCE_LAYER": self.getInputLayers(
                        "gpkg", "testes_sirgas2000_23s", ["camada_poligono_2"]
                    )[0],
                    "SELECTED": False,
                    "BUILD_CACHE": False,
                    "TOLERANCE": 25,
                }
            ],
            "dsgtools:adjustnetworkconnectivity": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "sqlite", "banco_capacitacao", ["cb_hid_trecho_drenagem_l"]
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 2,
                }
            ],
            "dsgtools:identifyunsharedvertexonintersectionsalgorithm": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_LINES": self.getInputLayers(
                        "gpkg", "testes_wgs84", ["line_input"]
                    )[0],
                    "INPUT_POLYGONS": self.getInputLayers(
                        "gpkg", "testes_wgs84", ["polygon_input"]
                    )[0],
                    "SELECTED": False,
                    "FLAGS": "memory:",
                }
            ],
            "dsgtools:unbuildpolygonsalgorithm": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_POLYGONS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["vegetation"]
                    )[0],
                    "SELECTED": False,
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_CENTER_POINTS": "memory:",
                    "OUTPUT_BOUNDARIES": "memory:",
                }
            ],
            "dsgtools:buildpolygonsfromcenterpointsandboundariesalgorithm": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test1"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road", "boundaries"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test2"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road", "boundaries"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test3"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road", "boundaries"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test4"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road", "boundaries"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test5"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["fence", "road", "boundaries"]
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": "",
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 6 - same as test 1, but with geo bounds",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test1"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "land_cover_layers",
                        ["fence", "road", "boundaries_within_geo_bounds"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "land_cover_layers", ["geographic_bounds"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 7 - same as test 2, but with geo bounds",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test2"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "land_cover_layers",
                        ["fence", "road", "boundaries_within_geo_bounds"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "land_cover_layers", ["geographic_bounds"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 8 - same as test 3, but with geo bounds",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test3"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "land_cover_layers",
                        ["fence", "road", "boundaries_within_geo_bounds"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "land_cover_layers", ["geographic_bounds"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 9 - same as test 4, but with geo bounds",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test4"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "land_cover_layers",
                        ["fence", "road", "boundaries_within_geo_bounds"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "land_cover_layers", ["geographic_bounds"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 10 - same as test 5, but with geo bounds",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["center_points_test5"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "land_cover_layers",
                        ["fence", "road", "boundaries_within_geo_bounds"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": self.getInputLayers(
                        "geojson", "land_cover_layers", ["water"]
                    ),
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "land_cover_layers", ["geographic_bounds"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 11 - without polygons, just lines, with attributeblacklist",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "build_polygons_from_center_points", ["pontos"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [
                        "id",
                        "nome",
                        "tipo_comprovacao",
                        "tipo_insumo",
                        "observacao",
                        "data_modificacao",
                        "controle_id",
                        "ultimo_usuario",
                    ],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "build_polygons_from_center_points",
                        ["linhas1", "linhas2"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": None,
                    "GEOGRAPHIC_BOUNDARY": None,
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 12 - without polygons, just lines, with attributeblacklist and geoboundary. Should create 5 pol, not 6. The tip of the triangle is outside of the boundary ",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "build_polygons_from_center_points", ["pontos"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [
                        "id",
                        "nome",
                        "tipo_comprovacao",
                        "tipo_insumo",
                        "observacao",
                        "data_modificacao",
                        "controle_id",
                        "ultimo_usuario",
                    ],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "build_polygons_from_center_points",
                        ["linhas1", "linhas2"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": None,
                    "GEOGRAPHIC_BOUNDARY": self.getInputLayers(
                        "geojson", "build_polygons_from_center_points", ["moldura"]
                    )[0],
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
                {
                    "__comment": "test 13 - without polygons, just lines, with a different attributeblacklist",
                    "INPUT_CENTER_POINTS": self.getInputLayers(
                        "geojson", "build_polygons_from_center_points", ["pontos"]
                    )[0],
                    "SELECTED": False,
                    "GROUP_BY_SPATIAL_PARTITION": False,
                    "ATTRIBUTE_BLACK_LIST": [
                        "id",
                        "nome",
                        "tipo_comprovacao",
                        "tipo_insumo",
                        "observacao",
                    ],
                    "CONSTRAINT_LINE_LAYERS": self.getInputLayers(
                        "geojson",
                        "build_polygons_from_center_points",
                        ["linhas1", "linhas2"],
                    ),
                    "CONSTRAINT_POLYGON_LAYERS": None,
                    "GEOGRAPHIC_BOUNDARY": None,
                    "OUTPUT_POLYGONS": "memory:",
                    "FLAGS": "memory:",
                    "INVALID_POLYGON_LOCATION": "memory:",
                    "UNUSED_BOUNDARY_LINES": "memory:",
                },
            ],
            "dsgtools:enforcespatialrules": lambda: [
                {
                    "__comment": "Tests 1 - tests all topological relation",
                    "RULES_SET": [
                        {
                            "cardinality": "1..1",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "rel_pico_p",
                            "layer_b": "rel_ponto_cotado_altimetrico_p",
                            "name": "Pico deve estar em cima de um ponto cotado",
                            "predicate": 0,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "rel_ponto_cotado_altimetrico_p",
                            "layer_b": "hid_massa_dagua_a",
                            "name": "Pontos cotados altimétricos não podem estar sobre massa d’água",
                            "predicate": 2,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "enc_torre_energia_p",
                            "layer_b": "enc_trecho_energia_l",
                            "name": "Torres de energia devem estar sobre um ou mais trechos de energia",
                            "predicate": 3,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "2..2",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "hid_barragem_p",
                            "layer_b": "hid_trecho_drenagem_l",
                            "name": "Barragens tipo ponto estão entre 2 e somente trechos de drenagem",
                            "predicate": 5,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..1",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "veg_brejo_pantano_a",
                            "layer_b": "hid_area_umida_a",
                            "name": "Brejo/Pantano deve estar contido por uma Área Úmida",
                            "predicate": 9,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "modaluso = 5",
                            "filter_b": "",
                            "layer_a": "tra_ponte_l",
                            "layer_b": "fer_trecho_ferroviario_l",
                            "name": "O modalUso de Ponte deve ser Ferroviario se esta intersectar um Trecho Ferroviario.",
                            "predicate": 3,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "modaluso != 5",
                            "filter_b": "",
                            "layer_a": "tra_ponte_l",
                            "layer_b": "fer_trecho_ferroviario_l",
                            "name": "O modalUso de Ponte deve ser Ferroviario se esta intersectar um Trecho Ferroviario.",
                            "predicate": 4,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "hid_trecho_drenagem_l",
                            "layer_b": "hid_vala_l",
                            "name": "Valas não são sobrepostas por drenagens",
                            "predicate": 12,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "0..1",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "hid_barragem_a",
                            "layer_b": "hid_trecho_drenagem_l",
                            "name": "Barragens do tipo área contêm até uma drenagem",
                            "predicate": 13,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "0..1",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "linhas",
                            "layer_b": "poligonos",
                            "name": "Teste: 'linhas' não cruza 'poligonos'",
                            "predicate": 7,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "poligonos_2",
                            "layer_b": "poligonos",
                            "name": "Teste: 'poligonos_2' sobrepõe 'poligonos'",
                            "predicate": 11,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "linhas_2",
                            "layer_b": "linhas",
                            "name": "Teste: 'linhas_2' não é igual a 'linhas'",
                            "predicate": 1,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "poligonos",
                            "layer_b": "poligonos_2",
                            "name": "Teste: 'poligonos' não toca 'poligonos_2'",
                            "predicate": 6,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "linhas_2",
                            "layer_b": "poligonos_2",
                            "name": "Teste: 'linhas_2' não cruza 'poligonos_2'",
                            "predicate": 8,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "points",
                            "layer_b": "poligonos_2",
                            "name": "Teste: 'points' não está contido em 'poligonos_2'",
                            "predicate": 10,
                            "useDE9IM": False,
                        },
                        {
                            "cardinality": "1..*",
                            "de9im_predicate": "",
                            "filter_a": "",
                            "filter_b": "",
                            "layer_a": "poligonos_2",
                            "layer_b": "points",
                            "name": "Teste: 'poligonos_2' não contém 'points'",
                            "predicate": 14,
                            "useDE9IM": False,
                        },
                    ],
                    "POINT_FLAGS": "memory:",
                    "LINE_FLAGS": "memory:",
                    "POLYGON_FLAGS": "memory:",
                }
            ],
            "dsgtools:enforceattributerulesalgorithm": lambda: [
                {
                    "__comment": "Test 1",
                    "RULES_SET": {
                        "0": {
                            "description": "regime - Preencher atributo",
                            "layerField": ["hid_trecho_drenagem_l", "regime"],
                            "expression": '"regime" not in  (0,1,2,3,4,5)',
                            "errorType": "Preencher atributo",
                            "color": "#b6a500",
                        }
                    },
                    "SELECTED": False,
                    "POINT_FLAGS": "memory:",
                    "LINE_FLAGS": "memory:",
                    "POLYGON_FLAGS": "memory:",
                },
                {
                    "__comment": "Test 2",
                    "RULES_SET": {
                        "0": {
                            "description": "nome - Nome deve iniciar com letra maiuscula e nao deve ter espacos desnecessarios",
                            "layerField": ["hid_ilha_a", "nome"],
                            "expression": "regexp_match ( \"nome\" , '^ ' ) or regexp_match ( \"nome\" , '  ' ) or regexp_match ( \"nome\" , ' $' ) or regexp_match ( \"nome\" , '^[a-z]' )",
                            "errorType": "Atributo com valor incorreto",
                            "color": "#ff0000",
                        }
                    },
                    "SELECTED": True,
                    "POINT_FLAGS": "memory:",
                    "LINE_FLAGS": "memory:",
                    "POLYGON_FLAGS": "memory:",
                },
            ],
            "dsgtools:identifypolygonsliver": lambda: [
                {
                    "__comment": "Checks if simple cases are identified.",
                    "INPUT_LAYERS": self.getInputLayers(
                        "geojson", "polygon_sliver", ["poligonos_1"]
                    ),
                    # área/perímetro² (adimensional, até ~0,08) desde e02378ec:
                    # 0,02 separa as lascas (0,003 a 0,014) das demais (0,047 e 0,056)
                    "RATIO_TOL": 0.02,
                    "SELECTED": False,
                    "SILENT": True,
                    "FLAGS": "memory:",
                },
                {
                    "__comment": "Checks if the algorithm works with selected"
                    " features option on.",
                    "INPUT_LAYERS": self.getInputLayers(
                        "geojson", "polygon_sliver", ["poligonos_1"], idsToSelect=[0, 1]
                    ),
                    # área/perímetro² (adimensional, até ~0,08) desde e02378ec:
                    # 0,02 separa as lascas (0,003 a 0,014) das demais (0,047 e 0,056)
                    "RATIO_TOL": 0.02,
                    "SELECTED": True,
                    "SILENT": True,
                    "FLAGS": "memory:",
                },
            ],
        }
        # cada algoritmo é uma função: só os parâmetros do algoritmo testado são
        # montados (antes, cada teste lia os datasets e rodava o addControlKey
        # para todos os algoritmos)
        return parameters[algName]() if algName in parameters else dict()

    def runAlg(
        self, algName, parameters, feedback=None, context=None, addControlKey=False
    ):
        """
        Executes a given algorithm.
        :param algName: (str) target algorithm's name.
        :param parameters: (dict) set of arguments for target algorithm.
        :param feedback: (QgsProcessingFeedback) QGIS progress tracking object.
        :param context: (QgsProcessingContext) execution's environmental parameters.
        """
        context = context or QgsProcessingContext()
        out = processing.run(
            algName,
            parameters,
            None,
            feedback or QgsProcessingFeedback(),
            context,
        )
        outputstr = "FLAGS" if "FLAGS" in out else "OUTPUT" if "OUTPUT" in out else ""
        if outputstr:
            out = out[outputstr]
        elif out == {} and isinstance(parameters.get("INPUT"), QgsMapLayer):
            # sem saída: o algoritmo alterou a camada de entrada, que já recebeu a
            # chave de controle em getInputLayers
            return parameters["INPUT"]
        if isinstance(out, str):
            # algoritmo que altera a camada de entrada devolve o id dela, que não
            # está no projeto nem no contexto; os demais, o id da saída, que só o
            # contexto que rodou o algoritmo resolve
            entrada = next(
                (
                    v
                    for v in parameters.values()
                    if isinstance(v, QgsMapLayer) and v.id() == out
                ),
                None,
            )
            if entrada is not None:
                # a entrada já recebeu a chave de controle em getInputLayers
                return entrada
            out = QgsProcessingUtils.mapLayerFromString(out, context) or out
        return out if not addControlKey else self.addControlKey(out)

    def runAlgWithMultipleOutputs(
        self, algName, parameters, feedback=None, context=None
    ):
        """
        Executes a given algorithm that has multiple outputs. Returns a dict
        with the returned layers in the format {'OUTPUT_LAYER_KEY':(QgsVectorLayer) OutputLayer}
        :param algName: (str) target algorithm's name.
        :param parameters: (dict) set of arguments for target algorithm.
        :param feedback: (QgsProcessingFeedback) QGIS progress tracking object.
        :param context: (QgsProcessingContext) execution's environmental parameters.
        """
        feedback = QgsProcessingFeedback() if feedback is None else feedback
        context = QgsProcessingContext() if context is None else context
        return processing.run(algName, parameters, context=context, feedback=feedback)

    def expectedOutput(self, algName, test, multipleOutputs=False):
        """
        Gets the expect output layer.
        :param algName: (str) target algorithm's name.
        :param test: (int) test being run.
        :return: (QgsVectorLayer) expected output layer.
        """
        rootPath = os.path.join(
            self.CURRENT_PATH, "expected_outputs", algName.split(":")[-1]
        )
        gpkgOutput = False
        for f in next(os.walk(rootPath))[2]:
            # in case of test case outputs are placed in different folders, this
            # will not update the gpkgOutput
            if ".gpkg" in f.lower():
                gpkgOutput = True
                break
        # in case tests are placed as files inside algorithm's expected output
        # folder, this will retrieve only the output for current test, if not,
        # this will be evaluated to the path to all outputs in a folder test_TestNr
        path = os.path.join(
            rootPath,
            "test_{test_number}{extension}".format(
                test_number=test, extension=".gpkg" if gpkgOutput else ""
            ),
        )
        if os.path.exists(path):
            if multipleOutputs:
                return (
                    self.readGeopackage(path) if gpkgOutput else self.readGeojson(path)
                )
            else:
                path = (
                    path
                    if gpkgOutput
                    else os.path.join(
                        path, "test_{test_number}.geojson".format(test_number=test)
                    )
                )
                return QgsVectorLayer(
                    path,
                    "{alg}_test_{test}_output".format(
                        alg=algName.split(":")[-1], test=test
                    ),
                    "ogr",
                )

    @staticmethod
    def sameFeaturesInAnyOrder(targetFeats, refFeats, attributes):
        """
        Diz se cada feição de referência tem uma de saída, ainda não usada, com a
        mesma geometria e os mesmos atributos, sem olhar o fid.
        """
        pending = list(targetFeats)
        for refFeat in refFeats:
            refNames = refFeat.fields().names()
            for i, testFeat in enumerate(pending):
                if not (
                    testFeat.geometry().isGeosEqual(refFeat.geometry())
                    or testFeat.geometry().equals(refFeat.geometry())
                ):
                    continue
                if all(testFeat[a] == refFeat[a] for a in attributes if a in refNames):
                    del pending[i]
                    break
            else:
                return False
        return not pending

    def compareLayers(
        self,
        target,
        reference,
        attributeBlackList=None,
        addControlKey=False,
        distTol=1e-5,
        areaTol=1e-10,
    ):
        """
        Compares two vector layers. The algorithm stops on the first difference found.
        :param target: (QgsVectorLayer) layer to be checked.
        :param reference: (QgsVectorLayer) layer to be used as reference for comparison.
        :return: (str) message containing identified differences.
        """
        # geometry type check
        attributeBlackList = [] if attributeBlackList is None else attributeBlackList
        attributeBlackList += ["AUTO"] if addControlKey else []
        if target.featureCount() == 0 and reference.featureCount() == 0:
            return ""
        if target.geometryType() != reference.geometryType():
            return "Incorrect geometry type for the output layer."
        # feature check
        targetFeatDict = {f.id(): f for f in target.getFeatures()}
        refFeatDict = {f.id(): f for f in reference.getFeatures()}
        targetFeaureIds = set(targetFeatDict.keys())
        refFeaureIds = set(refFeatDict.keys())
        if target.featureCount() != reference.featureCount():
            msg = ""
            if targetFeaureIds - refFeaureIds:
                msg += "Output layer has more features than the control layer (Exceeding ID: {idlist}).\n".format(
                    idlist=", ".join(map(str, targetFeaureIds - refFeaureIds))
                )
            if refFeaureIds - targetFeaureIds:
                msg += "Output layer has fewer features than the control layer (Missing ID: {idlist}).".format(
                    idlist=", ".join(map(str, refFeaureIds - targetFeaureIds))
                )
            return msg
        # attribute names check
        targetFieldNames = [f.name() for f in target.fields()]
        for f in reference.fields():
            fieldname = f.name()
            if fieldname in ["fid", "AUTO"] or "_otf" in fieldname:
                # not sure if this should happen...
                continue
            if fieldname not in targetFieldNames:
                return "Incorrect set of attributes for output layer (missing '{attr}').".format(
                    attr=fieldname
                )
        if self.sameFeaturesInAnyOrder(
            targetFeatDict.values(),
            refFeatDict.values(),
            [a for a in targetFieldNames if a not in attributeBlackList],
        ):
            # a ordem de saída das flags (e com ela o fid) depende da ordem de
            # iteração do algoritmo, e não faz parte do resultado
            return ""
        msg = ""
        for featId, refFeat in refFeatDict.items():
            if featId not in targetFeatDict:
                msg = "Feature id={0} was not found on output layer.".format(featId)
                break
            testFeat = targetFeatDict[featId]
            if not (
                testFeat.geometry().isGeosEqual(refFeat.geometry())
                or testFeat.geometry().equals(refFeat.geometry())
            ):
                msg = "Feature {fid} has incorrect geometry.".format(fid=featId)
                break
            for attr in targetFieldNames:
                if attr not in attributeBlackList and testFeat[attr] != refFeat[attr]:
                    # if geometries match, but attributes don't, then the dataset
                    # should not even be checked for near geometry matches
                    return "Incorrect set of attributes for feature {fid}:\nAttribute {attr} in the test feature is: {test_attr}\nAttribute {attr} in the reference feature is: {ref_attr}".format(
                        fid=featId,
                        attr=attr,
                        test_attr=testFeat[attr],
                        ref_attr=refFeat[attr],
                    )
                    break
        if not msg:
            return ""
        # in case a dataset exact match fails, we'll try an approximate comparison
        areaSortedRefFeats = sorted(
            reference.getFeatures(), key=lambda f: f.geometry().area()
        )
        areaSortedTargetFeats = sorted(
            target.getFeatures(), key=lambda f: f.geometry().area()
        )
        for refFeat, targetFeat in zip(areaSortedRefFeats, areaSortedTargetFeats):
            refGeom = refFeat.geometry()
            targetGeom = targetFeat.geometry()
            if refGeom.distance(targetGeom) > distTol:
                return "Feature {fid} has incorrect geometry.".format(
                    fid=targetFeat.id()
                )
            refArea = refGeom.area()
            targetArea = targetGeom.area()
            if not refArea or abs(targetArea - refArea) / refArea > areaTol:
                # areas may be similar, but not too different from each other
                # (minimal CRS transforming and coordinate precision errors)
                return "Feature {fid} has incorrect geometry.".format(
                    fid=targetFeat.id()
                )
            for attr in targetFieldNames:
                if attr not in attributeBlackList and targetFeat[attr] != refFeat[attr]:
                    return "Incorrect set of attributes for feature {fid}:\nAttribute {attr} in the test feature is: {test_attr}\nAttribute {attr} in the reference feature is: {ref_attr}".format(
                        fid=targetFeat.id(),
                        attr=attr,
                        test_attr=targetFeat[attr],
                        ref_attr=refFeat[attr],
                    )
        return ""

    def loadLayerToCanvas(self, layer):
        """
        Load a layer to canvas in order for it to be accessible using the
        processing context.
        :param layer: (QgsVectorLayer) layer object to be loaded to canvas.
        """
        proj = QgsProject.instance()
        if not proj.mapLayersByName(layer.name()):
            return
        proj.addMapLayer(layer, True)

    def clearProject(self):
        """
        Clears all loaded layers from canvas.
        """
        QgsProject.instance().clear()

    def runAlgorithmCheck(
        self,
        algName,
        feedback=None,
        context=None,
        loadLayers=False,
        multipleOutputs=False,
        attributeBlackList=None,
        addControlKey=False,
    ):
        """
        Tests if the output of a given algorithm is the expected one.
        :param algName: (str) target algorithm's name.
        :param feedback: (QgsProcessingFeedback) QGIS progress tracking object.
        :param context: (QgsProcessingContext) execution's environmental
                        parameters.
        :param loadLayers: (bool) indicates whether expected and output layers
                            should be loaded to canvas.
        :param multipleOutputs: (bool) whether the algorithm tested outputs
                                more than 1 layer.
        :param attributeBlackList: (list-of-str) attributes to be ignored when
                                   comparing features.
        :param addControlKey: (bool) creates a new column to be used as ID on
                              the output layers.
        :return: (str) failing reason.
        """
        parameters = self.algorithmParameters(algName)
        context = context or QgsProcessingContext()
        context.setProject(QgsProject.instance())
        output = None
        expected = None
        if parameters == dict():
            return "Unable to read a set of parameters for {alg}'s tests.".format(
                alg=algName
            )
        try:
            for i, param in enumerate(parameters):
                output = (
                    self.runAlgWithMultipleOutputs(algName, param, feedback, context)
                    if multipleOutputs
                    else self.runAlg(
                        algName, param, feedback, context, addControlKey=addControlKey
                    )
                )
                expected = self.expectedOutput(
                    algName, i + 1, multipleOutputs=multipleOutputs
                )
                if isinstance(output, QgsVectorLayer):
                    self.compareInputLayerWithOutputLayer(
                        i,
                        algName,
                        output,
                        expected,
                        loadLayers=loadLayers,
                        attributeBlackList=attributeBlackList,
                        addControlKey=addControlKey,
                    )
                    if isinstance(output, QgsVectorLayer):
                        output.rollBack()
                    if isinstance(expected, QgsVectorLayer):
                        expected.rollBack()
                elif isinstance(output, dict):
                    for key, outputLyr in output.items():
                        if isinstance(outputLyr, list):
                            for idx, outLayer in enumerate(outputLyr):
                                if "{0}_{1}".format(key, idx) not in expected:
                                    raise Exception(
                                        "Output dictionary key {k} was not "
                                        "found in expected output dictionary.".format(
                                            k="{0}_{1}".format(key, idx)
                                        )
                                    )
                                expectedLyr = expected["{0}_{1}".format(key, idx)]
                                self.compareInputLayerWithOutputLayer(
                                    i,
                                    algName,
                                    outLayer,
                                    expectedLyr,
                                    loadLayers=loadLayers,
                                    addControlKey=addControlKey,
                                    attributeBlackList=attributeBlackList,
                                )
                                if isinstance(expectedLyr, QgsVectorLayer):
                                    expectedLyr.rollBack()
                            if isinstance(outLayer, QgsVectorLayer):
                                outLayer.rollBack()
                            # from now on commands are for single output only
                            continue
                        elif key not in expected:
                            raise Exception(
                                "Output dictionary key was not found in expected output dictionary.".format(
                                    alg=algName, nr=i + 1
                                )
                            )
                        else:
                            self.compareInputLayerWithOutputLayer(
                                i,
                                algName,
                                outputLyr,
                                expected[key],
                                loadLayers=loadLayers,
                                addControlKey=addControlKey,
                                attributeBlackList=attributeBlackList,
                            )
                        if isinstance(outputLyr, QgsVectorLayer):
                            outputLyr.rollBack()
                        if isinstance(expected[key], QgsVectorLayer):
                            expected[key].rollBack()
        except Exception as e:
            try:
                if isinstance(output, QgsVectorLayer):
                    output.rollBack()
                elif isinstance(output, dict):
                    [
                        lyr.rollBack()
                        for key, lyr in output.items()
                        if isinstance(lyr, QgsVectorLayer)
                    ]
                if isinstance(expected, QgsVectorLayer):
                    expected.rollBack()
                elif isinstance(expected, dict):
                    [
                        lyr.rollBack()
                        for key, lyr in expected.items()
                        if isinstance(lyr, QgsVectorLayer)
                    ]
            except:
                pass
            return "Test #{nr} for '{alg}' has failed:\n'{msg}'".format(
                msg=", ".join(map(str, e.args)), nr=i + 1, alg=algName
            )
        # missing the output testing
        return ""

    def compareInputLayerWithOutputLayer(
        self,
        i,
        algName,
        output,
        expected,
        loadLayers=False,
        attributeBlackList=None,
        addControlKey=False,
    ):
        if not output.isValid():
            raise Exception(
                "Output is an INVALID vector layer.".format(alg=algName, nr=i + 1)
            )
        if expected is None:
            raise Exception(
                "No expected output registered for the test, yet an output was generated.".format(
                    alg=algName, nr=i + 1
                )
            )
        expected = self.addControlKey(expected) if addControlKey else expected
        msg = self.compareLayers(
            output,
            expected,
            attributeBlackList=attributeBlackList,
            addControlKey=addControlKey,
        )
        # once layer is compared, revert all modifications in order to not compromise layer reusage
        if isinstance(output, QgsVectorLayer):
            output.rollBack()
        if isinstance(expected, QgsVectorLayer):
            expected.rollBack()
        if msg:
            raise Exception(msg)
        if loadLayers:
            self.addLayerToGroup(output, "DSGTools Algorithm Tests")
            self.addLayerToGroup(expected, "DSGTools Algorithm Tests")

    def testAllAlgorithms(self):
        """
        Executes all registered tests. Note that algorithms run in here should only
        output one layer.
        :return: (dict) a map to the algorithm found and all tests and their results.
        """
        # still missing how to define default datasets
        results = dict()
        algs = [
            # identification algs
            "dsgtools:identifyoutofboundsangles",
            "dsgtools:identifyoutofboundsanglesincoverage",
            "dsgtools:identifygaps",
            "dsgtools:identifyandfixinvalidgeometries",
            "dsgtools:identifyduplicatedfeatures",
            "dsgtools:identifyduplicatedgeometries",
            "dsgtools:identifyduplicatedlinesoncoverage",
            "dsgtools:identifysmalllines",
            "dsgtools:identifyduplicatedpolygonsoncoverage",
            "dsgtools:identifysmallpolygons",
            "dsgtools:identifydangles",
            "dsgtools:identifyduplicatedpointsoncoverage",
            "dsgtools:identifyoverlaps",
            "dsgtools:identifyvertexnearedges",
            "dsgtools:identifyunsharedvertexonintersectionsalgorithm"
            # correction algs
            "dsgtools:removeduplicatedfeatures",
            "dsgtools:removeduplicatedgeometries",
            "dsgtools:removesmalllines",
            "dsgtools:removesmallpolygons",
            # manipulation algs
            "dsgtools:lineonlineoverlayer",
            "dsgtools:mergelineswithsameattributeset",
            "dsgtools:overlayelementswithareas",
            "dsgtools:deaggregategeometries",
            "dsgtools:dissolvepolygonswithsameattributes",
            "dsgtools:removeemptyandupdate",
            "dsgtools:snaplayeronlayer",
            # network algs
            "dsgtools:adjustnetworkconnectivity",
        ]
        multipleOutputAlgs = [
            # identification algs
            "dsgtools:enforceattributerulesalgorithm",
            # manipulation algs
            "dsgtools:unbuildpolygonsalgorithm",
            "dsgtools:buildpolygonsfromcenterpointsandboundariesalgorithm",
            # manipulation algs
            "dsgtools:topologicaldouglaspeuckerlinesimplification",
            "dsgtools:topologicaldouglaspeuckerareasimplification",
        ]
        # for alg in self.readAvailableAlgs(self.DEFAULT_ALG_PATH):
        for alg in algs:
            try:
                results[alg] = self.runAlgorithmCheck(alg)
            except KeyError:
                results[alg] = "No tests registered."
        for alg in multipleOutputAlgs:
            try:
                results[alg] = self.runAlgorithmCheck(
                    alg, multipleOutputs=True, attributeBlackList=["path"]
                )
            except KeyError:
                results[alg] = "No tests registered."
        return results

    def test_identifyoutofboundsangles(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyoutofboundsangles"), ""
        )

    def test_identifyanglesininvalidrangealgorithm(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:identifyanglesininvalidrangealgorithm",
                multipleOutputs=True,
                addControlKey=True,
            ),
            "",
        )

    # def test_identifyoutofboundsanglesincoverage(self):
    #     with warnings.catch_warnings():
    #         warnings.simplefilter("ignore")
    #         self.assertEqual(
    #             self.runAlgorithmCheck("dsgtools:identifyoutofboundsanglesincoverage"), ""
    #         )

    # def test_identifygaps(self):
    #     with warnings.catch_warnings():
    #         warnings.simplefilter("ignore")
    #         self.assertEqual(
    #             self.runAlgorithmCheck("dsgtools:identifygaps"), ""
    #         )

    def test_identifyandfixinvalidgeometries(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyandfixinvalidgeometries"), ""
        )

    def _memoryLayerForFixTest(self, uri, name, rows):
        from qgis.core import QgsFeature, QgsGeometry

        lyr = QgsVectorLayer(uri, name, "memory")
        feats = []
        for wkt, nome in rows:
            feat = QgsFeature(lyr.fields())
            feat.setGeometry(QgsGeometry.fromWkt(wkt))
            feat.setAttributes([nome])
            feats.append(feat)
        lyr.dataProvider().addFeatures(feats)
        QgsProject.instance().addMapLayer(lyr)
        return lyr

    def _runFixInvalidGeometries(self, lyr):
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        return processing.run(
            "dsgtools:identifyandfixinvalidgeometries",
            {
                "INPUT": lyr,
                "SELECTED": False,
                "IGNORE_CLOSED": False,
                "TYPE": True,
                "FLAGS": "memory:",
            },
            None,
            QgsProcessingFeedback(),
            context,
        )["FLAGS"]

    def test_identifyandfixinvalidgeometries_fix_input(self):
        """
        TYPE=True must fix what make_valid can fix, keep the flag of what it
        cannot fix, flag each feature the fix split into more than one feature
        and each part below the minimum area, and leave valid geometries
        untouched, whether or not the layer is in edit mode.
        """
        square = "Polygon((-44.98 -23, -44.97 -23, -44.97 -22.99, -44.98 -22.99, -44.98 -23))"
        bowtie = "Polygon((-45 -23, -44.99 -22.99, -44.99 -23, -45 -22.99, -45 -23))"
        bowtieAndSquare = (
            "MultiPolygon(((-45 -23, -44.99 -22.99, -44.99 -23, -45 -22.99, -45 -23)),"
            "((-44.98 -23, -44.97 -23, -44.97 -22.99, -44.98 -22.99, -44.98 -23)))"
        )
        validMulti = (
            "MultiPolygon(((-44.96 -23, -44.95 -23, -44.95 -22.99, -44.96 -22.99,"
            " -44.96 -23)))"
        )
        selfCrossingLine = "LineString(-45 -23, -44.99 -22.99, -44.99 -23, -45 -22.99)"
        # bowtie with a lobe of about 0.01 m2, below the minimum part area
        sliverBowtie = (
            "Polygon((-44.92 -23, -44.82 -23, -44.82 -22.9, -44.919999 -23.000001,"
            " -44.92 -23))"
        )

        def splitFlags(flags, featid, msg):
            reasons = [
                f["reason"] for f in flags.getFeatures() if str(f["featid"]) == featid
            ]
            self.assertEqual(len(reasons), flags.featureCount(), msg)
            return reasons

        layers = []
        try:
            for editing in (False, True):
                polygons = self._memoryLayerForFixTest(
                    "Polygon?crs=EPSG:4674&field=nome:string",
                    "fix_polygons",
                    [(bowtie, "bowtie"), (square, "square")],
                )
                multi = self._memoryLayerForFixTest(
                    "MultiPolygon?crs=EPSG:4674&field=nome:string",
                    "fix_multipolygons",
                    [(bowtieAndSquare, "bowtie_and_square"), (validMulti, "valid")],
                )
                lines = self._memoryLayerForFixTest(
                    "LineString?crs=EPSG:4674&field=nome:string",
                    "fix_lines",
                    [(selfCrossingLine, "self_crossing")],
                )
                slivers = self._memoryLayerForFixTest(
                    "Polygon?crs=EPSG:4674&field=nome:string",
                    "fix_slivers",
                    [(sliverBowtie, "sliver_bowtie")],
                )
                layers += [polygons, multi, lines, slivers]
                if editing:
                    for lyr in (polygons, multi, lines, slivers):
                        lyr.startEditing()
                untouched = {
                    lyr.name(): {
                        f["nome"]: f.geometry().asWkt()
                        for f in lyr.getFeatures()
                        if f["nome"] in ("square", "valid", "self_crossing")
                    }
                    for lyr in (polygons, multi, lines)
                }
                msg = "editing={0}".format(editing)

                bowtieId = str(
                    next(
                        f.id() for f in polygons.getFeatures() if f["nome"] == "bowtie"
                    )
                )
                flags = self._runFixInvalidGeometries(polygons)
                # the only flag is the split of the bowtie, with its id
                self.assertEqual(flags.featureCount(), 1, msg)
                reasons = splitFlags(flags, bowtieId, msg)
                self.assertIn("split the geometry into 2 features", reasons[0], msg)
                feats = list(polygons.getFeatures())
                # the bowtie becomes two triangles; the square stays as it is
                self.assertEqual(len(feats), 3, msg)
                self.assertTrue(all(f.geometry().isGeosValid() for f in feats), msg)
                self.assertAlmostEqual(
                    sum(f.geometry().area() for f in feats), 1.5e-4, places=10
                )
                self.assertEqual([f["nome"] for f in feats].count("bowtie"), 2, msg)

                multiId = str(
                    next(
                        f.id()
                        for f in multi.getFeatures()
                        if f["nome"] == "bowtie_and_square"
                    )
                )
                flags = self._runFixInvalidGeometries(multi)
                self.assertEqual(flags.featureCount(), 1, msg)
                reasons = splitFlags(flags, multiId, msg)
                self.assertIn("split the geometry into 3 features", reasons[0], msg)
                feats = list(multi.getFeatures())
                self.assertTrue(all(f.geometry().isGeosValid() for f in feats), msg)
                self.assertAlmostEqual(
                    sum(f.geometry().area() for f in feats), 2.5e-4, places=10
                )

                # make_valid does not change a valid, non simple line: nothing
                # is fixed and the original flag must be kept
                flags = self._runFixInvalidGeometries(lines)
                self.assertEqual(flags.featureCount(), 1, msg)
                self.assertEqual(lines.featureCount(), 1, msg)

                # the sliver bowtie: the split and the lobe below the minimum
                # area are flagged once each, with the source id. When the
                # lobe is the part that keeps the feature (the order of the
                # parts is not fixed), both reasons share one flag point
                sliverId = str(next(slivers.getFeatures()).id())
                flags = self._runFixInvalidGeometries(slivers)
                self.assertIn(flags.featureCount(), (1, 2), msg)
                reasons = "".join(splitFlags(flags, sliverId, msg))
                self.assertEqual(
                    reasons.count("split the geometry into 2 features"), 1, msg
                )
                self.assertEqual(reasons.count("below the minimum"), 1, msg)
                self.assertEqual(slivers.featureCount(), 2, msg)
                self.assertTrue(
                    all(f.geometry().isGeosValid() for f in slivers.getFeatures()), msg
                )

                for lyr in (polygons, multi, lines):
                    current = {
                        f["nome"]: f.geometry().asWkt()
                        for f in lyr.getFeatures()
                        if f["nome"] in untouched[lyr.name()]
                    }
                    self.assertEqual(current, untouched[lyr.name()], msg)
        finally:
            for lyr in layers:
                if lyr.isEditable():
                    lyr.rollBack()
                QgsProject.instance().removeMapLayer(lyr.id())

    def test_identifyduplicatedfeatures(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyduplicatedfeatures"), ""
        )

    def test_identifyduplicatedgeometries(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyduplicatedgeometries"), ""
        )

    def test_identifyduplicatedlinesoncoverage(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyduplicatedlinesoncoverage"), ""
        )

    def test_identifyduplicatedpointsoncoverage(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyduplicatedpointsoncoverage"), ""
        )

    def test_identifysmalllines(self):
        self.assertEqual(self.runAlgorithmCheck("dsgtools:identifysmalllines"), "")

    def test_identifyduplicatedpolygonsoncoverage(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyduplicatedpolygonsoncoverage"), ""
        )

    def test_identifysmallpolygons(self):
        self.assertEqual(self.runAlgorithmCheck("dsgtools:identifysmallpolygons"), "")

    def comparePointLayersAsSets(self, output, expected, distTol=1e-5):
        """
        Compares two point layers as sets of points, regardless of feature order,
        feature ids and attributes.
        :param output: (QgsVectorLayer) layer to be checked.
        :param expected: (QgsVectorLayer) layer to be used as reference.
        :param distTol: (float) maximum distance for two points to match.
        :return: (str) message containing the differences ("" if none).
        """
        if not isinstance(output, QgsVectorLayer) or not output.isValid():
            return "Output is not a valid vector layer."
        if not isinstance(expected, QgsVectorLayer) or not expected.isValid():
            return "No valid expected output registered for the test."
        unmatched = [f.geometry().asPoint() for f in output.getFeatures()]
        missing = []
        for feat in expected.getFeatures():
            point = feat.geometry().asPoint()
            idx = next(
                (i for i, p in enumerate(unmatched) if p.distance(point) <= distTol),
                None,
            )
            if idx is None:
                missing.append(point)
            else:
                unmatched.pop(idx)
        if not missing and not unmatched:
            return ""
        fmt = lambda pts: ", ".join(
            "({0:.4f} {1:.4f})".format(p.x(), p.y()) for p in pts
        )
        return "Missing points: [{0}]. Exceeding points: [{1}].".format(
            fmt(missing), fmt(unmatched)
        )

    def test_identifydangles(self):
        # A ordem das pontas não é contrato do identifydangles (sai da iteração de um
        # set de WKB), e a do esperado, gravado pelo algoritmo anterior à
        # refatoração 4a563fa3, é outra: mesmo com as 53 pontas certas, só 1 casa
        # por id.
        # A comparação por id do runAlgorithmCheck reprova a saída certa, e a aproximada não
        # serve a ponto (área zero). Compara-se o conjunto de pontos. O campo reason
        # fica de fora porque o esperado traz o nome antigo da camada
        # (hid_trecho_drenagem_l).
        algName = "dsgtools:identifydangles"
        parameters = self.algorithmParameters(algName)
        self.assertTrue(parameters)
        for i, param in enumerate(parameters):
            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            output = self.runAlg(algName, param, context=context)
            if isinstance(output, str):
                output = context.getMapLayer(output)
            expected = self.expectedOutput(algName, i + 1)
            self.assertEqual(
                self.comparePointLayersAsSets(output, expected),
                "",
                "Test #{0} for '{1}' has failed.".format(i + 1, algName),
            )

    def test_identifydangles_ponta_no_filtro(self):
        """
        Na camada de fronteira, a ponta que toca uma feição de filtro está ligada,
        mesmo com outra feição da entrada ou um segundo filtro no raio. Ponta livre
        e ponta perto de um filtro sem tocar continuam soltas. Fora da camada de
        fronteira (só quase-encontro) o resultado não muda.
        """
        import math

        lat = -30.0
        my = 1 / 110852.4  # grau por metro na latitude
        mx = 1 / (111320.0 * math.cos(math.radians(abs(lat))))  # na longitude

        def layer(name, geomType, wktList):
            lyr = QgsVectorLayer("{0}?crs=EPSG:4674".format(geomType), name, "memory")
            feats = []
            for wkt in wktList:
                feat = QgsFeature(lyr.fields())
                feat.setGeometry(QgsGeometry.fromWkt(wkt))
                feats.append(feat)
            lyr.dataProvider().addFeatures(feats)
            lyr.updateExtents()
            return lyr

        def line(*pts):
            return "LineString ({0})".format(
                ", ".join("{0:.10f} {1:.10f}".format(x, y) for x, y in pts)
            )

        drainages, dams, waterBodyLines, waterBodyPolygons = [], [], [], []
        cases = {}

        def network(x, y):
            drainages.append(line((x - 100 * mx, y), (x, y)))
            drainages.append(line((x, y), (x + 100 * mx, y)))

        # ponta na barragem; trecho de 3 m, a rede da outra ponta fica no raio
        x, y = -51.00, lat
        network(x, y)
        drainages.append(line((x, y), (x, y + 3 * my)))
        dams.append(line((x - 50 * mx, y + 3 * my), (x + 50 * mx, y + 3 * my)))
        cases["toca filtro, entrada no raio"] = ((x, y + 3 * my), False)
        # ponta na barragem; delimitador de massa d'água a 5 m, sem tocar
        x, y = -51.10, lat
        network(x, y)
        drainages.append(line((x, y), (x, y + 50 * my)))
        dams.append(line((x - 50 * mx, y + 50 * my), (x + 50 * mx, y + 50 * my)))
        waterBodyLines.append(
            line((x - 50 * mx, y + 55 * my), (x + 50 * mx, y + 55 * my))
        )
        cases["toca um filtro, segundo filtro no raio"] = ((x, y + 50 * my), False)
        # ponta na fronteira do polígono de filtro; outra drenagem a 5 m
        x, y = -51.25, lat
        network(x, y)
        drainages.append(line((x, y), (x, y + 50 * my)))
        drainages.append(line((x + 5 * mx, y + 30 * my), (x + 5 * mx, y + 49 * my)))
        y0 = y + 50 * my
        waterBodyPolygons.append(
            "Polygon (({0:.10f} {1:.10f}, {2:.10f} {1:.10f}, {2:.10f} {3:.10f}, "
            "{0:.10f} {3:.10f}, {0:.10f} {1:.10f}))".format(
                x - 0.0005, y0, x + 0.0005, y0 + 0.001
            )
        )
        cases["toca fronteira do polígono, entrada no raio"] = ((x, y0), False)
        # ponta livre
        x, y = -51.15, lat
        network(x, y)
        drainages.append(line((x, y), (x, y + 50 * my)))
        cases["ponta livre"] = ((x, y + 50 * my), True)
        # ponta a 5 m da barragem, sem tocar
        x, y = -51.20, lat
        network(x, y)
        drainages.append(line((x, y), (x, y + 50 * my)))
        dams.append(line((x - 50 * mx, y + 55 * my), (x + 50 * mx, y + 55 * my)))
        cases["ponta a 5 m do filtro, sem tocar"] = ((x, y + 50 * my), True)

        inputLyr = layer("elemnat_trecho_drenagem_l", "LineString", drainages)
        lineFilters = [
            layer("infra_barragem_l", "LineString", dams),
            layer("delimitador_massa_dagua_l", "LineString", waterBodyLines),
        ]
        polygonFilters = [layer("cobter_massa_dagua_a", "Polygon", waterBodyPolygons)]

        def flagged(inputIsBoundaryLayer):
            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            output = self.runAlg(
                "dsgtools:identifydangles",
                {
                    "INPUT": inputLyr,
                    "SELECTED": False,
                    "INPUT_IS_BOUDARY_LAYER": inputIsBoundaryLayer,
                    "TOLERANCE": 0.0001,
                    "LINEFILTERLAYERS": lineFilters,
                    "POLYGONFILTERLAYERS": polygonFilters,
                    "IGNORE_DANGLES_ON_UNSEGMENTED_LINES": False,
                    "FLAGS": "memory:",
                },
                context=context,
            )
            if isinstance(output, str):
                output = context.getMapLayer(output)
            points = [f.geometry().asPoint() for f in output.getFeatures()]
            return {
                name: any(
                    abs(p.x() - cx) < 1e-9 and abs(p.y() - cy) < 1e-9 for p in points
                )
                for name, ((cx, cy), _) in cases.items()
            }

        self.assertEqual(
            flagged(True), {name: isDangle for name, (_, isDangle) in cases.items()}
        )
        # sem camada de fronteira o algoritmo aponta quase-encontro, e o
        # comportamento não mudou: entrada ou segundo filtro no raio sem tocar
        # ainda apontam a ponta; a ponta livre, longe de tudo, não.
        self.assertEqual(
            flagged(False),
            {
                "toca filtro, entrada no raio": True,
                "toca um filtro, segundo filtro no raio": True,
                "toca fronteira do polígono, entrada no raio": True,
                "ponta livre": False,
                "ponta a 5 m do filtro, sem tocar": True,
            },
        )

    def fixDrainageFlow(self, drainages, sinks, runFlowCheck, fixed=()):
        """
        Roda o fixdrainageflowalgorithm sobre trechos dados pelos vértices, em
        milésimos de grau. Devolve os trechos virados, pela posição na lista, e os
        pontos apontados, com o motivo.
        """

        def layer(geomType, field, rows):
            uri = "{0}?crs=EPSG:4674&field={1}:integer".format(geomType, field)
            lyr = QgsVectorLayer(uri, field, "memory")
            feats = []
            for pts, value in rows:
                feat = QgsFeature(lyr.fields())
                coords = ", ".join(
                    "{0:.7f} {1:.7f}".format(-51 + x / 1000, -30 + y / 1000)
                    for x, y in pts
                )
                if geomType == "Polygon":
                    coords = "({0})".format(coords)
                wkt = "{0} ({1})".format(geomType, coords)
                feat.setGeometry(QgsGeometry.fromWkt(wkt))
                feat.setAttributes([value])
                feats.append(feat)
            lyr.dataProvider().addFeatures(feats)
            lyr.updateExtents()
            return lyr

        network = layer(
            "LineString",
            "direcao_fixada",
            [(pts, 1 if i in fixed else 2) for i, pts in enumerate(drainages)],
        )
        start = {f.id(): f.geometry().asPolyline()[0] for f in network.getFeatures()}
        bounds = [(-1, -1), (99, -1), (99, 99), (-1, 99), (-1, -1)]
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        output = processing.run(
            "dsgtools:fixdrainageflowalgorithm",
            {
                "NETWORK_LAYER": network,
                "NETWORK_FILTER_EXPRESSION": '"direcao_fixada" = 1',
                "SINK_AND_SPILLWAY_LAYER": layer(
                    "Point", "tipo", [([pt], 3) for pt in sinks]
                ),
                "SINK_FILTER_EXPRESSION": '"tipo" in (3,4)',
                "SPILLWAY_FILTER_EXPRESSION": '"tipo" in (5)',
                "WATER_BODY_LAYER": layer("Polygon", "tipo", []),
                "WATER_BODY_WITH_FLOW_FILTER_EXPRESSION": '"tipo" in (1,2,9,10)',
                "WATER_BODY_WITHOUT_FLOW_FILTER_EXPRESSION": '"tipo" in (6,7,11,12)',
                "OCEAN_FILTER_EXPRESSION": '"tipo" in (3,4,5)',
                "GEOGRAPHIC_BOUNDS_LAYER": layer("Polygon", "tipo", [(bounds, 1)]),
                "RUN_FLOW_CHECK": runFlowCheck,
                "RUN_LOOP_CHECK": False,
                "POINT_FLAGS": "memory:",
                "LINE_FLAGS": "memory:",
                "POLYGON_FLAGS": "memory:",
            },
            context=context,
        )
        flags = output["POINT_FLAGS"]
        if isinstance(flags, str):
            flags = context.getMapLayer(flags)
        flipped = [
            i
            for i, f in enumerate(sorted(network.getFeatures(), key=lambda x: x.id()))
            if f.geometry().asPolyline()[0] != start[f.id()]
        ]
        points = [
            (
                round((f.geometry().asPoint().x() + 51) * 1000),
                round((f.geometry().asPoint().y() + 30) * 1000),
                f["reason"],
            )
            for f in flags.getFeatures()
        ]
        return flipped, points

    def test_fixdrainageflow_no_com_quatro_trechos(self):
        """
        O nó com mais de 3 trechos é apontado, uma vez, e não impede o
        direcionamento, nem dos trechos dele nem do resto da rede.
        """
        drainages = [
            [(5, 5), (1, 5)],
            [(5, 1), (5, 5)],
            [(5, 9), (5, 5)],
            [(5, 5), (9, 5)],
            # outra rede, sem nó de 4 trechos
            [(23, 5), (21, 5)],
            [(23, 5), (25, 5)],
            # o trecho fechado chega duas vezes ao nó
            [(43, 5), (41, 5)],
            [(43, 5), (42, 7), (44, 7), (43, 5)],
            [(43, 5), (45, 5)],
        ]
        for runFlowCheck in (False, True):
            with self.subTest(runFlowCheck=runFlowCheck):
                flipped, points = self.fixDrainageFlow(
                    drainages, [(9, 5), (25, 5), (45, 5)], runFlowCheck
                )
                self.assertEqual(flipped, [0, 4, 6])
                atNodes = [(x, y) for x, y, r in points if "more than 3" in r]
                self.assertEqual(sorted(atNodes), [(5, 5), (43, 5)])

    def test_fixdrainageflow_bracos_de_ilha(self):
        """
        Dois trechos que ligam os mesmos nós saem no mesmo sentido, qualquer que
        seja o sentido e a ordem em que estão; o que tem o sentido fixado não vira.
        """

        def island(up, down):
            arms = [[(3, 5), (4, 7), (6, 5)], [(3, 5), (4, 3), (6, 5)]]
            arms = [
                list(reversed(arm)) if reverse else arm
                for arm, reverse in zip(arms, (up, down))
            ]
            return [[(1, 5), (3, 5)], *arms, [(8, 5), (6, 5)]]

        for up, down, expected in (
            (False, False, [3]),
            (True, False, [1, 3]),
            (False, True, [2, 3]),
            (True, True, [1, 2, 3]),
        ):
            with self.subTest(up=up, down=down):
                flipped, _ = self.fixDrainageFlow(island(up, down), [(8, 5)], False)
                self.assertEqual(flipped, expected)
        with self.subTest("um braço fixado"):
            for fixed in (1, 2):
                flipped, _ = self.fixDrainageFlow(
                    island(fixed == 2, fixed == 1), [(8, 5)], False, fixed=[fixed]
                )
                self.assertEqual(flipped, [3 - fixed, 3])
        with self.subTest("os dois braços fixados, um contra o outro"):
            flipped, _ = self.fixDrainageFlow(
                island(True, False), [(8, 5)], False, fixed=[1, 2]
            )
            self.assertEqual(flipped, [3])

    def test_identifydangles_ponta_ligada_a_entrada(self):
        """
        Na camada de fronteira, a ponta que toca outra feição da entrada, inclusive no
        interior dela, está ligada, mesmo com um filtro no raio: o ramal curto que sai
        do meio da ferrovia e acaba na via (filtro) não é solto. Ponta livre e ponta a
        5 m do filtro, sem tocar nada, continuam soltas. Fora da camada de fronteira o
        resultado não muda. Cenário do Orto 2.5, com IGNORE_DANGLES_ON_UNSEGMENTED_LINES
        ligado como o identifysmallfirstorderdangles o chama.
        """
        my = 1 / 110852.4  # grau por metro na latitude
        y, branch = -30.02, 3e-05  # ramal de cerca de 3,3 m

        def layer(name, lines):
            lyr = QgsVectorLayer("LineString?crs=EPSG:4674", name, "memory")
            feats = []
            for pts in lines:
                feat = QgsFeature(lyr.fields())
                feat.setGeometry(
                    QgsGeometry.fromWkt(
                        "LineString ({0})".format(
                            ", ".join(
                                "{0:.10f} {1:.10f}".format(px, py) for px, py in pts
                            )
                        )
                    )
                )
                feats.append(feat)
            lyr.dataProvider().addFeatures(feats)
            lyr.updateExtents()
            return lyr

        railways = layer(
            "infra_ferrovia_l",
            [
                # principal partida em x=-51.23, onde o F4 sai de um ponto que é
                # extremidade de três linhas
                ((-51.24, y), (-51.23, y)),
                ((-51.23, y), (-51.21, y)),
                ((-51.238, y), (-51.238, y + branch)),  # F1, ponta livre
                ((-51.225, y), (-51.225, y + branch)),  # F2, acaba na via R1
                ((-51.23, y), (-51.23, y + branch)),  # F4, acaba na via R3
                ((-51.22, y), (-51.22, y + branch)),  # F5, acaba a 5 m da via R5
            ],
        )
        roads = layer(
            "infra_via_deslocamento_l",
            [
                ((-51.225, y + branch), (-51.225, -30.005)),  # R1
                ((-51.23, y + branch), (-51.23, -30.005)),  # R3
                ((-51.22, y + branch + 5 * my), (-51.22, -30.005)),  # R5
            ],
        )
        cases = {
            "F1 ponta livre": (-51.238, y + branch),
            "F2 ponta no interior da principal, via a 3,3 m": (-51.225, y),
            "F2 ponta na via": (-51.225, y + branch),
            "F4 ponta no vértice partilhado": (-51.23, y),
            "F4 ponta na via": (-51.23, y + branch),
            "F5 ponta a 5 m da via, sem tocar": (-51.22, y + branch),
            "F5 ponta no interior da principal, via a 8,3 m": (-51.22, y),
        }

        def run(algName, parameters):
            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            output = self.runAlg(
                algName, dict(parameters, FLAGS="memory:"), context=context
            )
            return context.getMapLayer(output) if isinstance(output, str) else output

        def flagged(inputIsBoundaryLayer):
            output = run(
                "dsgtools:identifydangles",
                {
                    "INPUT": railways,
                    "SELECTED": False,
                    "INPUT_IS_BOUDARY_LAYER": inputIsBoundaryLayer,
                    "TOLERANCE": 0.0001,
                    "LINEFILTERLAYERS": [roads],
                    "POLYGONFILTERLAYERS": [],
                    "IGNORE_DANGLES_ON_UNSEGMENTED_LINES": True,
                },
            )
            points = [f.geometry().asPoint() for f in output.getFeatures()]
            return {
                name: any(
                    abs(p.x() - cx) < 1e-9 and abs(p.y() - cy) < 1e-9 for p in points
                )
                for name, (cx, cy) in cases.items()
            }

        self.assertEqual(
            flagged(True),
            {
                "F1 ponta livre": True,
                "F2 ponta no interior da principal, via a 3,3 m": False,
                "F2 ponta na via": False,
                "F4 ponta no vértice partilhado": False,
                "F4 ponta na via": False,
                "F5 ponta a 5 m da via, sem tocar": True,
                "F5 ponta no interior da principal, via a 8,3 m": False,
            },
        )
        # sem camada de fronteira o algoritmo aponta quase-encontro, e o
        # comportamento não mudou: a via no raio aponta a ponta, toque ela ou não.
        self.assertEqual(
            flagged(False),
            {
                "F1 ponta livre": True,
                "F2 ponta no interior da principal, via a 3,3 m": True,
                "F2 ponta na via": True,
                "F4 ponta no vértice partilhado": False,
                "F4 ponta na via": True,
                "F5 ponta a 5 m da via, sem tocar": True,
                "F5 ponta no interior da principal, via a 8,3 m": True,
            },
        )
        # o caminho de produção: o ramal ligado à rede e à via não é ponta solta
        # pequena; o de ponta livre e o que para a 5 m da via continuam.
        output = run(
            "dsgtools:identifysmallfirstorderdangles",
            {
                "INPUT": railways,
                "SELECTED": False,
                "MIN_LENGTH": 5e-05,
                "SEARCH_RADIUS": 0.0001,
                "LINEFILTERLAYERS": [roads],
                "POLYGONFILTERLAYERS": [],
                "GEOGRAPHIC_BOUNDARY": None,
            },
        )
        self.assertEqual(
            sorted(
                round(f.geometry().vertexAt(0).x(), 4) for f in output.getFeatures()
            ),
            [-51.238, -51.22],
        )

    def test_identifyunsharedvertexonintersectionsalgorithm(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:identifyunsharedvertexonintersectionsalgorithm"
            ),
            "",
        )

    # def test_identifyvertexnearedges(self):
    #     self.assertEqual(
    #         self.runAlgorithmCheck(
    #             "dsgtools:identifyvertexnearedges",
    #             addControlKey=True,
    #             multipleOutputs=True
    #         ), ""
    #     )

    # def test_overlayelementswithareas(self):
    #     self.assertEqual(
    #         self.runAlgorithmCheck("dsgtools:overlayelementswithareas"), ""
    #     )

    def test_deaggregategeometries(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:deaggregategeometries", addControlKey=True
            ),
            "",
        )

    def test_dissolvepolygonswithsameattributes(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:dissolvepolygonswithsameattributes", addControlKey=True
            ),
            "",
        )

    def test_removeemptyandupdate(self):
        self.assertEqual(self.runAlgorithmCheck("dsgtools:removeemptyandupdate"), "")

    def test_snaplayeronlayer(self):
        self.assertEqual(self.runAlgorithmCheck("dsgtools:snaplayeronlayer"), "")

    def test_adjustnetworkconnectivity(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:adjustnetworkconnectivity"), ""
        )

    def test_unbuildpolygonsalgorithm(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:unbuildpolygonsalgorithm",
                multipleOutputs=True,
                attributeBlackList=["path"],
                addControlKey=True,
            ),
            "",
        )

    def test_buildpolygonsfromcenterpointsandboundariesalgorithm(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:buildpolygonsfromcenterpointsandboundariesalgorithm",
                multipleOutputs=True,
                addControlKey=True,
            ),
            "",
        )

    def test_topologicaldouglaspeuckerlinesimplification(self):
        self.skipUnlessGrass()
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:topologicaldouglaspeuckerlinesimplification",
                multipleOutputs=True,
                addControlKey=True,
            ),
            "",
        )

    def test_topologicaldouglaspeuckerareasimplification(self):
        self.skipUnlessGrass()
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:topologicaldouglaspeuckerareasimplification",
                multipleOutputs=True,
                addControlKey=True,
            ),
            "",
        )

    def test_enforceattributerulesalgorithm(self):
        """Tests for Enforce Attribute Rules algorithm"""

        proj = QgsProject.instance()
        idsToSelect = [0, 3]
        testsParams = self.algorithmParameters(
            "dsgtools:enforceattributerulesalgorithm"
        )
        # this algorithm, specifically has to set layers Context-reading ready
        layers = self.loadTestingDataset("geojson", "enforce_attribute_rules")

        layers = {l.split("-")[-1]: vl for l, vl in layers.items()}

        for parameters in testsParams:
            for key, values in parameters["RULES_SET"].items():
                if isinstance(layers, list):
                    vl = layers[0]
                    proj.addMapLayer(vl)
                    if parameters["SELECTED"]:
                        vl.selectByIds(idsToSelect)
                else:
                    vl = layers[values["layerField"][0]]
                    proj.addMapLayer(vl)
                    if parameters["SELECTED"]:
                        vl.selectByIds(idsToSelect)

        msg = self.runAlgorithmCheck(
            "dsgtools:enforceattributerulesalgorithm",
            multipleOutputs=True,
            addControlKey=True,
        )

        del self.datasets["geojson:enforce_attribute_rules"]
        self.clearProject()
        self.assertEqual(msg, "")

    def test_identifypolygonsliver(self):
        """Tests for Polygon Sliver Algorithm"""
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:identifypolygonsliver", addControlKey=True
            ),
            "",
        )

    def test_enforcespatialrules(self):
        """Tests for Enforce Spatial Rules algorithm"""
        # this algo uses layers read from canvas using their names as inputs
        # hence it needs to be loaded to project's canvas
        proj = QgsProject.instance()
        proj.clear()
        crs = proj.crs()
        proj.setCrs(QgsCoordinateReferenceSystem(4326))
        layers = self.loadTestingDataset("geojson", "spatial_rules_alg")
        for l, vl in layers.items():
            # vl = layers[l]
            # vl.setName(l)
            proj.addMapLayer(layers[l])
        msg = self.runAlgorithmCheck(
            "dsgtools:enforcespatialrules", multipleOutputs=True, addControlKey=True
        )
        # since layers were manually removed, cache is going to refer to
        # non-existing layers
        del self.datasets["geojson:spatial_rules_alg"]
        proj.clear()
        if crs and crs.isValid():
            proj.setCrs(crs)
        self.assertEqual(msg, "")

    def test_identifypolygonsliver(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:identifypolygonsliver", addControlKey=True
            ),
            "",
        )


def run_all(filterString=None):
    """Default function that is called by the runner if nothing else is specified"""
    filterString = "test_" if filterString is None else filterString
    suite = unittest.TestSuite()
    suite.addTests(unittest.makeSuite(Tester, filterString))
    unittest.TextTestRunner(verbosity=3, stream=sys.stdout).run(suite)
