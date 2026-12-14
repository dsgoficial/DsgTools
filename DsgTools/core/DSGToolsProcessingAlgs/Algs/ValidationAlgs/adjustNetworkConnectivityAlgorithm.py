# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2018-09-06
        git sha              : $Format:%H$
        copyright            : (C) 2018 by Philipe Borba - Cartographic Engineer @ Brazilian Army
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
from qgis.PyQt.QtCore import QCoreApplication

from DsgTools.core.GeometricTools.layerHandler import LayerHandler
from qgis.analysis import QgsGeometrySnapper
from qgis.core import (
    QgsFeature,
    QgsFeatureRequest,
    QgsGeometry,
    QgsProcessing,
    QgsProcessingMultiStepFeedback,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterDistance,
    QgsProcessingParameterVectorLayer,
    QgsProcessingFeatureSourceDefinition,
    QgsProcessingUtils,
    QgsRectangle,
    QgsSpatialIndex,
    QgsVectorLayer,
)

from ...algRunner import AlgRunner
from .validationAlgorithm import ValidationAlgorithm


class AdjustNetworkConnectivityAlgorithm(ValidationAlgorithm):
    INPUT = "INPUT"
    SELECTED = "SELECTED"
    TOLERANCE = "TOLERANCE"

    def initAlgorithm(self, config):
        """
        Parameter setting.
        """
        self.addParameter(
            QgsProcessingParameterVectorLayer(
                self.INPUT,
                self.tr("Input layer"),
                [QgsProcessing.SourceType.TypeVectorLine],
            )
        )
        self.addParameter(
            QgsProcessingParameterBoolean(
                self.SELECTED, self.tr("Process only selected features")
            )
        )
        self.addParameter(
            QgsProcessingParameterDistance(
                self.TOLERANCE,
                self.tr("Snap radius"),
                parentParameterName=self.INPUT,
                minValue=0,
                defaultValue=1.0,
            )
        )

    def processAlgorithm(self, parameters, context, feedback):
        """
        Here is where the processing itself takes place.
        """
        layerHandler = LayerHandler()
        algRunner = AlgRunner()
        inputLyr = self.parameterAsVectorLayer(parameters, self.INPUT, context)
        onlySelected = self.parameterAsBool(parameters, self.SELECTED, context)
        tol = self.parameterAsDouble(parameters, self.TOLERANCE, context)
        if inputLyr is None or inputLyr.featureCount() == 0:
            return {}

        # Atualizado: de 10 para 11 passos (5 passos na consolidação ao invés de 4)
        multiStepFeedback = QgsProcessingMultiStepFeedback(11, feedback)

        multiStepFeedback.setCurrentStep(0)
        multiStepFeedback.pushInfo(
            self.tr("Identifying dangles on {layer}...").format(layer=inputLyr.name())
        )
        dangleLyr = algRunner.runIdentifyDangles(
            inputLyr,
            tol,
            context,
            feedback=multiStepFeedback,
            onlySelected=onlySelected,
        )
        if dangleLyr.featureCount() == 0:
            return {}

        multiStepFeedback.setCurrentStep(1)
        if multiStepFeedback.isCanceled():
            return {}
        layerHandler.filterDangles(dangleLyr, tol, feedback=multiStepFeedback)

        multiStepFeedback.setCurrentStep(2)
        if multiStepFeedback.isCanceled():
            return {}
        algRunner.runCreateSpatialIndex(
            inputLyr=dangleLyr,
            context=context,
            feedback=multiStepFeedback,
            is_child_algorithm=True,
        )

        multiStepFeedback.setCurrentStep(3)
        if multiStepFeedback.isCanceled():
            return {}
        multiStepFeedback.pushInfo(self.tr("Finding original segments"))
        if not inputLyr.hasSpatialIndex():
            algRunner.runCreateSpatialIndex(
                inputLyr=inputLyr,
                context=context,
                feedback=multiStepFeedback,
                is_child_algorithm=True,
            )
        originalSegments = algRunner.runExtractByLocation(
            inputLyr=inputLyr,
            intersectLyr=dangleLyr,
            context=context,
            predicate=[algRunner.Disjoint],
            feedback=multiStepFeedback,
            is_child_algorithm=True,
        )

        multiStepFeedback.setCurrentStep(4)
        if multiStepFeedback.isCanceled():
            return {}
        algRunner.runCreateSpatialIndex(
            inputLyr=originalSegments,
            context=context,
            feedback=multiStepFeedback,
            is_child_algorithm=True,
        )

        multiStepFeedback.setCurrentStep(5)
        if multiStepFeedback.isCanceled():
            return {}
        multiStepFeedback.pushInfo(
            self.tr("Snapping layer {layer} to dangles...").format(
                layer=inputLyr.name()
            )
        )
        snappedDangles = self.snapDanglesToTargets(
            dangleLyr=dangleLyr,
            originalSegments=QgsProcessingUtils.mapLayerFromString(
                originalSegments, context
            ),
            tol=tol,
            inputLyr=inputLyr,
            onlySelected=onlySelected,
        )

        multiStepFeedback.setCurrentStep(6)
        if multiStepFeedback.isCanceled():
            return {}
        algRunner.runSnapLayerOnLayer(
            inputLayer=inputLyr,
            referenceLayer=snappedDangles,
            tol=tol,
            context=context,
            feedback=multiStepFeedback,
            onlySelected=onlySelected,
            behavior=algRunner.PreferClosestInsertExtraVerticesWhereRequired,
        )

        # NOVOS PASSOS: Consolidação de coordenadas de nós
        multiStepFeedback.setCurrentStep(7)
        if multiStepFeedback.isCanceled():
            return {}
        multiStepFeedback.pushInfo(
            self.tr("Building network structure for coordinate consolidation...")
        )

        # Extrair vértices do layer após o snap
        # Precisamos passar o layer com selected features se onlySelected=True
        edgesForConsolidation = (
            inputLyr
            if not onlySelected
            else QgsProcessingFeatureSourceDefinition(inputLyr.id(), True)
        )

        multiStepFeedback.setCurrentStep(8)
        if multiStepFeedback.isCanceled():
            return {}
        multiStepFeedback.pushInfo(
            self.tr("Consolidating node coordinates to ensure exact matches...")
        )

        try:
            import networkx as nx
            from DsgTools.core.GeometricTools import graphHandler
        except ImportError as e:
            multiStepFeedback.pushWarning(
                self.tr(
                    "Required library not available ({error}). Skipping coordinate consolidation step."
                ).format(error=str(e))
            )
            return {}

        # Verificar se o campo 'featid' já existe no inputLyr
        fieldNames = [field.name() for field in inputLyr.fields()]
        idFieldName = "featid" if "featid" not in fieldNames else "temp_featid"

        # Passar o layer original (inputLyr) não o QgsProcessingFeatureSourceDefinition
        (
            nodeConsolidationDict,
            edgeFeatIdToNodeDict,
        ) = graphHandler.consolidate_network_nodes(
            nx=nx,
            edgesLayer=inputLyr,  # Sempre passar o layer original
            tolerance=tol,
            context=context,
            feedback=multiStepFeedback,
            idFieldName=idFieldName,  # Passar o nome do campo
        )

        multiStepFeedback.setCurrentStep(9)
        if multiStepFeedback.isCanceled():
            return {}

        if edgeFeatIdToNodeDict:
            multiStepFeedback.pushInfo(
                self.tr(
                    "Applying consolidated coordinates to {count} features..."
                ).format(count=len(edgeFeatIdToNodeDict))
            )

            # Aplicar as coordenadas consolidadas
            if not inputLyr.isEditable():
                inputLyr.startEditing()

            inputLyr.beginEditCommand(
                self.tr("Consolidating node coordinates on {layer}").format(
                    layer=inputLyr.name()
                )
            )

            graphHandler.apply_node_consolidation_to_layer(
                inputLayer=inputLyr,
                edgeFeatIdToNodeDict=edgeFeatIdToNodeDict,
                feedback=multiStepFeedback,
            )

            inputLyr.endEditCommand()
        else:
            multiStepFeedback.pushInfo(
                self.tr(
                    "No node consolidation needed - all coordinates already match exactly."
                )
            )

        return {}

    def snapDanglesToTargets(
        self, dangleLyr, originalSegments, tol, inputLyr, onlySelected=False
    ):
        """
        Ajusta cada ponta solta ao ponto mais próximo das linhas que não tocam
        pontas, como o native:snapgeometries no modo "prefer closest point, don't
        insert new vertices", e funde num só os alvos a menos de tol um do outro.
        Dois alvos a menos de tol não podem entrar juntos no snap da entrada: com
        InsertExtraVerticesWhereRequired, o snapper insere o alvo vizinho no último
        segmento da linha, que passa a ir e voltar sobre a base. A ponta cujo alvo
        foi fundido é movida aqui ao alvo que ficou, porque ele pode estar a mais de
        tol dela e o snap da entrada não a alcançaria.
        Retorna a camada de pontos com os alvos, referência do snap da entrada.
        """
        snapper = QgsGeometrySnapper(originalSegments)
        targetIdx = QgsSpatialIndex()
        targetList = []
        moveDict = dict()
        for feat in dangleLyr.getFeatures():
            geom = feat.geometry()
            if geom is None or geom.isEmpty():
                continue
            dangle = geom.asPoint()
            snapped = snapper.snapGeometry(
                geom, tol, QgsGeometrySnapper.SnapMode.PreferClosestNoExtraVertices
            ).asPoint()
            searchRect = QgsRectangle(snapped, snapped).buffered(tol)
            nearIds = [
                i
                for i in targetIdx.intersects(searchRect)
                if targetList[i].distance(snapped) <= tol
            ]
            if nearIds:
                nearest = min(nearIds, key=lambda i: targetList[i].distance(snapped))
                target = targetList[nearest]
            else:
                target = snapped
                targetIdx.addFeature(len(targetList), QgsRectangle(snapped, snapped))
                targetList.append(snapped)
            if target != dangle:
                moveDict[(dangle.x(), dangle.y())] = target
        self.moveDanglesToTargets(inputLyr, moveDict, onlySelected)
        targetLyr = QgsVectorLayer("Point", "targets", "memory")
        targetLyr.setCrs(dangleLyr.crs())
        targetFeats = []
        for point in targetList:
            targetFeat = QgsFeature()
            targetFeat.setGeometry(QgsGeometry.fromPointXY(point))
            targetFeats.append(targetFeat)
        targetLyr.dataProvider().addFeatures(targetFeats)
        targetLyr.updateExtents()
        return targetLyr

    def moveDanglesToTargets(self, inputLyr, moveDict, onlySelected=False):
        """
        Move para o alvo os vértices da entrada que estão exatamente na ponta solta
        (só a própria linha tem vértice ali, senão a ponta não seria solta).
        """
        if not moveDict:
            return
        selectedIds = set(inputLyr.selectedFeatureIds()) if onlySelected else None
        if not inputLyr.isEditable():
            inputLyr.startEditing()
        inputLyr.beginEditCommand(self.tr("Moving dangles to their targets"))
        for (x, y), target in moveDict.items():
            request = QgsFeatureRequest().setFilterRect(
                QgsRectangle(x, y, x, y).buffered(1e-9)
            )
            for feat in inputLyr.getFeatures(request):
                if selectedIds is not None and feat.id() not in selectedIds:
                    continue
                geom = feat.geometry()
                vertexIdxList = [
                    i
                    for i, vertex in enumerate(geom.vertices())
                    if vertex.x() == x and vertex.y() == y
                ]
                if not vertexIdxList:
                    continue
                for i in vertexIdxList:
                    geom.moveVertex(target.x(), target.y(), i)
                inputLyr.changeGeometry(feat.id(), geom)
        inputLyr.endEditCommand()

    def name(self):
        """
        Returns the algorithm name, used for identifying the algorithm. This
        string should be fixed for the algorithm, and must not be localised.
        The name should be unique within each provider. Names should contain
        lowercase alphanumeric characters only and no spaces or other
        formatting characters.
        """
        return "adjustnetworkconnectivity"

    def displayName(self):
        """
        Returns the translated algorithm name, which should be used for any
        user-visible display of the algorithm name.
        """
        return self.tr("Adjust Network Connectivity")

    def group(self):
        """
        Returns the name of the group this algorithm belongs to. This string
        should be localised.
        """
        return self.tr("QA Tools: Network Processes")

    def groupId(self):
        """
        Returns the unique ID of the group this algorithm belongs to. This
        string should be fixed for the algorithm, and must not be localised.
        The group id should be unique within each provider. Group id should
        contain lowercase alphanumeric characters only and no spaces or other
        formatting characters.
        """
        return "DSGTools - QA Tools: Network Processes"

    def tr(self, string):
        return QCoreApplication.translate("AdjustNetworkConnectivityAlgorithm", string)

    def createInstance(self):
        return AdjustNetworkConnectivityAlgorithm()
