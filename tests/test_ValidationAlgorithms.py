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
from collections import Counter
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
    QgsPointXY,
    QgsSpatialIndex,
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
        geojsonPaths = os.path.join(self.CURRENT_PATH, "testing_datasets", "GeoJSON")
        datasets = {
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
                "identify_dangles": os.path.join(geojsonPaths, "identify_dangles"),
                "identify_loops": os.path.join(geojsonPaths, "identify_loops"),
                "fix_drainage_flow": os.path.join(geojsonPaths, "fix_drainage_flow"),
                "merge_lines_test_1": os.path.join(
                    geojsonPaths, "merge_lines", "test_1"
                ),
            },
        }
        # switch-case for dataset reading
        funcs = {
            "geojson": lambda ds: self.readGeojson(datasets["geojson"][ds]),
        }
        # recortes pequenos, uma pasta por algoritmo em casos_validacao/
        if dataset.startswith("casos_validacao/"):
            datasets["geojson"][dataset] = os.path.join(
                geojsonPaths, *dataset.split("/")
            )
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
                        "geojson",
                        "casos_validacao/identifyduplicatedfeatures",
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
                        "geojson",
                        "casos_validacao/identifyoutofboundsangles",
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
                        "geojson",
                        "casos_validacao/identifyoutofboundsanglesincoverage",
                        ["cb_hid_trecho_drenagem_l"],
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
            "dsgtools:identifyandfixinvalidgeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works. This test does not check fixes!",
                    "FLAGS": "memory:",
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/identifyandfixinvalidgeometries",
                        ["cb_veg_campo_a"],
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
                        "geojson",
                        "casos_validacao/identifyduplicatedgeometries",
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
                        "geojson",
                        "casos_validacao/identifyduplicatedlinesoncoverage",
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
                        "geojson",
                        "casos_validacao/identifysmalllines",
                        ["cb_hid_trecho_drenagem_l"],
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
                        "geojson",
                        "casos_validacao/identifyduplicatedpolygonsoncoverage",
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
                        "geojson",
                        "casos_validacao/identifysmallpolygons",
                        ["cb_veg_campo_a"],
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
                        "geojson",
                        "casos_validacao/identifydangles",
                        ["cb_hid_trecho_drenagem_l"],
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
                        "geojson",
                        "casos_validacao/identifyduplicatedpointsoncoverage",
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
                        "geojson", "casos_validacao/identifyoverlaps", ["cb_hid_ilha_a"]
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
                        "geojson",
                        "casos_validacao/removeduplicatedfeatures",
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
                        "geojson",
                        "casos_validacao/removeduplicatedgeometries",
                        ["cb_rel_ponto_cotado_altimetrico_p"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:removesmalllines": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/removesmalllines",
                        ["cb_hid_trecho_drenagem_l"],
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 5,
                }
            ],
            "dsgtools:removesmallpolygons": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/removesmallpolygons",
                        ["cb_veg_campo_a"],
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
                        "geojson",
                        "casos_validacao/overlayelementswithareas",
                        ["camada_linha_1"],
                    )[0],
                    "OVERLAY": self.getInputLayers(
                        "geojson",
                        "casos_validacao/overlayelementswithareas",
                        ["camada_poligono_1"],
                    )[0],
                    "SELECTED": False,
                    "SELECTED_OVERLAY": False,
                }
            ],
            "dsgtools:deaggregategeometries": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/deaggregategeometries",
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
                        "geojson",
                        "casos_validacao/dissolvepolygonswithsameattributes",
                        ["camada_poligono_1"],
                    )[0],
                    "MIN_AREA": None,
                    "SELECTED": False,
                }
            ],
            "dsgtools:removeemptyandupdate": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/removeemptyandupdate",
                        ["camada_linha_2"],
                    )[0],
                    "SELECTED": False,
                }
            ],
            "dsgtools:snaplayeronlayer": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "BEHAVIOR": 0,
                    "INPUT": self.getInputLayers(
                        "geojson",
                        "casos_validacao/snaplayeronlayer",
                        ["camada_poligono_1"],
                    )[0],
                    "REFERENCE_LAYER": self.getInputLayers(
                        "geojson",
                        "casos_validacao/snaplayeronlayer",
                        ["camada_poligono_2"],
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
                        "geojson",
                        "casos_validacao/adjustnetworkconnectivity",
                        ["cb_hid_trecho_drenagem_l"],
                    )[0],
                    "SELECTED": False,
                    "TOLERANCE": 2,
                }
            ],
            "dsgtools:identifyunsharedvertexonintersectionsalgorithm": lambda: [
                {
                    "__comment": "'Normal' test: checks if it works.",
                    "INPUT_LINES": self.getInputLayers(
                        "geojson",
                        "casos_validacao/identifyunsharedvertexonintersectionsalgorithm",
                        ["line_input"],
                    )[0],
                    "INPUT_POLYGONS": self.getInputLayers(
                        "geojson",
                        "casos_validacao/identifyunsharedvertexonintersectionsalgorithm",
                        ["polygon_input"],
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
    def sameGeometry(testGeom, refGeom):
        """
        Mesma geometria, com folga de 1e-9 para o ruído de ponto flutuante:
        versões do GEOS diferentes (QGIS 4.2 e 4.4) devolvem a mesma linha com
        coordenadas que diferem na 16ª casa.
        """
        if testGeom.isGeosEqual(refGeom) or testGeom.equals(refGeom):
            return True
        if testGeom.isEmpty() or refGeom.isEmpty():
            return False
        return (
            testGeom.type() == refGeom.type()
            and testGeom.hausdorffDistance(refGeom) <= 1e-9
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
                if not Tester.sameGeometry(testFeat.geometry(), refFeat.geometry()):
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

    def test_identifydangles_drenagem_2022(self):
        """
        Dados e saídas esperadas da refatoração 4a563fa3 (2022): rio com a
        massa d'água como filtro de linha (o contorno) e de polígono, com e
        sem ignorar as pontas em linhas não segmentadas. A terceira saída da
        pasta, saida_esperada_boundary, não é reproduzida por nenhuma
        combinação de parâmetros e fica de fora.
        """
        camadas = self.loadTestingDataset("geojson", "identify_dangles")
        casos = {
            False: "saida_esperada_considera_segmentados",
            True: "saida_esperada_drenagem_ignora_segmentados",
        }
        for ignora, esperado in casos.items():
            with self.subTest(ignora_nao_segmentadas=ignora):
                context = QgsProcessingContext()
                context.setProject(QgsProject.instance())
                saida = self.runAlg(
                    "dsgtools:identifydangles",
                    {
                        "INPUT": camadas["river"],
                        "SELECTED": False,
                        "INPUT_IS_BOUDARY_LAYER": False,
                        "TOLERANCE": 0.0001,
                        "LINEFILTERLAYERS": [camadas["water_body_boundary"]],
                        "POLYGONFILTERLAYERS": [camadas["water_body"]],
                        "IGNORE_DANGLES_ON_UNSEGMENTED_LINES": ignora,
                        "GEOGRAPHIC_BOUNDARY": None,
                        "FLAGS": "memory:",
                    },
                    QgsProcessingFeedback(),
                    context,
                )
                self.assertEqual(
                    self.comparePointLayersAsSets(saida, camadas[esperado]), ""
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

    @staticmethod
    def pontasSoltasPerto(camada, tolerancia):
        """Pontas de linha a distância (0, tolerancia] de outra feição."""
        geometrias = {f.id(): f.geometry() for f in camada.getFeatures()}
        indice = QgsSpatialIndex(camada.getFeatures())
        soltas = 0
        for fid, geometria in geometrias.items():
            partes = (
                geometria.asMultiPolyline()
                if geometria.isMultipart()
                else [geometria.asPolyline()]
            )
            for ponta in (partes[0][0], partes[-1][-1]):
                ponto = QgsGeometry.fromPointXY(ponta)
                caixa = ponto.buffer(tolerancia * 1.5, 4).boundingBox()
                distancias = [
                    geometrias[outro].distance(ponto)
                    for outro in indice.intersects(caixa)
                    if outro != fid
                ]
                if distancias and 0 < min(distancias) <= tolerancia:
                    soltas += 1
        return soltas

    def rodarAdjustNetworkConnectivity(self):
        parametros = self.algorithmParameters("dsgtools:adjustnetworkconnectivity")[0]
        parametros.pop("__comment", None)
        entrada = parametros["INPUT"]
        antes = {
            "soltas": self.pontasSoltasPerto(entrada, parametros["TOLERANCE"]),
            "comprimento": sum(f.geometry().length() for f in entrada.getFeatures()),
        }
        self.runAlg(
            "dsgtools:adjustnetworkconnectivity",
            parametros,
            context=self.contextoComCamadasNoProjeto(entrada),
        )
        return entrada, parametros["TOLERANCE"], antes

    def test_adjustnetworkconnectivity(self):
        """
        Edita a entrada no lugar: depois dele nenhuma ponta solta fica dentro
        da tolerância de outra linha.
        """
        entrada, tolerancia, antes = self.rodarAdjustNetworkConnectivity()
        self.assertGreater(antes["soltas"], 0)
        self.assertEqual(self.pontasSoltasPerto(entrada, tolerancia), 0)
        entrada.rollBack()

    @unittest.expectedFailure
    def test_adjustnetworkconnectivity_nao_duplica_trecho(self):
        """
        Ligar uma ponta solta estica a linha no máximo a tolerância, então o
        comprimento total sobe no máximo tolerância × pontas. Hoje ele sobe
        3 km: o snap divide uma linha do Rio Jari e uma das partes repete um
        trecho de 3 km da feição vizinha. O defeito também ocorre na interface
        (camada no projeto); nos testes ficava escondido porque a camada era
        clonada antes do snap e a edição se perdia.
        """
        entrada, tolerancia, antes = self.rodarAdjustNetworkConnectivity()
        depois = sum(f.geometry().length() for f in entrada.getFeatures())
        entrada.rollBack()
        self.assertLessEqual(
            depois - antes["comprimento"], tolerancia * antes["soltas"]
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

    def test_identifygaps(self):
        """
        Quatro retângulos em volta de um quadrado vazio: o único vão marcado é
        o quadrado. A reentrância do polígono em U, aberta para fora, não é
        vão.
        """
        poligonos = self.memoryLayer(
            "Polygon",
            [
                "Polygon ((0 0, 3 0, 3 1, 0 1, 0 0))",
                "Polygon ((0 2, 3 2, 3 3, 0 3, 0 2))",
                "Polygon ((0 1, 1 1, 1 2, 0 2, 0 1))",
                "Polygon ((2 1, 3 1, 3 2, 2 2, 2 1))",
                "Polygon ((10 0, 13 0, 13 3, 12 3, 12 1, 11 1, 11 3, 10 3, 10 0))",
            ],
        )
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        flags = self.runAlg(
            "dsgtools:identifygaps",
            {"INPUT": poligonos, "SELECTED": False, "FLAGS": "memory:"},
            QgsProcessingFeedback(),
            context,
        )
        marcados = QgsGeometry.unaryUnion([f.geometry() for f in flags.getFeatures()])
        vao = QgsGeometry.fromWkt("Polygon ((1 1, 2 1, 2 2, 1 2, 1 1))")
        self.assertLess(marcados.symDifference(vao).area(), 1e-9)

    def test_identifygaps_selecionadas(self):
        """
        Com SELECTED, só as feições selecionadas entram: o anel de cima
        (selecionado) tem o vão marcado; o de baixo, não selecionado, não.
        Um furo da seleção preenchido por feição fora dela também é vão.
        """
        anel = [
            "Polygon ((0 0, 3 0, 3 1, 0 1, 0 0))",
            "Polygon ((0 2, 3 2, 3 3, 0 3, 0 2))",
            "Polygon ((0 1, 1 1, 1 2, 0 2, 0 1))",
            "Polygon ((2 1, 3 1, 3 2, 2 2, 2 1))",
        ]
        acima = [
            "Polygon ((0 10, 3 10, 3 11, 0 11, 0 10))",
            "Polygon ((0 12, 3 12, 3 13, 0 13, 0 12))",
            "Polygon ((0 11, 1 11, 1 12, 0 12, 0 11))",
            "Polygon ((2 11, 3 11, 3 12, 2 12, 2 11))",
        ]
        poligonos = self.memoryLayer(
            "Polygon", anel + acima + ["Polygon ((1 11, 2 11, 2 12, 1 12, 1 11))"]
        )
        QgsProject.instance().addMapLayer(poligonos)
        self.addCleanup(QgsProject.instance().removeMapLayer, poligonos.id())
        poligonos.selectByIds([f.id() for f in poligonos.getFeatures()][4:8])
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        flags = self.runAlg(
            "dsgtools:identifygaps",
            {"INPUT": poligonos, "SELECTED": True, "FLAGS": "memory:"},
            QgsProcessingFeedback(),
            context,
        )
        marcados = QgsGeometry.unaryUnion([f.geometry() for f in flags.getFeatures()])
        vao = QgsGeometry.fromWkt("Polygon ((1 11, 2 11, 2 12, 1 12, 1 11))")
        self.assertLess(marcados.symDifference(vao).area(), 1e-9)

    def test_identifyoverlaps(self):
        self.assertEqual(self.runAlgorithmCheck("dsgtools:identifyoverlaps"), "")

    def test_identifyoutofboundsanglesincoverage(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:identifyoutofboundsanglesincoverage"), ""
        )

    def test_identifyvertexnearedges(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:identifyvertexnearedges", multipleOutputs=True
            ),
            "",
        )

    def test_lineonlineoverlayer(self):
        """
        Linha horizontal cruzada por duas verticais que não têm vértice no
        cruzamento: a horizontal sai em 3 pedaços e cada vertical ganha o
        vértice da interseção, sem mudar de forma.
        """
        entrada = self.memoryLineLayer(["LineString (0 0, 10 0)"])
        referencia = self.memoryLineLayer(
            ["LineString (3 -5, 3 5)", "LineString (7 -5, 7 5)"]
        )
        saida = processing.run(
            "dsgtools:lineonlineoverlayer",
            {
                "INPUT": entrada,
                "REFERENCE_LINES": [referencia],
                "SNAP_TOLERANCE": 0.001,
                "OUTPUT_SPLIT_LINES": "memory:",
                "OUTPUT_MODIFIED_REFERENCES": "memory:",
            },
        )
        cortadas = sorted(
            f.geometry().asWkt(6) for f in saida["OUTPUT_SPLIT_LINES"].getFeatures()
        )
        self.assertEqual(
            cortadas,
            sorted(
                [
                    "LineString (0 0, 3 0)",
                    "LineString (3 0, 7 0)",
                    "LineString (7 0, 10 0)",
                ]
            ),
        )
        referencias = sorted(
            f.geometry().asWkt(6)
            for f in saida["OUTPUT_MODIFIED_REFERENCES"].getFeatures()
        )
        self.assertEqual(
            referencias,
            ["LineString (3 -5, 3 0, 3 5)", "LineString (7 -5, 7 0, 7 5)"],
        )

    @classmethod
    def memoryLineLayer(cls, wktList, crs="EPSG:31982"):
        return cls.memoryLayer("LineString", wktList, crs=crs)

    @staticmethod
    def memoryLayer(geometryType, wktList, crs="EPSG:31982"):
        layer = QgsVectorLayer("%s?crs=%s" % (geometryType, crs), "camada", "memory")
        feats = []
        for wkt in wktList:
            feat = QgsFeature(layer.fields())
            feat.setGeometry(QgsGeometry.fromWkt(wkt))
            feats.append(feat)
        layer.dataProvider().addFeatures(feats)
        return layer

    def contextoComCamadasNoProjeto(self, *camadas):
        """
        Contexto do projeto com as camadas carregadas nele, como na interface,
        onde a entrada do algoritmo está sempre no projeto.
        """
        projeto = QgsProject.instance()
        for camada in camadas:
            projeto.addMapLayer(camada)
            self.addCleanup(projeto.removeMapLayer, camada.id())
        context = QgsProcessingContext()
        context.setProject(projeto)
        return context

    def test_anchoredsnapper(self):
        """
        Ponta a 0,5 m de uma âncora de ponto vai para a âncora; linha cujas
        pontas ficam além da tolerância não muda. Com âncora de linha, a
        ponta solta encosta na linha. O algoritmo edita a camada de entrada.
        """
        linhas = self.memoryLayer(
            "LineString",
            ["LineString (0 0, 10.5 0)", "LineString (0 20, 5 20)"],
        )
        pontos = self.memoryLayer("Point", ["Point (10 0)"])
        guia = self.memoryLayer("LineString", ["LineString (5.4 15, 5.4 25)"])
        context = self.contextoComCamadasNoProjeto(linhas, pontos, guia)
        self.runAlg(
            "dsgtools:anchoredsnapper",
            {
                "INPUT": [linhas],
                "SELECTED": False,
                "POINT_ANCHOR_LAYERS": [pontos],
                "LINE_ANCHOR_LAYERS": [guia],
                "POLYGON_ANCHOR_LAYERS": [],
                "ANCHOR_SELECTED": False,
                "TOLERANCE": 1,
                "BEHAVIOR": 4,  # move só as pontas, prefere alinhar aos nós
                "GEOGRAPHIC_BOUNDARY": None,
            },
            context=context,
        )
        obtidas = sorted(f.geometry().asWkt(3) for f in linhas.getFeatures())
        self.assertEqual(
            obtidas, ["LineString (0 0, 10 0)", "LineString (0 20, 5.4 20)"]
        )

    @staticmethod
    def pontasDasLinhas(geometria):
        partes = (
            geometria.asMultiPolyline()
            if geometria.isMultipart()
            else [geometria.asPolyline()]
        )
        return partes[0][0], partes[-1][-1]

    @staticmethod
    def chaveDoPonto(ponto):
        return (round(ponto.x(), 6), round(ponto.y(), 6))

    def test_identifydrainageloops(self):
        """
        Cada ciclo dirigido da rede vira uma flag. Oráculo independente: as
        arestas das componentes fortemente conexas não triviais do grafo
        dirigido dos segmentos (toda aresta numa dessas componentes está em
        algum ciclo). O segmento de comprimento zero da feição 118 é laço
        degenerado e não conta.
        """
        import networkx as nx

        def segmentos(geometria):
            partes = (
                geometria.asMultiPolyline()
                if geometria.isMultipart()
                else [geometria.asPolyline()]
            )
            return {
                (self.chaveDoPonto(a), self.chaveDoPonto(b))
                for parte in partes
                for a, b in zip(parte, parte[1:])
                if self.chaveDoPonto(a) != self.chaveDoPonto(b)
            }

        drenagens = self.loadTestingDataset("geojson", "identify_loops")["drainages"]
        grafo = nx.DiGraph()
        for feicao in drenagens.getFeatures():
            grafo.add_edges_from(segmentos(feicao.geometry()))
        esperado = set()
        for componente in nx.strongly_connected_components(grafo):
            if len(componente) > 1:
                esperado |= set(grafo.subgraph(componente).edges())
        flags = self.runAlg(
            "dsgtools:identifydrainageloops",
            {"INPUT": drenagens, "BUILD_CACHE": False, "FLAGS": "memory:"},
        )
        obtido = set()
        for flag in flags.getFeatures():
            obtido |= segmentos(flag.geometry())
        self.assertGreater(len(esperado), 0)
        self.assertEqual(obtido, esperado)

    def test_fixdrainageflow(self):
        """
        Depois do conserto, a água só sai da rede pela moldura: nenhum nó
        estritamente dentro dela recebe trecho sem ter trecho de saída (eram 4
        antes), e não sobra ciclo.
        """
        import networkx as nx

        camadas = self.loadTestingDataset("geojson", "fix_drainage_flow")
        moldura = next(camadas["geographic_boundary"].getFeatures()).geometry()
        origem = camadas["drainages_case1"]
        drenagens = QgsVectorLayer(
            "LineString?crs=%s" % origem.crs().authid(), "drenagens", "memory"
        )
        drenagens.dataProvider().addFeatures(list(origem.getFeatures()))

        def sumidourosInternos():
            grafo = nx.MultiDiGraph()
            for feicao in drenagens.getFeatures():
                inicio, fim = self.pontasDasLinhas(feicao.geometry())
                grafo.add_edge(self.chaveDoPonto(inicio), self.chaveDoPonto(fim))
            internos = [
                no
                for no in grafo.nodes
                if grafo.in_degree(no) > 0
                and grafo.out_degree(no) == 0
                and moldura.contains(QgsGeometry.fromPointXY(QgsPointXY(*no)))
            ]
            return internos, nx.DiGraph(grafo)

        antes, _ = sumidourosInternos()
        self.assertEqual(len(antes), 4)
        # opcional no algoritmo, mas sem ela o algoritmo interno cai no padrão
        # cobter_massa_dagua_a: vai uma camada vazia
        massaDagua = QgsVectorLayer(
            "Polygon?crs=%s&field=tipo:integer" % origem.crs().authid(),
            "massa_dagua",
            "memory",
        )
        # o algoritmo lê parameters[...] direto: como na interface, todos os
        # parâmetros vão preenchidos, os não informados com o padrão declarado
        padroes = {
            d.name(): d.defaultValue()
            for d in QgsApplication.processingRegistry()
            .algorithmById("dsgtools:fixdrainageflowalgorithm")
            .parameterDefinitions()
        }
        self.runAlgWithMultipleOutputs(
            "dsgtools:fixdrainageflowalgorithm",
            {
                **padroes,
                "NETWORK_LAYER": drenagens,
                "GEOGRAPHIC_BOUNDS_LAYER": camadas["geographic_boundary"],
                "WATER_BODY_LAYER": massaDagua,
                "RUN_FLOW_CHECK": True,
                "RUN_LOOP_CHECK": True,
                "POINT_FLAGS": "memory:",
                "LINE_FLAGS": "memory:",
                "POLYGON_FLAGS": "memory:",
            },
        )
        depois, grafo = sumidourosInternos()
        self.assertEqual(depois, [])
        self.assertEqual(list(nx.simple_cycles(grafo)), [])
        self.assertEqual(drenagens.featureCount(), origem.featureCount())

    def test_identifyunsharedvertexonintersections_sintetico(self):
        """
        Sinaliza o cruzamento que não é vértice de nenhuma das linhas: (5 0).
        Se uma das linhas tem vértice no cruzamento (5 10) ou as duas têm
        (5 20), não há flag.
        """
        linhas = self.memoryLayer(
            "LineString",
            [
                "LineString (0 0, 10 0)",
                "LineString (5 -5, 5 5)",
                "LineString (0 10, 10 10)",
                "LineString (5 8, 5 10, 5 12)",
                "LineString (0 20, 5 20, 10 20)",
                "LineString (5 18, 5 20, 5 22)",
            ],
        )
        flags = self.runAlg(
            "dsgtools:identifyunsharedvertexonintersectionsalgorithm",
            {
                "INPUT_POINTS": [],
                "INPUT_LINES": [linhas],
                "INPUT_POLYGONS": [],
                "SELECTED": False,
                "FLAGS": "memory:",
            },
        )
        self.assertEqual(
            [f.geometry().asWkt() for f in flags.getFeatures()], ["Point (5 0)"]
        )

    def test_extendlinestogeographicbounds(self):
        """
        A ponta a até EXTEND_LENGTH da moldura é esticada desse tanto e passa
        dela; linha longe da moldura não muda. Com uma só ponta perto (ou
        nenhuma) o filtro "featid in (3,)" era expressão inválida.
        """
        moldura = self.memoryLayer(
            "Polygon", ["Polygon ((0 0, 100 0, 100 100, 0 100, 0 0))"]
        )
        for linhasWkt, esperado in (
            (["LineString (50 60, 90 60)"], ["LineString (50 60, 90 60)"]),
            (["LineString (50 50, 99.5 50)"], ["LineString (50 50, 100.5 50)"]),
            (
                ["LineString (0.5 70, 50 70)", "LineString (50 50, 99.5 50)"],
                ["LineString (-0.5 70, 50 70)", "LineString (50 50, 100.5 50)"],
            ),
        ):
            with self.subTest(linhasWkt):
                linhas = self.memoryLayer("LineString", linhasWkt)
                self.runAlg(
                    "dsgtools:extendlinestogeographicbounds",
                    {
                        "INPUT": linhas,
                        "SELECTED": False,
                        "GEOGRAPHIC_BOUNDS_LAYER": moldura,
                        "EXTEND_LENGTH": 1,
                    },
                )
                self.assertEqual(
                    sorted(f.geometry().asWkt(3) for f in linhas.getFeatures()),
                    esperado,
                )

    def test_mergelineswithsameattributeset(self):
        """
        Dados e saída esperada da 4.17.27 (ae589a84): as linhas de mesmo
        atributo só se juntam onde nenhuma restrição (ponto, linha ou moldura)
        impede a quebra.
        """
        camadas = self.loadTestingDataset("geojson", "merge_lines_test_1")
        entrada = camadas["linha1"]
        self.runAlg(
            "dsgtools:mergelineswithsameattributeset",
            {
                "INPUT": entrada,
                "SELECTED": False,
                "ATTRIBUTE_BLACK_LIST": [],
                "IGNORE_VIRTUAL_FIELDS": True,
                "IGNORE_PK_FIELDS": True,
                "ALLOW_CLOSED_LINES_ON_OUTPUT": False,
                "POINT_FILTER_LAYERS": [camadas["point_constraint"]],
                "LINE_FILTER_LAYERS": [camadas["line_constraint"]],
                "GEOGRAPHIC_BOUNDARY": camadas["geographic_boundary"],
            },
            QgsProcessingFeedback(),
            QgsProcessingContext(),
        )
        esperado = QgsVectorLayer(
            os.path.join(
                self.CURRENT_PATH,
                "expected_outputs",
                "mergelineswithsameattributeset",
                "test_1",
                "saida_linha1.geojson",
            ),
            "esperado",
            "ogr",
        )
        msg = self.compareLayers(entrada, esperado)
        entrada.rollBack()
        self.assertEqual(msg, "")

    def test_overlayelementswithareas(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:overlayelementswithareas", addControlKey=True
            ),
            "",
        )

    @staticmethod
    def feicoesSemChave(camada, ignorar):
        """Multiconjunto de (geometria, atributos) sem os campos de `ignorar`."""
        campos = [c for c in camada.fields().names() if c not in ignorar]
        return Counter(
            (
                f.geometry().asWkt(6),
                tuple(str(f[c]) for c in campos),
            )
            for f in camada.getFeatures()
        )

    def test_removeduplicatedfeatures(self):
        """
        Qual cópia de cada grupo sobra varia entre execuções (o agrupamento
        roda em threads), e as cópias são iguais em geometria e atributos:
        a saída é comparada com o gabarito sem a chave primária.
        """
        parametros = self.algorithmParameters("dsgtools:removeduplicatedfeatures")[0]
        parametros.pop("__comment", None)
        entrada = parametros["INPUT"]
        self.runAlg("dsgtools:removeduplicatedfeatures", parametros)
        esperado = QgsVectorLayer(
            os.path.join(
                self.CURRENT_PATH,
                "expected_outputs",
                "removeduplicatedfeatures",
                "test_1",
                "test_1.geojson",
            ),
            "esperado",
            "ogr",
        )
        self.assertTrue(esperado.isValid())
        ignorar = {"OGC_FID", "fid", "AUTO", "featid"}
        obtido = self.feicoesSemChave(entrada, ignorar)
        entrada.rollBack()
        self.assertEqual(entrada.featureCount(), 11)
        self.assertEqual(obtido, self.feicoesSemChave(esperado, ignorar))

    def test_removeduplicatedgeometries(self):
        self.assertEqual(
            self.runAlgorithmCheck(
                "dsgtools:removeduplicatedgeometries", addControlKey=True
            ),
            "",
        )

    def test_removesmalllines(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:removesmalllines", addControlKey=True), ""
        )

    def test_removesmallpolygons(self):
        self.assertEqual(
            self.runAlgorithmCheck("dsgtools:removesmallpolygons", addControlKey=True),
            "",
        )


def run_all(filterString=None):
    """Default function that is called by the runner if nothing else is specified"""
    filterString = "test_" if filterString is None else filterString
    suite = unittest.TestSuite()
    suite.addTests(unittest.makeSuite(Tester, filterString))
    unittest.TextTestRunner(verbosity=3, stream=sys.stdout).run(suite)
