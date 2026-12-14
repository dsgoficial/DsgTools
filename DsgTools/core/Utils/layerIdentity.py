# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/

Single point where DsgTools recognises the table behind a layer, for the
tools that match layers by schema and table (rules, aliases, actions,
themes, statistics, acquisition menu, filters).

Three providers carry a table:

- ``postgres``: schema and table from the ``QgsDataSourceUri``.
- ``dsgversioning`` (SAP 3.0, versioned base served by the SAP): the address
  is written by ``make_uri`` of the SAP Operador provider in the
  ``QgsDataSourceUri`` form, with the ``schema`` and ``table`` of the class
  in the SAP package, plus ``service``, ``repo`` and ``dataset``. The former
  urlencoded address (``service=...&repo=...&dataset=...``) answers
  ``(None, dataset)``, because the dataset is named after the table.
- ``ogr`` (GeoPackage of field work, or any file): the class of the SAP
  field package is stored by the SAP Operador in the custom property
  ``sap_versionamento/campo`` (JSON with ``schema`` and ``nome``), because the
  table in the file is a ``f_<hash>``; without it, the ``layername`` of the
  source, and the layer name as the last resort. Schema is None.

Any other provider (memory, virtual, WFS...) answers ``(None, None)``.

The filter tools also need the filter in the language of each provider:
SQL of PostGIS, a QGIS expression for ``dsgversioning`` (its
``setSubsetString`` evaluates a QGIS expression over its cache) and a list of
feature ids for ``ogr`` (OGR SQL has no portable spatial predicate).
"""
import json
from typing import Iterable, Optional, Tuple
from urllib.parse import parse_qsl

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsDataSourceUri,
    QgsFeatureRequest,
    QgsGeometry,
    QgsProject,
    QgsProviderRegistry,
    QgsVectorLayer,
)

POSTGRES = "postgres"
VERSIONING = "dsgversioning"
OGR = "ogr"
SCHEMA_TABLE_PROVIDERS = (POSTGRES, VERSIONING, OGR)
# Custom property the SAP Operador writes on the layers of the field package.
FIELD_PACKAGE_PROPERTY = "sap_versionamento/campo"

INTERSECTS = "intersects"
# Interiors intersect (DE-9IM 'T********'), the predicate of
# "filter all using the selected feature's geometry".
INTERIOR_INTERSECTS = "interior"


def _providerKey(layer) -> Optional[str]:
    try:
        return layer.providerType()
    except (AttributeError, RuntimeError):
        return None


def _fieldPackageClass(layer) -> Optional[dict]:
    try:
        value = layer.customProperty(FIELD_PACKAGE_PROPERTY)
    except (AttributeError, RuntimeError):
        return None
    if not value:
        return None
    try:
        data = json.loads(value) if isinstance(value, str) else dict(value)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) and data.get("nome") else None


def versioningSchemaTable(source: str) -> Tuple[Optional[str], Optional[str]]:
    """(schema, table) of a ``dsgversioning`` address, in either form."""
    text = str(source or "").strip()
    if not text:
        return None, None
    if " " in text or "table=" in text:
        uri = QgsDataSourceUri(text)
        table = uri.table() or uri.param("dataset")
        return (uri.schema() or None), (table or None)
    parts = dict(parse_qsl(text, keep_blank_values=True))
    table = parts.get("table") or parts.get("dataset")
    return (parts.get("schema") or None), (table or None)


def ogrLayerName(layer) -> Optional[str]:
    """``layername`` of an ``ogr`` source, or None (shapefile, single layer)."""
    try:
        parts = QgsProviderRegistry.instance().decodeUri(OGR, layer.source())
    except (AttributeError, RuntimeError):
        return None
    return parts.get("layerName") or None


def layerSchemaTable(layer) -> Tuple[Optional[str], Optional[str]]:
    """(schema, table) of the layer; (None, None) when it has no table."""
    provider = _providerKey(layer)
    if provider == POSTGRES:
        uri = layer.dataProvider().uri()
        return (uri.schema() or None), (uri.table() or None)
    if provider == VERSIONING:
        return versioningSchemaTable(layer.source())
    if provider == OGR:
        fieldClass = _fieldPackageClass(layer)
        if fieldClass is not None:
            return (fieldClass.get("schema") or None), fieldClass["nome"]
        return None, (ogrLayerName(layer) or layer.name() or None)
    return None, None


def layerTableName(layer) -> Optional[str]:
    """Table of the layer, or None when the provider carries none."""
    return layerSchemaTable(layer)[1]


def layerQualifiedName(layer) -> Optional[str]:
    """``schema.table`` (or ``table`` without schema), None without table."""
    schema, table = layerSchemaTable(layer)
    if not table:
        return None
    return f"{schema}.{table}" if schema else table


def hasSchemaTable(layer) -> bool:
    return _providerKey(layer) in SCHEMA_TABLE_PROVIDERS


def isVersionedLayer(layer) -> bool:
    return _providerKey(layer) == VERSIONING


def layerSourceName(layer) -> Optional[str]:
    """Short name of where the layer lives, for grouping and menus: the
    database (postgres), the repository (dsgversioning) or None."""
    provider = _providerKey(layer)
    if provider == POSTGRES:
        return layer.dataProvider().uri().database() or None
    if provider == VERSIONING:
        source = str(layer.source() or "")
        if " " in source or "table=" in source:
            repo = QgsDataSourceUri(source).param("repo")
        else:
            repo = dict(parse_qsl(source, keep_blank_values=True)).get("repo")
        return f"versionamento {repo}" if repo else "versionamento"
    return None


# Spatial filters ---------------------------------------------------------


def _toLayerCrs(geometry: QgsGeometry, sourceCrs, layer) -> QgsGeometry:
    geom = QgsGeometry(geometry)
    if sourceCrs is None:
        return geom
    source = QgsCoordinateReferenceSystem(sourceCrs)
    target = layer.crs()
    if source.isValid() and target.isValid() and source != target:
        geom.transform(QgsCoordinateTransform(source, target, QgsProject.instance()))
    return geom


def expressionSubset(geometry: QgsGeometry, predicate: str = INTERSECTS) -> str:
    """QGIS expression filter (dsgversioning, memory) for a geometry already
    in the layer CRS."""
    wkt = geometry.asWkt().replace("'", "''")
    if predicate == INTERIOR_INTERSECTS:
        return f"relate($geometry, geom_from_wkt('{wkt}'), 'T********')"
    return f"intersects($geometry, geom_from_wkt('{wkt}'))"


def postgisSubset(layer, geometry: QgsGeometry, predicate: str = INTERSECTS) -> str:
    """SQL filter of PostGIS for a geometry already in the layer CRS."""
    column = layer.dataProvider().uri().geometryColumn() or "geom"
    srid = layer.crs().postgisSrid()
    ewkt = f"SRID={srid};{geometry.asWkt()}"
    if predicate == INTERIOR_INTERSECTS:
        return (
            f"({column} && st_geomfromewkt('{ewkt}')) AND "
            f"st_relate({column}, st_geomfromewkt('{ewkt}'), 'T********')"
        )
    return (
        f"({column} && ST_GEOMFROMEWKT('{ewkt}')) AND "
        f"ST_INTERSECTS({column}, ST_GEOMFROMEWKT('{ewkt}'))"
    )


def _unfilteredOgrLayer(layer) -> QgsVectorLayer:
    registry = QgsProviderRegistry.instance()
    parts = registry.decodeUri(OGR, layer.source())
    parts.pop("subset", None)
    return QgsVectorLayer(registry.encodeUri(OGR, parts), "dsgtools_filter", OGR)


def ogrSubset(layer, geometry: QgsGeometry, predicate: str = INTERSECTS) -> str:
    """OGR filter as a list of feature ids, computed by QGIS over the layer
    without its current filter (the filter is replaced, as in PostGIS)."""
    source = _unfilteredOgrLayer(layer)
    if not source.isValid():
        source = layer
    request = QgsFeatureRequest().setFilterRect(geometry.boundingBox()).setNoAttributes()
    engine = QgsGeometry.createGeometryEngine(geometry.constGet())
    engine.prepareGeometry()
    ids = []
    for feature in source.getFeatures(request):
        candidate = feature.geometry()
        if candidate.isNull() or candidate.isEmpty():
            continue
        if predicate == INTERIOR_INTERSECTS:
            ok = engine.relatePattern(candidate.constGet(), "T********")
        else:
            ok = engine.intersects(candidate.constGet())
        if ok:
            ids.append(feature.id())
    if not ids:
        return "0 = 1"
    pkIndexes = layer.dataProvider().pkAttributeIndexes()
    fields = layer.dataProvider().fields()
    column = fields.at(pkIndexes[0]).name() if pkIndexes else "FID"
    return '"{0}" IN ({1})'.format(column, ",".join(str(i) for i in sorted(ids)))


def spatialFilterSubset(
    layer, geometry: QgsGeometry, sourceCrs=None, predicate: str = INTERSECTS
) -> Optional[str]:
    """Filter (setSubsetString) that keeps the features of `layer` related to
    `geometry` (in `sourceCrs`, transformed to the layer CRS), in the language
    of the provider; None when the provider is not supported."""
    provider = _providerKey(layer)
    if provider not in SCHEMA_TABLE_PROVIDERS or geometry is None or geometry.isEmpty():
        return None
    geom = _toLayerCrs(geometry, sourceCrs, layer)
    if provider == POSTGRES:
        return postgisSubset(layer, geom, predicate)
    if provider == VERSIONING:
        return expressionSubset(geom, predicate)
    return ogrSubset(layer, geom, predicate)


def filterableLayers(layers: Iterable, blackList: Iterable[str] = ()) -> list:
    """Vector layers of the providers the spatial filters handle, minus the
    tables in `blackList`."""
    blocked = set(blackList)
    return [
        layer
        for layer in layers
        if isinstance(layer, QgsVectorLayer)
        and hasSchemaTable(layer)
        and layerTableName(layer) not in blocked
    ]
