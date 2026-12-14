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

Pasta de modelos e designer de modelos do Processing, do QGIS 4.0 ao 4.4.

O QGIS 4.4 apagou o pacote Python processing.modeler (ModelerUtils e
ModelerDialog) e passou essas funções para a API em C++:
QgsProcessingUtils.modelFolders() e iface.openModelDesigner(). Até o 4.2 só
existe o caminho em Python. Os imports de processing.modeler ficam dentro das
funções, porque no 4.4 o módulo não existe e o import no topo derrubaria o
carregamento do plugin.
"""
from qgis.core import QgsProcessingModelAlgorithm, QgsProcessingUtils


def modelFolders():
    """Pastas de onde o Processing lê os modelos (.model3)."""
    if hasattr(QgsProcessingUtils, "modelFolders"):  # QGIS >= 4.4
        return QgsProcessingUtils.modelFolders()
    from processing.modeler.ModelerUtils import ModelerUtils

    return ModelerUtils.modelsFolders()


def defaultModelFolder():
    """Primeira pasta de modelos, a que o Processing usa para salvar."""
    return modelFolders()[0]


def openModelDesigner(filename):
    """Abre o arquivo de modelo `filename` no designer de modelos."""
    from qgis.utils import iface

    if hasattr(iface, "openModelDesigner"):  # QGIS >= 4.4
        model = QgsProcessingModelAlgorithm()
        model.fromFile(filename)
        # salvar no designer grava de volta no mesmo arquivo
        model.setSourceFilePath(filename)
        return iface.openModelDesigner(model)
    from processing.modeler.ModelerDialog import ModelerDialog

    dlg = ModelerDialog.create()
    dlg.loadModel(filename)
    dlg.show()
    dlg.activate()
    return dlg
