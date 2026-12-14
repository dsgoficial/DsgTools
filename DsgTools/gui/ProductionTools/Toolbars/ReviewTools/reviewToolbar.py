# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2022-08-11
        git sha              : $Format:%H$
        copyright            : (C) 2022 by Philipe Borba - Cartographic Engineer @ Brazilian Army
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
from typing import List, Optional

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
    QgsFeature,
    QgsExpression,
)
from qgis.gui import QgsMapTool, QgisInterface
from qgis.PyQt.QtCore import QEvent, QMetaType, QSettings, QSize, pyqtSignal, pyqtSlot
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox, QPushButton, QWidget

from .review_ui import Ui_ReviewToolbar

# Providers where a commit is a versioned save: on `dsgversioning` (SAP 3.0)
# every commitChanges is one POST to the service and one new generation of
# the activity clone, and the SAP Operador "Desfazer último salvamento" undoes
# the last generation. A commit per click made each review mark a save, so
# the undo hit the mark instead of the operator's edit (D15). On these
# providers the marks accumulate in the edit buffer of the grid and are saved
# once (savePendingMarks). Other providers (postgres, ogr, memory) keep the
# commit per click: there a commit is a plain transaction, and saving at once
# keeps the marks if QGIS dies.
BUFFERED_MARK_PROVIDERS = {"dsgversioning"}
# Custom property set on the grid while it holds only unsaved review marks:
# whoever checks pending edits before a versioned operation (the SAP Operador
# undo) can tell them from the operator's edits.
PENDING_MARKS_PROPERTY = "DsgTools/reviewMarksPending"


