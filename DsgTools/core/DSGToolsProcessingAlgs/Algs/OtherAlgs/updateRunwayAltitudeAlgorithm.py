from typing import List
from qgis.PyQt.QtCore import QCoreApplication
from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingMultiStepFeedback,
    QgsProcessingParameterString,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterNumber,
    QgsVectorLayer,
    QgsRasterLayer,
    QgsCoordinateTransform,
    QgsProcessingException,
    QgsProject,
)
from DsgTools.core.DSGToolsProcessingAlgs.algRunner import AlgRunner


class UpdateRunwayAltitudeAlgorithm(QgsProcessingAlgorithm):
    INPUT_LAYERS = "INPUT_LAYERS"
    ALTITUDE_FIELD = "ALTITUDE_FIELD"
    INPUT_DEM = "INPUT_DEM"
    DECIMALS = "DECIMALS"
    OUTPUT = "OUTPUT"

    def initAlgorithm(self, config):
        """
        Parameter setting.
        """
        self.addParameter(
            QgsProcessingParameterMultipleLayers(
                self.INPUT_LAYERS,
                self.tr("Input Layers"),
                QgsProcessing.SourceType.TypeVectorAnyGeometry,
            )
        )

        self.addParameter(
            QgsProcessingParameterString(
                self.ALTITUDE_FIELD,
                self.tr("Altitude field name"),
            )
        )

        self.addParameter(
            QgsProcessingParameterNumber(
                self.DECIMALS,
                self.tr("Round to how many decimal places (-1 to not round)"),
                type=QgsProcessingParameterNumber.Type.Integer,
                defaultValue=-1,
            )
        )

        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.INPUT_DEM,
                self.tr("Input DEM"),
            )
        )

    def updateLyrs(
        self,
        inputLyrs: List[QgsVectorLayer],
        altitudeField,
        raster: QgsRasterLayer,
        decimals,
        context,
        feedback=None,
    ):
        """Samples the DEM at the centroid of each feature (in the DEM CRS)
        and writes the altitude through the EDIT BUFFER of the layer, in one
        undoable edit command per layer and without commit, as the correction
        algorithms of the workflows do (LayerHandler.updateOriginalLayerFeatures).
        The former direct provider write (dataProvider().changeAttributeValues)
        bypassed the buffer and the undo, and on a SAP 3.0 versioned layer
        (dsgversioning) was a save of its own. Works with any provider: the
        layers come from the project, never from a database connection."""
        layerIds = []
        nLayers = len(inputLyrs)
        for current, original_lyr in enumerate(inputLyrs):
            if feedback is not None:
                if feedback.isCanceled():
                    break
                feedback.setProgress(100 * current / nLayers if nLayers else 0)
            altitude = original_lyr.fields().indexFromName(altitudeField)
            if altitude == -1:
                if feedback is not None:
                    feedback.pushWarning(
                        self.tr("Layer {0} has no field {1}: skipped.").format(
                            original_lyr.name(), altitudeField
                        )
                    )
                continue
            toRaster = None
            if (
                raster.crs().isValid()
                and original_lyr.crs().isValid()
                and raster.crs() != original_lyr.crs()
            ):
                toRaster = QgsCoordinateTransform(
                    original_lyr.crs(), raster.crs(), QgsProject.instance()
                )
            data = {}
            for f in original_lyr.getFeatures():
                geom = f.geometry()
                if geom.isNull() or geom.isEmpty():
                    continue
                c = geom.centroid().asPoint()
                if toRaster is not None:
                    c = toRaster.transform(c)
                value, success = raster.dataProvider().sample(c, 1)
                if not success:
                    continue
                if decimals != -1:
                    value = round(value, decimals)
                if f[altitudeField] != value:
                    data[f.id()] = value
            if data:
                if not original_lyr.isEditable() and not original_lyr.startEditing():
                    raise QgsProcessingException(
                        self.tr("Layer {0} cannot be edited.").format(
                            original_lyr.name()
                        )
                    )
                original_lyr.beginEditCommand(self.tr("Update runway altitude"))
                for fid, value in data.items():
                    original_lyr.changeAttributeValue(fid, altitude, value)
                original_lyr.endEditCommand()
            layerIds.append(original_lyr.id())
        return layerIds

    def processAlgorithm(self, parameters, context, feedback):
        """
        Here is where the processing itself takes place.
        """
        multiStepFeedback = QgsProcessingMultiStepFeedback(3, feedback)
        multiStepFeedback.setCurrentStep(0)
        multiStepFeedback.pushInfo(self.tr("Starting..."))
        inputLyrList = self.parameterAsLayerList(parameters, self.INPUT_LAYERS, context)
        altitudeField = self.parameterAsString(parameters, self.ALTITUDE_FIELD, context)
        decimals = self.parameterAsInt(parameters, self.DECIMALS, context)
        raster = self.parameterAsRasterLayer(parameters, self.INPUT_DEM, context)
        self.algRunner = AlgRunner()
        multiStepFeedback.setCurrentStep(1)
        multiStepFeedback.pushInfo(self.tr("Updating field..."))
        layerIds = self.updateLyrs(
            inputLyrList, altitudeField, raster, decimals, context, multiStepFeedback
        )
        multiStepFeedback.setCurrentStep(2)
        multiStepFeedback.pushInfo(self.tr("Complete."))
        return {self.OUTPUT: layerIds}

    def name(self):
        """
        Returns the algorithm name, used for identifying the algorithm. This
        string should be fixed for the algorithm, and must not be localised.
        The name should be unique within each provider. Names should contain
        lowercase alphanumeric characters only and no spaces or other
        formatting characters.
        """
        return "updaterunwayaltitudealgorithm"

    def displayName(self):
        """
        Returns the translated algorithm name, which should be used for any
        user-visible display of the algorithm name.
        """
        return self.tr("Update Runway Altitude")

    def group(self):
        """
        Returns the name of the group this algorithm belongs to. This string
        should be localised.
        """
        return self.tr("Utils")

    def groupId(self):
        """
        Returns the unique ID of the group this algorithm belongs to. This
        string should be fixed for the algorithm, and must not be localised.
        The group id should be unique within each provider. Group id should
        contain lowercase alphanumeric characters only and no spaces or other
        formatting characters.
        """
        return "DSGTools - Utils"

    def tr(self, string):
        return QCoreApplication.translate("updateRunwayAltitudeAlgorithm", string)

    def createInstance(self):
        return UpdateRunwayAltitudeAlgorithm()
