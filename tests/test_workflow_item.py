# -*- coding: utf-8 -*-
import unittest

from qgis.testing import start_app

start_app()

from pathlib import Path
from unittest.mock import MagicMock, patch


from DsgTools.core.DSGToolsWorkflow.workflowItem import (
    DSGToolsWorkflowItem,
    ExecutionStatus,
    FlagSettings,
    Metadata,
    ModelExecutionOutput,
    ModelSource,
    load_from_json,
)

# modelo de produção (configuracoes_producao, edgv_orto 2.5): só é carregado
MODELS_DIR = Path(__file__).parent / "testing_datasets" / "workflow"


# ---------------------------------------------------------------------------
# Patch iface so clearOutputs() doesn't crash in headless tests
# ---------------------------------------------------------------------------
class ComIfaceFalso(unittest.TestCase):
    """Troca o iface do workflowItem por um mock: clearOutputs() o usa."""

    def setUp(self):
        import DsgTools.core.DSGToolsWorkflow.workflowItem as _wi

        patcher = patch.object(_wi, "iface", MagicMock())
        patcher.start()
        self.addCleanup(patcher.stop)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------
def simple_model_xml():
    model_path = MODELS_DIR / "identifica_overlaps_linhas.model3"
    return model_path.read_text(encoding="utf-8")


def flag_settings_halt():
    return FlagSettings(
        onFlagsRaised="halt",
        modelCanHaveFalsePositiveFlags=False,
        loadOutput=False,
        flagLayerNames=[],
    )


def model_source(simple_model_xml):
    return ModelSource(type="xml", data=simple_model_xml)


def workflow_item(model_source, flag_settings_halt):
    return DSGToolsWorkflowItem(
        displayName="Test Item",
        flags=flag_settings_halt,
        pauseAfterExecution=False,
        source=model_source,
        metadata=Metadata(originalName="test_model"),
        tooltip="Test tooltip",
    )


# ---------------------------------------------------------------------------
# ExecutionStatus
# ---------------------------------------------------------------------------
class TestExecutionStatus(ComIfaceFalso):
    def test_all_values_are_strings(self):
        for status in ExecutionStatus:
            assert isinstance(status, str)

    def test_initial_value(self):
        assert ExecutionStatus.INITIAL == "initial"

    def test_running_value(self):
        assert ExecutionStatus.RUNNING == "running"

    def test_failed_value(self):
        assert ExecutionStatus.FAILED == "failed"

    def test_canceled_value(self):
        assert ExecutionStatus.CANCELED == "canceled"

    def test_finished_value(self):
        assert ExecutionStatus.FINISHED == "finished"

    def test_finished_with_flags_value(self):
        assert ExecutionStatus.FINISHED_WITH_FLAGS == "finished with flags"

    def test_paused_before_running_value(self):
        assert ExecutionStatus.PAUSED_BEFORE_RUNNING == "paused before running"

    def test_ignore_flags_value(self):
        assert ExecutionStatus.IGNORE_FLAGS == "ignore flags"

    def test_can_construct_from_string(self):
        assert ExecutionStatus("initial") is ExecutionStatus.INITIAL

    def test_all_eight_members_exist(self):
        assert len(ExecutionStatus) == 8


# ---------------------------------------------------------------------------
# FlagSettings
# ---------------------------------------------------------------------------
class TestFlagSettings(ComIfaceFalso):
    def test_valid_on_flags_raised(self):
        for value in ["halt", "warn", "ignore"]:
            with self.subTest(value=value):
                fs = FlagSettings(
                    onFlagsRaised=value,
                    modelCanHaveFalsePositiveFlags=False,
                    loadOutput=False,
                    flagLayerNames=[],
                )
                assert fs.onFlagsRaised == value

    def test_invalid_on_flags_raised_raises_value_error(self):
        with self.assertRaises(ValueError):
            FlagSettings(
                onFlagsRaised="stop",
                modelCanHaveFalsePositiveFlags=False,
                loadOutput=False,
                flagLayerNames=[],
            )

    def test_empty_string_raises_value_error(self):
        with self.assertRaises(ValueError):
            FlagSettings(
                onFlagsRaised="",
                modelCanHaveFalsePositiveFlags=False,
                loadOutput=False,
                flagLayerNames=[],
            )

    def test_flag_layer_names_stored(self):
        fs = FlagSettings(
            onFlagsRaised="halt",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=True,
            flagLayerNames=["flags_a", "flags_b"],
        )
        assert fs.flagLayerNames == ["flags_a", "flags_b"]

    def test_model_can_have_false_positive_flags_true(self):
        fs = FlagSettings(
            onFlagsRaised="warn",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=False,
            flagLayerNames=[],
        )
        assert fs.modelCanHaveFalsePositiveFlags is True

    def test_load_output_field(self):
        fs = FlagSettings(
            onFlagsRaised="ignore",
            modelCanHaveFalsePositiveFlags=False,
            loadOutput=True,
            flagLayerNames=[],
        )
        assert fs.loadOutput is True


