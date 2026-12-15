# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2026-12-14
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

Widgets próprios dos parâmetros de Processing do DSGTools.

Até o QGIS 4.2 o diálogo do Processing era montado em Python e aceitava, no
metadata do parâmetro, o caminho de uma classe derivada de
`processing.gui.wrappers.WidgetWrapper`. O QGIS 4.4 apagou esse módulo e monta o
diálogo (normal, em lote e modelador) pelo registro em C++, que só acha o widget
pela fábrica registrada para o `widget_type` do metadata:

    param.setMetadata({"widget_wrapper": {"widget_type": "dsgtools_color"}})

Este módulo traz a base dos wrappers, com a mesma API que eles já usavam
(`createWidget`, `setValue`, `value`, `dialogType`), e as fábricas, registradas
pelo plugin quando há interface. O mesmo caminho vale do QGIS 4.0 ao 4.4: até o
4.2 o diálogo em Python também consulta o registro em C++ quando o metadata é um
dicionário sem `class`.
"""
import importlib

from qgis.core import Qgis
from qgis.gui import (
    QgsAbstractProcessingParameterWidgetWrapper,
    QgsGui,
    QgsProcessingParameterWidgetFactoryInterface,
)

DIALOG_STANDARD = Qgis.ProcessingMode.Standard
DIALOG_BATCH = Qgis.ProcessingMode.Batch
DIALOG_MODELER = Qgis.ProcessingMode.Modeler

# widget_type -> classe do wrapper, por caminho, para que registrar as fábricas
# não importe os widgets (e o que eles importam) antes de algum diálogo abrir
WIDGET_TYPES = {
    "dsgtools_color": "DsgTools.gui.ProcessingUI.colorWidgetWrapper.ColorWidgetWrapper",
    "dsgtools_font": "DsgTools.gui.ProcessingUI.fontWidgetWrapper.FontWidgetWrapper",
    "dsgtools_db_conversion": "DsgTools.gui.ProcessingUI.dbConversionWrapper.DbConversionWrapper",
    "dsgtools_build_merged_data": "DsgTools.gui.ProcessingUI.buildMergedDataWrapper.BuildMergedDataWrapper",
    "dsgtools_small_objects_on_layers": "DsgTools.gui.ProcessingUI.smallObjectsOnLayersWrapper.SmallObjectsOnLayersWrapper",
    "dsgtools_snap_hierarchy": "DsgTools.gui.ProcessingUI.snapHierarchyWrapper.SnapHierarchyWrapper",
    "dsgtools_distance_between_layers": "DsgTools.gui.ProcessingUI.distanceBetweenLayersWrapper.DistanceBetweenLayersWrapper",
    "dsgtools_enforce_attribute_rules": "DsgTools.gui.ProcessingUI.enforceAttributeRulesWrapper.EnforceAttributeRulesWrapper",
    "dsgtools_enforce_spatial_rules": "DsgTools.gui.ProcessingUI.enforceSpatialRuleWrapper.EnforceSpatialRuleWrapper",
    "dsgtools_password": "DsgTools.core.DSGToolsProcessingAlgs.Algs.OtherAlgs.identifyDifferencesBetweenDatabaseModelsAlgorithm.MyWidgetWrapper",  # nosec B105 (nome do widget, não é senha)
    "dsgtools_layer_tree_group": "DsgTools.core.DSGToolsProcessingAlgs.Algs.ValidationAlgs.detectChangesGroupAlgorithm.GroupsWidgetWrapper",
}

# Tipos de parâmetro próprios do DSGTools (o type() da definição) -> widget_type.
# O modelador procura a fábrica só pelo tipo do parâmetro, sem olhar o
# widget_type do metadata, então cada tipo próprio ganha uma fábrica com o seu
# nome. Ela também atende o diálogo normal quando o metadata existe só em
# Python (um metadata() sobrescrito, que o C++ não enxerga). O "color" fica de
# fora: é tipo nativo do QGIS e já tem fábrica.
PARAMETER_TYPES = {
    "font": "dsgtools_font",
    "db_conversion_maps": "dsgtools_db_conversion",
    "layers_config": "dsgtools_build_merged_data",
    "small_objects_on_layers": "dsgtools_small_objects_on_layers",
    "snap_hierarchy": "dsgtools_snap_hierarchy",
    "distance_between_layers": "dsgtools_distance_between_layers",
    "attribute_rules_set": "dsgtools_enforce_attribute_rules",
    "spatial_rules_set": "dsgtools_enforce_spatial_rules",
    "group": "dsgtools_layer_tree_group",
}


def widgetWrapperMetadata(widgetType):
    """Metadata que liga um parâmetro ao widget próprio `widgetType`."""
    if widgetType not in WIDGET_TYPES:
        raise KeyError(widgetType)
    return {"widget_wrapper": {"widget_type": widgetType}}


def wrapperClass(widgetType):
    path = WIDGET_TYPES[widgetType]
    moduleName, className = path.rsplit(".", 1)
    return getattr(importlib.import_module(moduleName), className)


class DsgWidgetWrapper(QgsAbstractProcessingParameterWidgetWrapper):
    """
    Base dos widgets próprios. A subclasse implementa `createWidget()` (devolve o
    widget), `setValue(value)` e `value()`, e lê o tipo de diálogo em
    `self.dialogType` (DIALOG_STANDARD, DIALOG_BATCH ou DIALOG_MODELER).

    O widget nasce em `createWidget()`, chamado pelo diálogo depois do
    construtor: o que depende dele vai no fim de `createWidget()`, nunca no
    `__init__`.
    """

    def __init__(self, parameter, dialogType=DIALOG_STANDARD, parent=None):
        super().__init__(parameter, dialogType, parent)
        self.dialogType = dialogType
        self.dialog = None

    def setDialog(self, dialog):
        self.dialog = dialog
        super().setDialog(dialog)

    def setWidgetValue(self, value, context):
        # o diálogo passa o padrão do parâmetro, que é nulo na maioria dos
        # nossos; o WidgetWrapper antigo também não repassava o nulo
        if value is None:
            return
        self.setValue(value)

    def widgetValue(self):
        return self.value()

    def setValue(self, value):
        pass

    def value(self):
        return None

    def postInitialize(self, wrappers):
        pass


class DsgParameterWidgetFactory(QgsProcessingParameterWidgetFactoryInterface):
    def __init__(self, widgetType, key=None):
        super().__init__()
        self._widgetType = widgetType
        # nome com que a fábrica é registrada: o widget_type, ou o tipo do
        # parâmetro (ver PARAMETER_TYPES)
        self._key = key or widgetType

    def parameterType(self):
        return self._key

    def createWidgetWrapper(self, parameter, type):
        return wrapperClass(self._widgetType)(parameter, type)


_registered = []


def registerWidgetFactories():
    """
    Registra uma fábrica por widget_type no registro de interface do
    Processing. Só com interface: no qgis_process não há diálogo. Idempotente.
    """
    if _registered:
        return
    registry = QgsGui.processingGuiRegistry()
    keys = [(widgetType, widgetType) for widgetType in WIDGET_TYPES]
    keys += list(PARAMETER_TYPES.items())
    for key, widgetType in keys:
        factory = DsgParameterWidgetFactory(widgetType, key)
        # o registro fica com a fábrica (/Transfer/); a referência aqui é para
        # removê-la no unload
        if registry.addParameterWidgetFactory(factory):
            _registered.append(factory)


def unregisterWidgetFactories():
    registry = QgsGui.processingGuiRegistry()
    while _registered:
        registry.removeParameterWidgetFactory(_registered.pop())
