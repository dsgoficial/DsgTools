# -*- coding: utf-8 -*-
"""
Tests for DsgTools/core/Factories/LayerLoaderFactory/

Strategy
--------
The loader classes depend heavily on an ``abstractDb`` object and QGIS' iface.
To avoid coupling the tests to a live database we use ``unittest.mock`` to
provide a controlled ``abstractDb`` double for every test that exercises
constructor-level or pure-logic methods.

Tests that touch the filesystem (``domainMapping``, ``getStyleFromFile``) use
real files shipped with the plugin.

Tests that require a live DB or canvas interaction are excluded from this
suite — those are exercised by the integration tests.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from qgis.testing import start_app

start_app()


import os
from unittest.mock import MagicMock, patch


from DsgTools.core.Factories.LayerLoaderFactory.layerLoaderFactory import (
    LayerLoaderFactory,
)
from DsgTools.core.Factories.LayerLoaderFactory.geopackageLayerLoader import (
    GeopackageLayerLoader,
)
from DsgTools.core.Factories.LayerLoaderFactory.shapefileLayerLoader import (
    ShapefileLayerLoader,
)


# ---------------------------------------------------------------------------
# Helpers / shared fixtures
# ---------------------------------------------------------------------------
def _make_abstract_db(driver_name="GPKG", version="EDGV 3.0", db_name="test.gpkg"):
    """Returns a MagicMock that quacks like AbstractDb."""
    db = MagicMock()
    db.getType.return_value = driver_name
    db.getDatabaseVersion.return_value = version
    db.getDatabaseName.return_value = db_name
    db.getGeomTypeDict.return_value = {}
    db.getGeomDict.return_value = {}
    # SQLite / GeoPackage inner db mock
    db.db = MagicMock()
    db.db.databaseName.return_value = db_name
    return db


def factory():
    return LayerLoaderFactory()


def gpkg_db():
    return _make_abstract_db(driver_name="GPKG")


def shp_db():
    db = _make_abstract_db(driver_name="SHP")
    db.databaseName.return_value = "/tmp/test"
    return db


def postgis_db():
    db = _make_abstract_db(driver_name="QPSQL")
    # a conexão vira QgsDataSourceUri: os campos têm de ser texto, não mock
    db.db.hostName.return_value = "localhost"
    db.db.port.return_value = 5432
    db.db.userName.return_value = "usuario"
    db.db.password.return_value = ""
    db.getAuthConfigId.return_value = ""
    return db


# ---------------------------------------------------------------------------
# LayerLoaderFactory.makeLoader
# ---------------------------------------------------------------------------
class TestLayerLoaderFactory(unittest.TestCase):
    def setUp(self):
        self.factory = factory()
        self.gpkg_db = gpkg_db()
        self.shp_db = shp_db()
        self.postgis_db = postgis_db()

    def test_gpkg_returns_geopackage_loader(self):
        loader = self.factory.makeLoader(iface=None, abstractDb=self.gpkg_db)
        assert isinstance(loader, GeopackageLayerLoader)

    def test_shp_returns_shapefile_loader(self):
        loader = self.factory.makeLoader(iface=None, abstractDb=self.shp_db)
        assert isinstance(loader, ShapefileLayerLoader)

    def test_postgis_returns_postgis_loader(self):
        from DsgTools.core.Factories.LayerLoaderFactory.postgisLayerLoader import (
            PostGISLayerLoader,
        )

        loader = self.factory.makeLoader(iface=None, abstractDb=self.postgis_db)
        assert isinstance(loader, PostGISLayerLoader)

    def test_unknown_driver_returns_none(self):
        db = _make_abstract_db(driver_name="UNSUPPORTED")
        loader = self.factory.makeLoader(iface=None, abstractDb=db)
        assert loader is None

    def test_load_centroids_flag_forwarded(self):
        loader = self.factory.makeLoader(
            iface=None, abstractDb=self.gpkg_db, loadCentroids=True
        )
        assert isinstance(loader, GeopackageLayerLoader)

    def test_raster_flag_forwarded_to_postgis(self):
        from DsgTools.core.Factories.LayerLoaderFactory.postgisLayerLoader import (
            PostGISLayerLoader,
        )

        loader = self.factory.makeLoader(
            iface=None, abstractDb=self.postgis_db, rasterLayer=True
        )
        assert isinstance(loader, PostGISLayerLoader)


# ---------------------------------------------------------------------------
# EDGVLayerLoader.preLoadStep
# ---------------------------------------------------------------------------
class TestPreLoadStep(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()
        self.loader = self.make_loader(self.gpkg_db)

    def make_loader(self, gpkg_db):
        return GeopackageLayerLoader(
            iface=None, abstractDb=gpkg_db, loadCentroids=False
        )

    def test_empty_list_returns_empty_and_false(self):
        result, is_dict = self.loader.preLoadStep([])
        assert result == []
        assert is_dict is False

    def test_string_list_returned_as_is(self):
        input_list = ["layer_a", "layer_b"]
        result, is_dict = self.loader.preLoadStep(input_list)
        assert result == input_list
        assert is_dict is False

    def test_dict_list_extracts_table_names(self):
        input_list = [
            {
                "tableName": "table_a",
                "geomType": "POINT",
                "cat": "infra",
                "lyrName": "a",
            },
            {
                "tableName": "table_b",
                "geomType": "LINE",
                "cat": "infra",
                "lyrName": "b",
            },
        ]
        result, is_dict = self.loader.preLoadStep(input_list)
        assert result == ["table_a", "table_b"]
        assert is_dict is True

    def test_single_string_item(self):
        result, is_dict = self.loader.preLoadStep(["only_one"])
        assert result == ["only_one"]
        assert is_dict is False


# ---------------------------------------------------------------------------
# EDGVLayerLoader.getLyrDict
# ---------------------------------------------------------------------------
class TestGetLyrDict(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()
        self.loader = self.make_loader(self.gpkg_db)

    def make_loader(self, gpkg_db):
        return GeopackageLayerLoader(
            iface=None, abstractDb=gpkg_db, loadCentroids=False
        )

    def test_empty_list_returns_empty_defaultdict(self):
        result = self.loader.getLyrDict([])
        assert len(result) == 0

    def test_dict_list_grouped_by_geom_and_category(self):
        input_list = [
            {"tableName": "t1", "geomType": "POINT", "cat": "infra", "lyrName": "t1"},
            {"tableName": "t2", "geomType": "POLYGON", "cat": "area", "lyrName": "t2"},
        ]
        result = self.loader.getLyrDict(input_list)
        assert "Point" in result
        assert "Area" in result

    def test_multiple_layers_same_geom_and_cat(self):
        input_list = [
            {
                "tableName": "t1",
                "geomType": "LINESTRING",
                "cat": "roads",
                "lyrName": "t1",
            },
            {
                "tableName": "t2",
                "geomType": "LINESTRING",
                "cat": "roads",
                "lyrName": "t2",
            },
        ]
        result = self.loader.getLyrDict(input_list)
        assert len(result["Line"]["roads"]) == 2

    def test_string_list_with_edgv_false_grouped_by_schema(self):
        # When isEdgv=False and input is plain string list, schema is first part
        input_list = ["schema_table1", "schema_table2"]
        result = self.loader.getLyrDict(input_list, isEdgv=False)
        assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# GeopackageLayerLoader.specialEdgvAttributes
# ---------------------------------------------------------------------------
class TestSpecialEdgvAttributes(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()

    def test_returns_expected_attributes(self):
        loader = GeopackageLayerLoader(
            iface=None, abstractDb=self.gpkg_db, loadCentroids=False
        )
        attrs = loader.specialEdgvAttributes()
        assert isinstance(attrs, list)
        assert "finalidade" in attrs
        assert "tipo" in attrs

    def test_returns_four_attributes(self):
        loader = GeopackageLayerLoader(
            iface=None, abstractDb=self.gpkg_db, loadCentroids=False
        )
        assert len(loader.specialEdgvAttributes()) == 4


# ---------------------------------------------------------------------------
# GeopackageLayerLoader.domainMapping
# ---------------------------------------------------------------------------
class TestDomainMapping(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()
        self.loader = self.make_loader(self.gpkg_db)

    def make_loader(self, gpkg_db):
        return GeopackageLayerLoader(
            iface=None, abstractDb=gpkg_db, loadCentroids=False
        )

    def test_edgv_3_loads_json(self):
        result = self.loader.domainMapping("EDGV 3.0")
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_edgv_213_loads_json(self):
        result = self.loader.domainMapping("EDGV 2.1.3")
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_edgv_213_pro_loads_json(self):
        result = self.loader.domainMapping("EDGV 2.1.3 Pro")
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_short_version_aliases_work(self):
        full = self.loader.domainMapping("EDGV 3.0")
        short = self.loader.domainMapping("3.0")
        assert full == short

    def test_unknown_version_returns_empty_dict(self):
        result = self.loader.domainMapping("NonExistentVersion")
        assert result == {}


# ---------------------------------------------------------------------------
# GeopackageLayerLoader.filterLayerList
# ---------------------------------------------------------------------------
class TestGeopackageFilterLayerList(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()
        self.loader = self.make_loader(self.gpkg_db)

    def make_loader(self, gpkg_db):
        # Set up geomTypeDict so we can test geomFilterList
        gpkg_db.getGeomTypeDict.return_value = {
            "POINT": ["layer_point"],
            "LINESTRING": ["layer_line"],
            "POLYGON": ["layer_polygon"],
        }
        gpkg_db.getGeomDict.return_value = {}
        return GeopackageLayerLoader(
            iface=None, abstractDb=gpkg_db, loadCentroids=False
        )

    def test_no_filter_returns_all_layers(self):
        layers = ["layer_a", "layer_b", "layer_c"]
        result = self.loader.filterLayerList(layers, False, False, [])
        assert result == layers

    def test_only_with_elements_delegates_to_db(self):
        layers = ["layer_a", "layer_b"]
        self.loader.abstractDb.getLayersWithElementsV2.return_value = ["layer_a"]
        result = self.loader.filterLayerList(layers, False, True, [])
        assert result == ["layer_a"]
        self.loader.abstractDb.getLayersWithElementsV2.assert_called_once()

    def test_geom_filter_point_only(self):
        layers = ["layer_point", "layer_line", "layer_polygon"]
        result = self.loader.filterLayerList(layers, False, False, ["Point"])
        assert "layer_point" in result
        assert "layer_line" not in result

    def test_empty_layer_list_returns_empty(self):
        result = self.loader.filterLayerList([], False, False, [])
        assert result == []


# ---------------------------------------------------------------------------
# EDGVLayerLoader.getStyleFromFile
# ---------------------------------------------------------------------------
class TestGetStyleFromFile(unittest.TestCase):
    def setUp(self):
        self.gpkg_db = gpkg_db()
        self.loader = self.make_loader(self.gpkg_db)
        self.tmp_path = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp_path, True)

    def make_loader(self, gpkg_db):
        return GeopackageLayerLoader(
            iface=None, abstractDb=gpkg_db, loadCentroids=False
        )

    def test_returns_none_when_no_matching_qml(self):
        result = self.loader.getStyleFromFile(str(self.tmp_path), "nonexistent_layer")
        assert result is None

    def test_returns_path_when_qml_exists(self):
        qml_file = self.tmp_path / "test_layer.qml"
        qml_file.write_text(
            '<?xml version="1.0" encoding="UTF-8"?><qgis version="3.0"></qgis>'
        )
        result = self.loader.getStyleFromFile(str(self.tmp_path), "test_layer")
        assert result is not None
        assert os.path.exists(result)

    def test_case_insensitive_qml_match(self):
        qml_file = self.tmp_path / "Test_Layer.qml"
        qml_file.write_text(
            '<?xml version="1.0" encoding="UTF-8"?><qgis version="3.0"></qgis>'
        )
        result = self.loader.getStyleFromFile(str(self.tmp_path), "test_layer")
        assert result is not None

    def test_case_insensitive_qml_opens_real_file_name(self):
        """
        O estilo é aberto pelo nome que está no disco: em sistema de arquivos
        que diferencia caixa (Linux), "test_layer.qml" não existiria.
        """
        qml_file = self.tmp_path / "Test_Layer.qml"
        qml_file.write_text(
            '<?xml version="1.0" encoding="UTF-8"?><qgis version="3.0"></qgis>'
        )
        original = self.loader.utils.parseStyle
        with patch.object(
            self.loader.utils, "parseStyle", side_effect=original
        ) as parseStyle:
            self.loader.getStyleFromFile(str(self.tmp_path), "test_layer")
        self.assertEqual(os.path.basename(parseStyle.call_args[0][0]), "Test_Layer.qml")


if __name__ == "__main__":
    unittest.main()