class ReviewToolbar(QWidget, Ui_ReviewToolbar):
    idxChanged = pyqtSignal(int)
    ZoomToNext, PanToNext, DoNothing = range(3)

    def __init__(self, iface: QgisInterface, parent: Optional[QWidget] = None):
        """
        Constructor
        """
        super(ReviewToolbar, self).__init__(parent)
        self.setupUi(self)
        self.parent = parent
        self.splitter.hide()
        self.iface = iface
        # self.iface.currentLayerChanged.connect(self.enableScale)

        self.canvas = self.iface.mapCanvas()
        self.mMapLayerComboBox.layerChanged.connect(self.visitedFieldComboBox.setLayer)
        self.mMapLayerComboBox.layerChanged.connect(self.rankFieldComboBox.setLayer)
        self.setToolTip("")
        self.visitedFieldComboBox.setToolTip(self.tr("Set visited field"))
        self.visitedFieldComboBox.setAllowEmptyFieldName(True)
        self.rankFieldComboBox.setToolTip(self.tr("Set rank field"))
        self.rankFieldComboBox.setAllowEmptyFieldName(True)
        self.zoomComboBox.setCurrentIndex(ReviewToolbar.PanToNext)
        icon_path = ":/plugins/DsgTools/icons/attributeSelector.png"
        text = self.tr("DSGTools: Mark tile as done")
        self.applyPushButtonAction = self.add_action(
            icon_path, text, self.applyPushButton.click, parent=self.parent
        )
        self.iface.registerMainWindowAction(self.applyPushButtonAction, "")

        text = self.tr("DSGTools: Mark tile as done")
        self.previousTileAction = self.add_action(
            icon_path=":/plugins/DsgTools/icons/backInspect.png",
            text=self.tr("DSGTools: Go to previous tile"),
            callback=self.previousTileButton.click,
            parent=self.parent,
        )
        self.iface.registerMainWindowAction(self.previousTileAction, "")

        self.nextTileAction = self.add_action(
            icon_path=":/plugins/DsgTools/icons/nextInspect.png",
            text=self.tr("DSGTools: Go to next tile"),
            callback=self.nextTileButton.click,
            parent=self.parent,
        )
        self.iface.registerMainWindowAction(self.nextTileAction, "")

        self.resetPushButtonAction = self.add_action(
            icon_path=":/plugins/DsgTools/icons/reset.png",
            text=self.tr("DSGTools: Reset visited tiles on review toolbar"),
            callback=self.resetPushButton.click,
            parent=self.parent,
        )
        self.iface.registerMainWindowAction(self.resetPushButtonAction, "")

        # Saves the review marks kept in the edit buffer (versioned layers).
        self.saveReviewPushButton = QPushButton(self.splitter)
        self.saveReviewPushButton.setObjectName("saveReviewPushButton")
        self.saveReviewPushButton.setMinimumSize(QSize(24, 24))
        self.saveReviewPushButton.setMaximumSize(QSize(24, 24))
        self.saveReviewPushButton.setIcon(
            QgsApplication.getThemeIcon("/mActionSaveEdits.svg")
        )
        self.saveReviewPushButton.setIconSize(QSize(16, 16))
        self.saveReviewPushButton.setToolTip(self.tr("Save review marks"))
        self.saveReviewPushButton.clicked.connect(lambda: self.savePendingMarks())
        self.saveReviewPushButtonAction = self.add_action(
            icon_path="",
            text=self.tr("DSGTools: Save review marks"),
            callback=self.saveReviewPushButton.click,
            parent=self.parent,
        )
        self.iface.registerMainWindowAction(self.saveReviewPushButtonAction, "")

        self.mMapLayerComboBox.setAllowEmptyLayer(True)
        self.mMapLayerComboBox.setCurrentIndex(0)
        self.currentTile = None
        self.originalValueList = self.getValueListFromQsettings()
        # Id of the grid whose edit buffer holds unsaved review marks.
        self.pendingLayerId = None
        self.mMapLayerComboBox.layerChanged.connect(self.onReviewLayerChanged)
        # Saves the marks before QGIS asks about unsaved edits on exit, and
        # before a project is cleared or the grid removed.
        mainWindow = self.iface.mainWindow()
        if mainWindow is not None:
            mainWindow.installEventFilter(self)
        QgsProject.instance().aboutToBeCleared.connect(self.savePendingMarksSilently)
        QgsProject.instance().layersWillBeRemoved.connect(self.onLayersWillBeRemoved)

    def add_action(
        self,
        icon_path: str,
        text: str,
        callback: QAction,
        parent: Optional[QWidget] = None,
    ) -> QAction:
        icon = QIcon(icon_path)
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        if parent:
            parent.addAction(action)
        return action

    def enableTool(self, enabled: bool = True) -> None:
        allowed = (
            False
            if enabled == None or not isinstance(enabled, QgsVectorLayer)
            else True
        )
        toggled = self.reviewPushButton.isChecked()
        enabled = allowed and toggled
        self.applyPushButton.setEnabled(enabled)

    @pyqtSlot(int, name="on_rankFieldComboBox_currentIndexChanged")
    def validateRankField(self, idx: int) -> bool:
        if idx in (-1, 0):
            return False
        fieldName = self.rankFieldComboBox.itemText(idx)
        fieldList = [
            field
            for field in self.rankFieldComboBox.fields()
            if field.name() == fieldName
        ]
        if len(fieldList) == 0 or fieldList[0].type() != QMetaType.Type.Int:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr(
                    "Invalid rank field! Select an integer field with unique ordered items."
                ),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            self.rankFieldComboBox.setCurrentIndex(0)
            return False
        return True

    @pyqtSlot(int, name="on_visitedFieldComboBox_currentIndexChanged")
    def validateVisitedField(self, idx: int) -> bool:
        if idx in (-1, 0):
            return False
        fieldName = self.visitedFieldComboBox.itemText(idx)
        fieldList = [
            field
            for field in self.visitedFieldComboBox.fields()
            if field.name() == fieldName
        ]
        if len(fieldList) == 0 or fieldList[0].type() != QMetaType.Type.Bool:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr("Invalid attribute filter! Select a boolean field."),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            self.visitedFieldComboBox.setCurrentIndex(0)
            return False
        return True

    def on_preparePushButton_clicked(self) -> None:
        currentLayer = self.mMapLayerComboBox.currentLayer()
        if currentLayer is None:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr("Select a layer to prepare the environment!"),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            return
        if self.visitedFieldComboBox.currentIndex() == 0:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr("Invalid attribute filter! Select a boolean field."),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            return
        if not self.validateVisitedField(self.visitedFieldComboBox.currentIndex()):
            return
        if self.rankFieldComboBox.currentIndex() == 0:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr(
                    "Invalid rank field! Select an integer field with unique ordered items."
                ),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            return
        if not self.validateRankField(self.rankFieldComboBox.currentIndex()):
            return

        overviewWidget = self.getOverviewWidget()
        if overviewWidget is not None:
            overviewWidget.show()
        root = QgsProject.instance().layerTreeRoot()
        currentLayerFromTreeRoot = next(
            (n for n in root.findLayers() if n.layerId() == currentLayer.id()),
            None,
        )
        if currentLayerFromTreeRoot is not None:
            currentLayerFromTreeRoot.setCustomProperty("overview", 1)
        fieldList = [
            field
            for field in self.visitedFieldComboBox.fields()
            if field.name() == self.visitedFieldComboBox.currentField()
        ]
        if len(fieldList) == 0 or fieldList[0].type() != QMetaType.Type.Bool:
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr("Invalid attribute filter!"),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            return
        currentField = fieldList[0]
        self.applyStyle(currentLayer, currentField.name())
        self.addCurrentLayerToGenericSelectionBlackList()
        currentLayer.setReadOnly(True)

    def getOverviewWidget(self) -> None:
        itemList = [
            i
            for i in self.iface.mainWindow().children()
            if i.objectName() == "Overview"
        ]
        return None if len(itemList) == 0 else itemList[0]

    def applyStyle(self, lyr: QgsVectorLayer, fieldName: str) -> None:
        stylePath = self.createTempStyle(fieldName)
        lyr.loadNamedStyle(stylePath, True)
        lyr.triggerRepaint()
        self.deleteTempStyle(stylePath)

    def createTempStyle(self, fieldName: str) -> None:
        currentPath = os.path.dirname(os.path.abspath(__file__))
        templatePath = os.path.join(currentPath, "grid_style.qml")
        tempOutputPath = os.path.join(currentPath, "grid_style_temp.qml")
        with open(templatePath) as f:
            templateFile = f.read()
        templateFile = templateFile.replace('attr="visited"', f'attr="{fieldName}"')
        with open(tempOutputPath, "w") as f:
            f.write(templateFile)
        return tempOutputPath

    def deleteTempStyle(self, tempStylePath: str) -> None:
        os.remove(tempStylePath)

    @pyqtSlot(bool, name="on_reviewPushButton_toggled")
    def toggleBar(self, toggled: Optional[bool] = None) -> None:
        """
        Shows/Hides the tool bar
        """
        toggled = self.reviewPushButton.isChecked() if toggled is None else toggled
        if toggled:
            self.splitter.show()
        else:
            self.splitter.hide()
            # Deactivating the review closes the batch of marks.
            self.savePendingMarks(quiet=True)

    @pyqtSlot(bool)
    def on_previousTileButton_clicked(self) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        rankField = self.rankFieldComboBox.currentField()
        if not rankField:
            return
        visitedField = self.visitedFieldComboBox.currentField()
        if not visitedField:
            return
        request = self.getFeatureRequest(
            rankField, expression=f"{visitedField} = False", ascending=True
        )
        featDict = {feat.id(): feat for feat in layer.getFeatures(request)}
        featIdList = sorted(featDict.keys(), reverse=False)
        nFeats = len(featDict)
        if nFeats == 0:
            self.iface.messageBar().pushMessage(
                title=self.tr("Info!"),
                text=self.tr("All tiles already visited!"),
                level=Qgis.MessageLevel.Info,
                duration=2,
            )
            return
        currentIdx = (
            featIdList.index(self.currentTile) if self.currentTile in featIdList else 0
        )
        nextFeature = featDict[featIdList[(currentIdx - 1)]]
        if self.zoomComboBox.currentIndex() == ReviewToolbar.ZoomToNext:
            self.zoomToFeature(nextFeature)
        else:
            self.panToFeature(nextFeature)
        self.currentTile = nextFeature.id()

    @pyqtSlot(bool)
    def on_nextTileButton_clicked(self) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        rankField = self.rankFieldComboBox.currentField()
        if not rankField:
            return
        visitedField = self.visitedFieldComboBox.currentField()
        if not visitedField:
            return
        request = self.getFeatureRequest(
            rankField, expression=f"{visitedField} = False", ascending=True
        )
        featDict = {feat.id(): feat for feat in layer.getFeatures(request)}
        featIdList = sorted(featDict.keys(), reverse=False)
        nFeats = len(featDict)
        if nFeats == 0:
            self.iface.messageBar().pushMessage(
                title=self.tr("Info!"),
                text=self.tr("All tiles already visited!"),
                level=Qgis.MessageLevel.Info,
                duration=2,
            )
            return
        currentIdx = (
            featIdList.index(self.currentTile) if self.currentTile in featIdList else -1
        )
        nextFeature = featDict[featIdList[(currentIdx + 1) % nFeats]]
        if self.zoomComboBox.currentIndex() == ReviewToolbar.ZoomToNext:
            self.zoomToFeature(nextFeature)
        else:
            self.panToFeature(nextFeature)
        self.currentTile = nextFeature.id()

    @pyqtSlot(bool)
    def on_resetPushButton_clicked(self) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        visitedField = self.visitedFieldComboBox.currentField()
        if not visitedField:
            return
        if (
            not QMessageBox.question(
                self,
                self.tr("DSGTools Review Toolbar: Confirm action"),
                self.tr("Would you like to set all features from grid as unvisited?"),
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Ok
        ):
            return
        visitedIdx = layer.fields().indexOf(visitedField)
        if visitedIdx == -1:
            return
        request = QgsFeatureRequest().setFlags(
            Qgis.FeatureRequestFlag.NoGeometry
        ).setSubsetOfAttributes([visitedIdx])
        changes = {
            feat.id(): {visitedIdx: False} for feat in layer.getFeatures(request)
        }
        self.applyMarks(
            layer, changes, self.tr("Could not reset the visited tiles: {0}")
        )

    @pyqtSlot(bool)
    def on_applyPushButton_clicked(self) -> None:
        if not self.visitedFieldComboBox.currentField():
            self.iface.messageBar().pushMessage(
                title=self.tr("Warning!"),
                text=self.tr("Invalid attribute filter! Select a boolean field."),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )
            return
        selectedFeatures = self.getSelectedFeatures()
        featList = (
            selectedFeatures
            if selectedFeatures != []
            else self.getFeaturesFromCursorBoundingBox()
        )
        if featList == []:
            return
        self.setFeaturesAsVisited(featList)
        nextFeat = self.getNextFeature(featList[0])
        if nextFeat is None:
            self.iface.messageBar().pushMessage(
                title=self.tr("Info!"),
                text=self.tr("All tiles already visited!"),
                level=Qgis.MessageLevel.Info,
                duration=2,
            )
            return
        if self.zoomComboBox.currentIndex() == ReviewToolbar.ZoomToNext:
            self.zoomToFeature(nextFeat)
        elif self.zoomComboBox.currentIndex() == ReviewToolbar.PanToNext:
            self.panToFeature(nextFeat)
        else:
            self.iface.mapCanvas().refresh()
        currentField = self.rankFieldComboBox.currentField()
        if currentField is None:
            return
        self.currentTile = nextFeat.id()

    def getSelectedFeatures(self) -> List[QgsFeature]:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return []
        return [feat for feat in layer.selectedFeatures()]

    def getFeaturesFromCursorBoundingBox(self) -> List[QgsFeature]:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return []
        bbox = self.getBoundingBoxFromCursor(layer)
        return [feat for feat in layer.getFeatures(bbox)]

    def getBoundingBoxFromCursor(self, layer: QgsVectorLayer) -> QgsRectangle:
        rect = self.getCursorRect()
        bbRect = self.iface.mapCanvas().mapSettings().mapToLayerCoordinates(layer, rect)
        return bbRect

    def getCursorRect(self):
        p = QgsMapTool(self.iface.mapCanvas()).toMapCoordinates(
            self.iface.mapCanvas().mouseLastXY()
        )
        w = self.iface.mapCanvas().mapUnitsPerPixel() * 10
        return QgsRectangle(p.x() - w, p.y() - w, p.x() + w, p.y() + w)

    def setFeaturesAsVisited(self, featureList: List[QgsFeature]) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        visitedField = self.visitedFieldComboBox.currentField()
        if not visitedField or layer.fields().indexOf(visitedField) == -1:
            return
        dateTimeFieldList = [
            field.name()
            for field in layer.fields()
            if field.type() == QMetaType.Type.QDateTime
        ]
        dateTimeField = None if dateTimeFieldList == [] else dateTimeFieldList[0]
        visitedIdx = layer.fields().indexOf(visitedField)
        dateTimeIdx = (
            -1 if dateTimeField is None else layer.fields().indexOf(dateTimeField)
        )
        currentDateTime = QgsExpression(" $now ").evaluate()
        changes = dict()
        for feat in featureList:
            attributes = {visitedIdx: not feat[visitedField]}
            if dateTimeIdx != -1:
                attributes[dateTimeIdx] = currentDateTime
            changes[feat.id()] = attributes
        self.applyMarks(
            layer, changes, self.tr("Could not mark the tile as done: {0}")
        )

    def buffersMarks(self, layer: QgsVectorLayer) -> bool:
        """True when the marks stay in the edit buffer until savePendingMarks
        (versioned providers, see BUFFERED_MARK_PROVIDERS)."""
        return layer is not None and layer.providerType() in BUFFERED_MARK_PROVIDERS

    def applyMarks(self, layer: QgsVectorLayer, changes: dict, errorText: str) -> bool:
        """Writes `changes` ({fid: {field index: value}}) as one undoable edit
        command. On versioned providers the command stays in the edit buffer
        (one save later, savePendingMarks); on the others it is committed now,
        as before."""
        if not changes:
            return True
        buffered = self.buffersMarks(layer)
        wasEditable = layer.isEditable()
        layer.setReadOnly(False)
        if not wasEditable and not layer.startEditing():
            self.pushReviewError(errorText, [self.tr("the layer cannot be edited.")])
            layer.setReadOnly(True)
            return False
        layer.beginEditCommand(self.tr("DSGTools review tool"))
        try:
            for fid, attributes in changes.items():
                for idx, value in attributes.items():
                    layer.changeAttributeValue(fid, idx, value)
            layer.endEditCommand()
        except Exception as e:
            layer.destroyEditCommand()
            if not wasEditable and not layer.isModified():
                layer.rollBack()
                layer.setReadOnly(True)
            self.pushReviewError(errorText, [str(e)])
            return False
        if buffered:
            self.trackPendingMarks(layer)
            return True
        success = layer.commitChanges()
        errors = [] if success else layer.commitErrors()
        if not success:
            if layer.isEditable():
                layer.rollBack()
            self.pushReviewError(errorText, errors)
        layer.setReadOnly(True)
        return success

    def pushReviewError(self, errorText: str, errors: List[str]) -> None:
        self.iface.messageBar().pushMessage(
            title=self.tr("Error!"),
            text=errorText.format(" ".join(errors)),
            level=Qgis.MessageLevel.Critical,
            duration=5,
        )

    def pendingMarksLayer(self) -> Optional[QgsVectorLayer]:
        """The grid whose edit buffer holds unsaved review marks, or None."""
        if self.pendingLayerId is None:
            return None
        layer = QgsProject.instance().mapLayer(self.pendingLayerId)
        if not isinstance(layer, QgsVectorLayer) or not layer.isEditable():
            self.clearPendingMarks(layer)
            return None
        return layer

    def trackPendingMarks(self, layer: QgsVectorLayer) -> None:
        if self.pendingLayerId is not None and self.pendingLayerId != layer.id():
            # One grid at a time: the batch of the former grid closes here.
            self.savePendingMarks(quiet=True)
        if self.pendingLayerId != layer.id():
            self.pendingLayerId = layer.id()
            # Saved or discarded elsewhere (the QGIS save button, the SAP
            # Operador finalization, which commits without leaving the edit
            # mode): nothing is pending any more.
            layer.editingStopped.connect(self.onPendingLayerEditingStopped)
            layer.afterCommitChanges.connect(self.onPendingLayerEditingStopped)
        layer.setCustomProperty(PENDING_MARKS_PROPERTY, True)

    def clearPendingMarks(self, layer: Optional[QgsVectorLayer] = None) -> None:
        layer = (
            QgsProject.instance().mapLayer(self.pendingLayerId)
            if layer is None and self.pendingLayerId is not None
            else layer
        )
        if isinstance(layer, QgsVectorLayer):
            layer.removeCustomProperty(PENDING_MARKS_PROPERTY)
            for signal in (layer.editingStopped, layer.afterCommitChanges):
                try:
                    signal.disconnect(self.onPendingLayerEditingStopped)
                except (TypeError, RuntimeError):
                    pass
        self.pendingLayerId = None

    def onPendingLayerEditingStopped(self) -> None:
        layer = (
            QgsProject.instance().mapLayer(self.pendingLayerId)
            if self.pendingLayerId is not None
            else None
        )
        self.clearPendingMarks(layer)
        if isinstance(layer, QgsVectorLayer) and not layer.isEditable():
            layer.setReadOnly(True)

    def savePendingMarks(self, quiet: bool = False) -> bool:
        """Saves the review marks kept in the edit buffer of the grid: one
        commit, so one save (one generation) on versioned providers. On
        failure the marks stay in the buffer, to be saved again."""
        layer = self.pendingMarksLayer()
        if layer is None:
            if not quiet:
                self.iface.messageBar().pushMessage(
                    title=self.tr("Info!"),
                    text=self.tr("There are no unsaved review marks."),
                    level=Qgis.MessageLevel.Info,
                    duration=2,
                )
            return True
        if not layer.isModified():
            layer.rollBack()
            self.clearPendingMarks(layer)
            layer.setReadOnly(True)
            return True
        if layer.commitChanges():
            self.clearPendingMarks(layer)
            layer.setReadOnly(True)
            return True
        self.pushReviewError(
            self.tr("Could not save the review marks: {0}"), layer.commitErrors()
        )
        return False

    def savePendingMarksSilently(self, *args) -> None:
        self.savePendingMarks(quiet=True)

    def onReviewLayerChanged(self, layer) -> None:
        if self.pendingLayerId is not None and (
            layer is None or layer.id() != self.pendingLayerId
        ):
            self.savePendingMarks(quiet=True)

    def onLayersWillBeRemoved(self, items) -> None:
        if self.pendingLayerId is None:
            return
        ids = [item if isinstance(item, str) else item.id() for item in items]
        if self.pendingLayerId in ids:
            self.savePendingMarks(quiet=True)

    def eventFilter(self, obj, event) -> bool:
        # QGIS asks about unsaved edits when its window closes; the review
        # marks are saved before that question.
        # (The filter is installed only on the QGIS main window.)
        if event.type() == QEvent.Type.Close and self.pendingLayerId is not None:
            self.savePendingMarks(quiet=True)
        return super(ReviewToolbar, self).eventFilter(obj, event)

    def getNextFeature(self, currentFeature, forward=True) -> QgsFeature:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        rankField = self.rankFieldComboBox.currentField()
        if not rankField:
            return
        visitedField = self.visitedFieldComboBox.currentField()
        if not visitedField:
            return
        # we first try to get the next local feature
        if currentFeature is not None:
            expression = (
                f"{visitedField} = False and {rankField} > {currentFeature[rankField]} "
                if forward
                else f"{visitedField} = False and {rankField} < {currentFeature[rankField]} "
            )
            request = self.getFeatureRequest(rankField, expression=expression, limit=1)
            nextFeat = next(layer.getFeatures(request), None)
            if nextFeat is not None:
                return nextFeat
        # if there is no next local feature, we search globally, but this search can also return None
        request = self.getFeatureRequest(
            rankField,
            expression=f"{visitedField} = False",
            ascending=True if forward else False,
            limit=1,
        )
        return next(layer.getFeatures(request), None)

    def getFeatureRequest(
        self,
        rankField: str,
        expression: str,
        ascending: bool = True,
        limit: Optional[int] = None,
    ):
        request = QgsFeatureRequest().setFilterExpression(expression)
        orderby = QgsFeatureRequest.OrderBy(
            [QgsFeatureRequest.OrderByClause(rankField, ascending=ascending)]
        )
        request.setOrderBy(orderby)
        if limit is not None:
            request.setLimit(limit)
        return request

    def zoomToFeature(self, feat: QgsFeature) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        bbox = feat.geometry().boundingBox()
        bbox.grow(min(bbox.width(), bbox.height()) * 0.4)
        epsg = self.iface.mapCanvas().mapSettings().destinationCrs().authid()
        crsDest = QgsCoordinateReferenceSystem(epsg)
        srid = layer.crs().authid()
        crsSrc = QgsCoordinateReferenceSystem(
            srid
        )  # here we have to put authid, not srid
        # Creating a transformer
        coordinateTransformer = QgsCoordinateTransform(
            crsSrc, crsDest, QgsProject.instance()
        )
        newBox = coordinateTransformer.transform(bbox)
        self.iface.mapCanvas().setExtent(newBox)
        self.iface.mapCanvas().refresh()

    def panToFeature(self, feat: QgsFeature) -> None:
        layer = self.mMapLayerComboBox.currentLayer()
        if layer is None:
            return
        self.iface.mapCanvas().panToFeatureIds(layer, [feat.id()])

    def addCurrentLayerToGenericSelectionBlackList(self, layer=None):
        layer = self.mMapLayerComboBox.currentLayer() if layer is None else layer
        if layer is None:
            return
        self.addLayerNameToGenericSelectionBlackList(layer.name())

    @pyqtSlot(QgsVectorLayer, name="on_mMapLayerComboBox_layerChanged")
    def removeLayerFromGenericSelectionBlackList(self, layer=None):
        layer = self.mMapLayerComboBox.currentLayer() if layer is None else layer
        if layer is None:
            return
        if self.mMapLayerComboBox.currentIndex() == 0:
            return
        self.removeLayerNameToGenericSelectionBlackList(layer.name())

    @pyqtSlot(bool)
    def on_setActiveLayerPushButton_clicked(self):
        activeLayer = self.iface.activeLayer()
        if isinstance(activeLayer, QgsVectorLayer):
            self.mMapLayerComboBox.setLayer(activeLayer)
        else:
            self.iface.messageBar().pushMessage(
                self.tr("Warning!"),
                self.tr("Active layer is not valid to be used in this tool."),
                level=Qgis.MessageLevel.Warning,
                duration=2,
            )

    def addLayerNameToGenericSelectionBlackList(self, layerName: str):
        settings = QSettings()
        settings.beginGroup("PythonPlugins/DsgTools/Options")
        valueList = [i for i in settings.value("valueList").split(";") if i != ""]
        if layerName in valueList:
            return
        valueList.append(layerName)
        settings.setValue("valueList", ";".join(valueList))
        settings.endGroup()

    def removeLayerNameToGenericSelectionBlackList(self, layerName):
        settings = QSettings()
        settings.beginGroup("PythonPlugins/DsgTools/Options")
        valueList = [
            i for i in (settings.value("valueList") or "").split(";") if i != ""
        ]
        # (list.pop(str) raised TypeError on every call that got here, and the
        # early return left the settings group open.)
        if layerName in valueList and layerName not in self.originalValueList:
            valueList.remove(layerName)
            settings.setValue("valueList", ";".join(valueList))
        settings.endGroup()

    def getValueListFromQsettings(self):
        settings = QSettings()
        settings.beginGroup("PythonPlugins/DsgTools/Options")
        valueList = [i for i in settings.value("valueList").split(";") if i != ""]
        settings.endGroup()
        return valueList

    def restoreOriginalValueList(self):
        settings = QSettings()
        settings.beginGroup("PythonPlugins/DsgTools/Options")
        valueList = self.originalValueList
        settings.setValue("valueList", ";".join(valueList))
        settings.endGroup()

    def unload(self) -> None:
        # The plugin goes away: the marks in the buffer are saved first.
        self.savePendingMarks(quiet=True)
        try:
            self.iface.mainWindow().removeEventFilter(self)
        except (AttributeError, RuntimeError):
            pass
        for signal, slot in (
            (QgsProject.instance().aboutToBeCleared, self.savePendingMarksSilently),
            (QgsProject.instance().layersWillBeRemoved, self.onLayersWillBeRemoved),
        ):
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        try:
            self.iface.unregisterMainWindowAction(self.saveReviewPushButtonAction)
        except:
            pass
        self.restoreOriginalValueList()
        try:
            self.iface.unregisterMainWindowAction(self.applyPushButtonAction)
        except:
            pass
        try:
            self.iface.unregisterMainWindowAction(self.previousTileAction)
        except:
            pass
        try:
            self.iface.unregisterMainWindowAction(self.nextTileAction)
        except:
            pass
        try:
            self.iface.unregisterMainWindowAction(self.resetPushButtonAction)
        except:
            pass

    def setState(
        self,
        layer: QgsVectorLayer,
        rankFieldName: str,
        visitedFieldName: str,
        zoomType: int = 1,
        currentTile: Optional[int] = None,
    ):
        self.mMapLayerComboBox.setLayer(layer)
        self.rankFieldComboBox.setField(rankFieldName)
        self.visitedFieldComboBox.setField(visitedFieldName)
        self.zoomComboBox.setCurrentIndex(int(zoomType))
        self.preparePushButton.click()
        if currentTile is None:
            return
        self.currentTile = currentTile

    def getToolState(self) -> dict:
        currentLayer = self.mMapLayerComboBox.currentLayer()
        return {
            "bar_is_toggled": self.reviewPushButton.isChecked(),
            "current_layer": currentLayer.id() if currentLayer is not None else None,
            "current_rank_field": self.rankFieldComboBox.currentField(),
            "current_visited_field": self.visitedFieldComboBox.currentField(),
            "current_zoom_type": self.zoomComboBox.currentIndex(),
            "current_tile": self.currentTile,
        }

    def setToolState(self, stateDict: dict) -> bool:
        isBarToggled = stateDict.get("bar_is_toggled", None)
        if isBarToggled is None:
            return False
        if isBarToggled:
            if not self.reviewPushButton.isChecked():
                self.reviewPushButton.click()
        currentLayerId = stateDict.get("current_layer", None)
        if currentLayerId is None:
            return False
        currentLayer = QgsProject.instance().mapLayers().get(currentLayerId, None)
        rankFieldName = stateDict.get("current_rank_field", None)
        if rankFieldName is None:
            return False
        visitedFieldName = stateDict.get("current_visited_field", None)
        if visitedFieldName is None:
            return False
        currentZoomType = stateDict.get("current_zoom_type", None)
        if currentZoomType is None:
            return False
        currentTile = stateDict.get("current_tile", None)
        self.setState(
            layer=currentLayer,
            rankFieldName=rankFieldName,
            visitedFieldName=visitedFieldName,
            zoomType=currentZoomType,
            currentTile=currentTile,
        )
        return True
