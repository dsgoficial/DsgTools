# -*- coding: utf-8 -*-
"""
Widgets próprios dos parâmetros de Processing, pelo registro de interface em C++.

O QGIS 4.4 apagou o processing.gui.wrappers e monta o diálogo (normal, em lote e
modelador) só pelo QgsGui.processingGuiRegistry(): um parâmetro cujo widget não
tem fábrica registrada some do diálogo, ou cai no widget padrão do tipo. Este
teste percorre os algoritmos do provider e, para cada parâmetro com widget
próprio, cria o wrapper pelo registro nos três modos, como o diálogo faz.

Roda pelo tests/run_local.py, que registra o provider.
"""
import unittest

from qgis.core import Qgis, QgsApplication, QgsProcessingContext
from qgis.gui import QgsGui
from qgis.testing import start_app

start_app()

from DsgTools.gui.ProcessingUI.dsgWidgetWrapper import (  # noqa: E402
    PARAMETER_TYPES,
    WIDGET_TYPES,
    registerWidgetFactories,
    unregisterWidgetFactories,
    wrapperClass,
)

MODES = (
    Qgis.ProcessingMode.Standard,
    Qgis.ProcessingMode.Batch,
    Qgis.ProcessingMode.Modeler,
)


def dsgtoolsParameters():
    """(algoritmo, parâmetro) de todo parâmetro com metadata widget_wrapper."""
    provider = QgsApplication.processingRegistry().providerById("dsgtools")
    if provider is None:
        raise unittest.SkipTest(
            "provider dsgtools não registrado (use tests/run_local.py)"
        )
    for alg in provider.algorithms():
        for param in alg.parameterDefinitions():
            if "widget_wrapper" in param.metadata():
                yield alg, param


class ProcessingWidgetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registerWidgetFactories()

    @classmethod
    def tearDownClass(cls):
        unregisterWidgetFactories()

    def test_metadata_e_dicionario(self):
        """
        O caminho de classe em texto só era lido pelo processing.gui.wrappers;
        no 4.4 o parâmetro com ele fica sem widget.
        """
        found = list(dsgtoolsParameters())
        self.assertTrue(found)
        for alg, param in found:
            with self.subTest(alg=alg.id(), param=param.name()):
                self.assertIsInstance(param.metadata()["widget_wrapper"], dict)

    def test_todo_widget_type_tem_classe(self):
        for widgetType in WIDGET_TYPES:
            with self.subTest(widgetType=widgetType):
                self.assertTrue(callable(wrapperClass(widgetType)))

    def test_registro_cria_o_widget_nos_tres_modos(self):
        registry = QgsGui.processingGuiRegistry()
        context = QgsProcessingContext()
        seen = set()
        for alg, param in dsgtoolsParameters():
            widgetType = param.metadata()["widget_wrapper"].get("widget_type")
            if widgetType is None or not widgetType.startswith("dsgtools_"):
                continue
            seen.add(widgetType)
            for mode in MODES:
                with self.subTest(alg=alg.id(), param=param.name(), mode=mode):
                    wrapper = registry.createParameterWidgetWrapper(param, mode)
                    self.assertIsNotNone(wrapper)
                    self.assertIsInstance(wrapper, wrapperClass(widgetType))
                    widget = wrapper.createWrappedWidget(context)
                    self.assertIsNotNone(widget)
                    # ler o valor do widget recém-criado não pode falhar
                    wrapper.parameterValue()
        # todo widget próprio declarado é usado por algum algoritmo
        self.assertEqual(seen, set(WIDGET_TYPES))

    def test_modelador_cria_o_widget(self):
        from qgis.core import QgsProcessingModelAlgorithm

        registry = QgsGui.processingGuiRegistry()
        model = QgsProcessingModelAlgorithm()
        context = QgsProcessingContext()
        for alg, param in dsgtoolsParameters():
            # o modelador acha a fábrica só pelo tipo do parâmetro; os de tipo
            # nativo (texto, cor) ficam com o widget nativo no modelador
            if param.type() not in PARAMETER_TYPES:
                continue
            with self.subTest(alg=alg.id(), param=param.name()):
                widget = registry.createModelerParameterWidget(
                    model, "x", param, context
                )
                self.assertIsNotNone(widget)

    def test_sem_fabrica_o_registro_nao_acha_o_widget(self):
        """Controle: o que o 4.4 faz quando o plugin não registra as fábricas."""
        unregisterWidgetFactories()
        try:
            registry = QgsGui.processingGuiRegistry()
            alg = QgsApplication.processingRegistry().algorithmById(
                "dsgtools:hierarchicalsnaplayeronlayer"
            )
            param = alg.parameterDefinition("SNAP_HIERARCHY")
            self.assertIsNone(
                registry.createParameterWidgetWrapper(
                    param, Qgis.ProcessingMode.Standard
                )
            )
        finally:
            registerWidgetFactories()


if __name__ == "__main__":
    unittest.main()
