# -*- coding: utf-8 -*-
"""
Tests for SpatialRule (DsgTools/core/GeometricTools/spatialRelationsHandler.py).

SpatialRule is a pure-Python wrapper that validates and stores spatial rule
attributes. These tests exercise its validation and property-setting logic
with no database or canvas dependency.
"""
import unittest

from qgis.testing import start_app

start_app()


from DsgTools.core.GeometricTools.spatialRelationsHandler import SpatialRule


def rule():
    return SpatialRule(checkLoadedLayer=False)


# ---------------------------------------------------------------------------
# Rule name
# ---------------------------------------------------------------------------
class TestRuleName(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_validate_valid_name(self):
        assert self.rule.validateRuleName("my rule")

    def test_validate_empty_string_is_invalid(self):
        assert not self.rule.validateRuleName("")

    def test_validate_non_string_is_invalid(self):
        assert not self.rule.validateRuleName(123)
        assert not self.rule.validateRuleName(None)

    def test_set_valid_name(self):
        assert self.rule.setRuleName("flood")
        assert self.rule.ruleName() == "flood"

    def test_set_invalid_name_does_not_update(self):
        self.rule.setRuleName("original")
        self.rule.setRuleName("")
        assert self.rule.ruleName() == "original"

    def test_rule_name_is_valid_after_set(self):
        self.rule.setRuleName("valid")
        assert self.rule.ruleNameIsValid()

    def test_rule_name_invalid_before_set(self):
        assert not self.rule.ruleNameIsValid()


# ---------------------------------------------------------------------------
# Layer names
# ---------------------------------------------------------------------------
class TestLayerNames(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_validate_non_empty_string(self):
        assert self.rule.validateLayerName("some_layer", checkLoaded=False)

    def test_validate_empty_string_is_invalid(self):
        assert not self.rule.validateLayerName("", checkLoaded=False)

    def test_set_layer_a_valid(self):
        assert self.rule.setLayerA("roads", checkLoaded=False)
        assert self.rule.layerA() == "roads"

    def test_set_layer_a_empty_does_not_update(self):
        self.rule.setLayerA("original", checkLoaded=False)
        self.rule.setLayerA("", checkLoaded=False)
        assert self.rule.layerA() == "original"

    def test_layer_a_valid_after_set(self):
        self.rule.setLayerA("rivers", checkLoaded=False)
        assert self.rule.layerAIsValid(checkLoaded=False)

    def test_layer_b_independent_from_a(self):
        self.rule.setLayerA("layer_a", checkLoaded=False)
        self.rule.setLayerB("layer_b", checkLoaded=False)
        assert self.rule.layerA() == "layer_a"
        assert self.rule.layerB() == "layer_b"

    def test_layer_b_starts_empty(self):
        assert self.rule.layerB() == ""


# ---------------------------------------------------------------------------
# Filter expressions
# ---------------------------------------------------------------------------
class TestFilterExpressions(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_empty_filter_is_valid(self):
        assert self.rule.validateFilterExpression("")

    def test_valid_qgis_expression(self):
        assert self.rule.validateFilterExpression('"field" = 1')

    def test_invalid_expression_is_rejected(self):
        assert not self.rule.validateFilterExpression("(((unclosed")

    def test_set_filter_a_valid(self):
        assert self.rule.setFilterA("")
        assert self.rule.filterA() == ""

    def test_set_filter_a_valid_expression(self):
        assert self.rule.setFilterA('"type" = 1')
        assert self.rule.filterA() == '"type" = 1'

    def test_set_filter_a_invalid_does_not_update(self):
        self.rule.setFilterA('"type" = 1')
        self.rule.setFilterA("(((")
        assert self.rule.filterA() == '"type" = 1'

    def test_filter_a_and_b_independent(self):
        self.rule.setFilterA('"a" = 1')
        self.rule.setFilterB('"b" = 2')
        assert self.rule.filterA() == '"a" = 1'
        assert self.rule.filterB() == '"b" = 2'


# ---------------------------------------------------------------------------
# DE-9IM usage flag
# ---------------------------------------------------------------------------
class TestDE9IM(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_default_use_de9im_is_false(self):
        assert not self.rule.useDE9IM()

    def test_set_use_de9im_true(self):
        self.rule.setUseDE9IM(True)
        assert self.rule.useDE9IM()

    def test_set_use_de9im_false(self):
        self.rule.setUseDE9IM(True)
        self.rule.setUseDE9IM(False)
        assert not self.rule.useDE9IM()

    def test_non_bool_is_rejected(self):
        result = self.rule.setUseDE9IM("yes")
        assert not result
        assert not self.rule.useDE9IM()


# ---------------------------------------------------------------------------
# Cardinality
# ---------------------------------------------------------------------------
class TestCardinality(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_validate_standard_cardinality(self):
        # cardinality follows pattern "min..max"
        assert self.rule.validateCardinality("1..1")

    def test_cardinality_starts_empty(self):
        assert self.rule.cardinality() == ""

    def test_set_valid_cardinality(self):
        self.rule.setCardinality("1..1")
        assert self.rule.cardinality() == "1..1"


# ---------------------------------------------------------------------------
# asDict / validate / isValid
# ---------------------------------------------------------------------------
class TestAsDictAndIsValid(unittest.TestCase):
    def setUp(self):
        self.rule = rule()

    def test_as_dict_returns_dict(self):
        assert isinstance(self.rule.asDict(), dict)

    def test_fully_configured_rule_is_valid(self):
        from DsgTools.core.GeometricTools.spatialRelationsHandler import (
            SpatialRelationsHandler,
        )

        predicates = SpatialRelationsHandler().availablePredicates()
        self.rule.setRuleName("test_rule")
        self.rule.setLayerA("layer_a", checkLoaded=False)
        self.rule.setLayerB("layer_b", checkLoaded=False)
        self.rule.setFilterA("")
        self.rule.setFilterB("")
        self.rule.setPredicateEnum(next(iter(predicates)))
        self.rule.setCardinality("1..1")
        assert self.rule.isValid()

    def test_rule_without_name_is_invalid(self):
        self.rule.setLayerA("a", checkLoaded=False)
        self.rule.setLayerB("b", checkLoaded=False)
        assert not self.rule.ruleNameIsValid()

    def test_rule_without_layers_is_invalid(self):
        self.rule.setRuleName("incomplete")
        assert not self.rule.layerAIsValid()
        assert not self.rule.layerBIsValid()


# ---------------------------------------------------------------------------
# Constructor keyword shortcuts
# ---------------------------------------------------------------------------
class TestConstructorShortcuts(unittest.TestCase):
    def test_name_set_via_constructor(self):
        rule = SpatialRule(name="my_rule", checkLoadedLayer=False)
        assert rule.ruleName() == "my_rule"

    def test_layer_a_set_via_constructor(self):
        rule = SpatialRule(layer_a="roads", checkLoadedLayer=False)
        assert rule.layerA() == "roads"

    def test_filter_a_set_via_constructor(self):
        rule = SpatialRule(filter_a='"x" = 1', checkLoadedLayer=False)
        assert rule.filterA() == '"x" = 1'

    def test_use_de9im_set_via_constructor(self):
        rule = SpatialRule(useDE9IM=True, checkLoadedLayer=False)
        assert rule.useDE9IM()


if __name__ == "__main__":
    unittest.main()