# ---------------------------------------------------------------------------
# ModelExecutionOutput
# ---------------------------------------------------------------------------
class TestModelExecutionOutput(ComIfaceFalso):
    def test_default_status_is_initial(self):
        out = ModelExecutionOutput()
        assert out.status == ExecutionStatus.INITIAL

    def test_status_coerced_from_string(self):
        out = ModelExecutionOutput(status="finished")
        assert out.status == ExecutionStatus.FINISHED

    def test_status_coerced_canceled_from_string(self):
        out = ModelExecutionOutput(status="canceled")
        assert out.status == ExecutionStatus.CANCELED

    def test_default_execution_time_is_zero(self):
        out = ModelExecutionOutput()
        assert out.executionTime == 0.0

    def test_default_execution_message_is_empty(self):
        out = ModelExecutionOutput()
        assert out.executionMessage == ""

    def test_as_dict_contains_expected_keys(self):
        out = ModelExecutionOutput()
        d = out.as_dict()
        assert {"executionTime", "executionMessage", "status", "result"} <= set(d)

    def test_as_dict_status_matches(self):
        out = ModelExecutionOutput(status=ExecutionStatus.FINISHED)
        assert out.as_dict()["status"] == ExecutionStatus.FINISHED

    def test_as_dict_execution_time_matches(self):
        out = ModelExecutionOutput(executionTime=3.14)
        assert out.as_dict()["executionTime"] == 3.14

    def test_as_dict_empty_result_gives_empty_dict(self):
        out = ModelExecutionOutput()
        assert out.as_dict()["result"] == {}


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — initial state
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemInitialState(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)
        self.flag_settings_halt = flag_settings_halt()
        self.workflow_item = workflow_item(self.model_source, self.flag_settings_halt)

    def test_initial_status_is_initial(self):
        assert self.workflow_item.getStatus() == ExecutionStatus.INITIAL

    def test_display_name_stored(self):
        assert self.workflow_item.displayName == "Test Item"

    def test_current_task_is_none_initially(self):
        assert self.workflow_item.currentTask is None

    def test_get_flag_names_empty(self):
        assert self.workflow_item.getFlagNames() == []

    def test_flags_can_have_false_positive_false(self):
        assert self.workflow_item.flagsCanHaveFalsePositiveResults() is False

    def test_get_description_returns_tooltip(self):
        assert self.workflow_item.getDescription() == "Test tooltip"

    def test_get_description_returns_string(self):
        assert isinstance(self.workflow_item.getDescription(), str)

    def test_load_output_false(self):
        assert self.workflow_item.loadOutput() is False

    def test_model_is_set(self):
        assert self.workflow_item.model is not None


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — flag names
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemFlagNames(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)

    def test_flag_names_from_settings(self):
        fs = FlagSettings(
            onFlagsRaised="warn",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=False,
            flagLayerNames=["layer_a", "layer_b"],
        )
        item = DSGToolsWorkflowItem(
            displayName="Item",
            flags=fs,
            pauseAfterExecution=False,
            source=self.model_source,
            metadata=Metadata(originalName="test"),
            tooltip="tip",
        )
        assert item.getFlagNames() == ["layer_a", "layer_b"]

    def test_flags_can_have_false_positive_true(self):
        fs = FlagSettings(
            onFlagsRaised="warn",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=False,
            flagLayerNames=[],
        )
        item = DSGToolsWorkflowItem(
            displayName="Item",
            flags=fs,
            pauseAfterExecution=False,
            source=self.model_source,
            metadata=Metadata(originalName="test"),
            tooltip="tip",
        )
        assert item.flagsCanHaveFalsePositiveResults() is True


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — status transitions
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemStatusTransitions(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)
        self.flag_settings_halt = flag_settings_halt()
        self.workflow_item = workflow_item(self.model_source, self.flag_settings_halt)

    def test_change_status_to_running(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.RUNNING, "started")
        assert self.workflow_item.getStatus() == ExecutionStatus.RUNNING

    def test_change_status_to_failed(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.FAILED, "error")
        assert self.workflow_item.getStatus() == ExecutionStatus.FAILED

    def test_change_status_accepts_string_value(self):
        self.workflow_item.changeCurrentStatus("finished", "done")
        assert self.workflow_item.getStatus() == ExecutionStatus.FINISHED

    def test_change_status_updates_execution_message(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.RUNNING, "my message")
        assert self.workflow_item.executionOutput.executionMessage == "my message"

    def test_change_status_updates_execution_time(self):
        self.workflow_item.changeCurrentStatus(
            ExecutionStatus.FINISHED, "done", executionTime=3.14
        )
        assert self.workflow_item.executionOutput.executionTime == 3.14

    def test_change_status_without_time_leaves_time_unchanged(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.RUNNING)
        assert self.workflow_item.executionOutput.executionTime == 0.0

    def test_pause_before_running_sets_paused_status(self):
        self.workflow_item.pauseBeforeRunning()
        assert self.workflow_item.getStatus() == ExecutionStatus.PAUSED_BEFORE_RUNNING

    def test_cancel_with_no_task_is_a_no_op(self):
        # cancelCurrentTask returns early when currentTask is None
        self.workflow_item.cancelCurrentTask()
        assert self.workflow_item.getStatus() == ExecutionStatus.INITIAL

    def test_cancel_with_task_sets_canceled_status(self):
        self.workflow_item.currentTask = MagicMock()
        self.workflow_item.cancelCurrentTask()
        assert self.workflow_item.getStatus() == ExecutionStatus.CANCELED

    def test_cancel_clears_current_task(self):
        self.workflow_item.currentTask = MagicMock()
        self.workflow_item.cancelCurrentTask()
        assert self.workflow_item.currentTask is None


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — ignore flags toggle
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemIgnoreFlags(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)
        self.flag_settings_halt = flag_settings_halt()
        self.workflow_item = workflow_item(self.model_source, self.flag_settings_halt)

    def test_no_op_when_false_positive_not_allowed(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.FINISHED_WITH_FLAGS)
        self.workflow_item.setCurrentStateToIgnoreFlags()
        assert self.workflow_item.getStatus() == ExecutionStatus.FINISHED_WITH_FLAGS

    def test_toggles_to_ignore_when_false_positive_allowed(self):
        fs = FlagSettings(
            onFlagsRaised="warn",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=False,
            flagLayerNames=[],
        )
        item = DSGToolsWorkflowItem(
            displayName="Item",
            flags=fs,
            pauseAfterExecution=False,
            source=self.model_source,
            metadata=Metadata(originalName="test"),
            tooltip="tip",
        )
        item.changeCurrentStatus(ExecutionStatus.FINISHED_WITH_FLAGS)
        item.setCurrentStateToIgnoreFlags()
        assert item.getStatus() == ExecutionStatus.IGNORE_FLAGS

    def test_toggles_back_to_finished_with_flags(self):
        fs = FlagSettings(
            onFlagsRaised="warn",
            modelCanHaveFalsePositiveFlags=True,
            loadOutput=False,
            flagLayerNames=[],
        )
        item = DSGToolsWorkflowItem(
            displayName="Item",
            flags=fs,
            pauseAfterExecution=False,
            source=self.model_source,
            metadata=Metadata(originalName="test"),
            tooltip="tip",
        )
        item.changeCurrentStatus(ExecutionStatus.IGNORE_FLAGS)
        item.setCurrentStateToIgnoreFlags()
        assert item.getStatus() == ExecutionStatus.FINISHED_WITH_FLAGS


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — reset
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemReset(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)
        self.flag_settings_halt = flag_settings_halt()
        self.workflow_item = workflow_item(self.model_source, self.flag_settings_halt)

    def test_reset_returns_to_initial_status(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.FAILED, "error")
        self.workflow_item.resetItem()
        assert self.workflow_item.getStatus() == ExecutionStatus.INITIAL

    def test_reset_clears_execution_message(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.FAILED, "some error")
        self.workflow_item.resetItem()
        assert self.workflow_item.executionOutput.executionMessage == ""

    def test_reset_clears_current_task(self):
        self.workflow_item.currentTask = MagicMock()
        self.workflow_item.resetItem()
        assert self.workflow_item.currentTask is None

    def test_reset_reloads_model(self):
        original_model = self.workflow_item.model
        self.workflow_item.resetItem()
        assert self.workflow_item.model is not None
        assert self.workflow_item.model is not original_model


# ---------------------------------------------------------------------------
# DSGToolsWorkflowItem — serialization
# ---------------------------------------------------------------------------
class TestDSGToolsWorkflowItemSerialization(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()
        self.model_source = model_source(self.simple_model_xml)
        self.flag_settings_halt = flag_settings_halt()
        self.workflow_item = workflow_item(self.model_source, self.flag_settings_halt)

    def test_set_status_from_dict_sets_status(self):
        data = {
            "result": {},
            "executionTime": 1.5,
            "executionMessage": "done",
            "status": "finished",
        }
        self.workflow_item.setStatusFromDict(data)
        assert self.workflow_item.getStatus() == ExecutionStatus.FINISHED

    def test_set_status_from_dict_sets_execution_time(self):
        data = {
            "result": {},
            "executionTime": 2.5,
            "executionMessage": "done",
            "status": "finished",
        }
        self.workflow_item.setStatusFromDict(data)
        assert self.workflow_item.executionOutput.executionTime == 2.5

    def test_execution_status_as_dict_has_status_key(self):
        d = self.workflow_item.executionStatusAsDict()
        assert "status" in d

    def test_execution_status_as_dict_status_is_initial(self):
        d = self.workflow_item.executionStatusAsDict()
        assert d["status"] == ExecutionStatus.INITIAL

    def test_execution_status_as_dict_after_status_change(self):
        self.workflow_item.changeCurrentStatus(ExecutionStatus.FINISHED, "ok")
        d = self.workflow_item.executionStatusAsDict()
        assert d["status"] == ExecutionStatus.FINISHED

    def test_as_dict_contains_display_name(self):
        d = self.workflow_item.as_dict()
        assert d["displayName"] == "Test Item"

    def test_as_dict_contains_flags(self):
        d = self.workflow_item.as_dict()
        assert "flags" in d
        assert d["flags"]["onFlagsRaised"] == "halt"

    def test_as_dict_contains_source(self):
        d = self.workflow_item.as_dict()
        assert "source" in d
        assert d["source"]["type"] == "xml"


# ---------------------------------------------------------------------------
# load_from_json
# ---------------------------------------------------------------------------
class TestLoadFromJson(ComIfaceFalso):
    def setUp(self):
        super().setUp()
        self.simple_model_xml = simple_model_xml()

    def _item_dict(self, xml):
        return {
            "displayName": "Test",
            "flags": {
                "onFlagsRaised": "halt",
                "modelCanHaveFalsePositiveFlags": False,
                "loadOutput": False,
                "flagLayerNames": [],
            },
            "pauseAfterExecution": False,
            "source": {"type": "xml", "data": xml},
            "metadata": {"originalName": "test"},
            "tooltip": "tip",
        }

    def test_returns_workflow_item_instance(self):
        item = load_from_json(self._item_dict(self.simple_model_xml))
        assert isinstance(item, DSGToolsWorkflowItem)

    def test_display_name_preserved(self):
        item = load_from_json(self._item_dict(self.simple_model_xml))
        assert item.displayName == "Test"

    def test_flags_on_flags_raised_preserved(self):
        item = load_from_json(self._item_dict(self.simple_model_xml))
        assert item.flags.onFlagsRaised == "halt"

    def test_pause_after_execution_preserved(self):
        d = self._item_dict(self.simple_model_xml)
        d["pauseAfterExecution"] = True
        item = load_from_json(d)
        assert item.pauseAfterExecution is True

    def test_flag_layer_names_preserved(self):
        d = self._item_dict(self.simple_model_xml)
        d["flags"]["flagLayerNames"] = ["lyr_a"]
        item = load_from_json(d)
        assert item.getFlagNames() == ["lyr_a"]

    def test_metadata_original_name_preserved(self):
        item = load_from_json(self._item_dict(self.simple_model_xml))
        assert item.metadata.originalName == "test"

    def test_initial_status_after_load(self):
        item = load_from_json(self._item_dict(self.simple_model_xml))
        assert item.getStatus() == ExecutionStatus.INITIAL

    def test_invalid_flags_raises_value_error(self):
        d = self._item_dict(self.simple_model_xml)
        d["flags"]["onFlagsRaised"] = "invalid"
        with self.assertRaises(ValueError):
            load_from_json(d)


if __name__ == "__main__":
    unittest.main()
