# -*- coding: utf-8 -*-
"""Tests for the nested parameter builders (if / filter / switch / set)."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n")))

from nested_parameters import (
    build_filter_params,
    build_if_params,
    build_nested_parameters,
    build_set_params,
    build_switch_params,
)
from node_catalog import NODE_DEFINITIONS
from parameter_builders import normalize_workflow_parameters


class TestIfParams(unittest.TestCase):

    def test_the_value_lands_where_n8n_reads_it(self):
        params = build_if_params(
            {"leftValue": "={{ $json.status }}", "operation": "equals", "rightValue": "sucesso"},
            existing={"conditions": {"options": {"caseSensitive": True},
                                     "conditions": [{"leftValue": "={{ $json.status }}",
                                                     "rightValue": "success",
                                                     "operator": {"type": "string", "operation": "equals"}}],
                                     "combinator": "and"}},
        )
        cond = params["conditions"]["conditions"][0]
        self.assertEqual(cond["rightValue"], "sucesso")
        self.assertEqual(cond["leftValue"], "={{ $json.status }}")
        self.assertEqual(cond["operator"]["operation"], "equals")

    def test_no_flat_keys_leak_to_the_top_level(self):
        params = build_if_params({"leftValue": "a", "rightValue": "b", "operation": "equals"})
        self.assertNotIn("leftValue", params)
        self.assertNotIn("rightValue", params)
        self.assertNotIn("operation", params)

    def test_operator_type_is_kept_when_the_node_already_has_one(self):
        existing = {"conditions": {"conditions": [{"operator": {"type": "boolean", "operation": "equals"},
                                                   "leftValue": "x", "rightValue": True}]}}
        params = build_if_params({"operation": "notEquals", "rightValue": "false"}, existing=existing)
        cond = params["conditions"]["conditions"][0]
        self.assertEqual(cond["operator"]["type"], "boolean")
        self.assertEqual(cond["operator"]["operation"], "notEquals")
        self.assertIs(cond["rightValue"], False)

    def test_string_values_stay_strings(self):
        params = build_if_params({"leftValue": "a", "rightValue": "texto", "operation": "equals"})
        cond = params["conditions"]["conditions"][0]
        self.assertEqual(cond["rightValue"], "texto")
        self.assertEqual(cond["operator"]["type"], "string")

    def test_combinator_and_options_are_present(self):
        params = build_if_params({"leftValue": "a", "rightValue": "b"})
        self.assertEqual(params["conditions"]["combinator"], "and")
        self.assertIn("options", params["conditions"])

    def test_a_node_without_conditions_gets_one(self):
        params = build_if_params({"leftValue": "a", "rightValue": "b"})
        self.assertTrue(params["conditions"]["conditions"])

    def test_the_options_version_follows_the_node_type_version(self):
        # n8n reads options.version as
        #   $nodeVersion >= 2.4 ? 4 : $nodeVersion >= 2.3 ? 3 : ...
        # A wrong version means the condition is stored but never compared.
        self.assertEqual(
            build_if_params({"leftValue": "a", "rightValue": "b"}, node_version=2.4)
            ["conditions"]["options"]["version"], 4)
        self.assertEqual(
            build_if_params({"leftValue": "a", "rightValue": "b"}, node_version=2.3)
            ["conditions"]["options"]["version"], 3)
        self.assertEqual(
            build_if_params({"leftValue": "a", "rightValue": "b"}, node_version=2.2)
            ["conditions"]["options"]["version"], 2)
        self.assertEqual(
            build_if_params({"leftValue": "a", "rightValue": "b"}, node_version=2.1)
            ["conditions"]["options"]["version"], 1)

    def test_the_type_validation_marker_is_present(self):
        params = build_if_params({"leftValue": "a", "rightValue": "b"})
        options = params["conditions"]["options"]
        self.assertEqual(options["typeValidation"], "strict")
        self.assertTrue(options["caseSensitive"])
        self.assertIn("leftValue", options)

    def test_an_existing_options_version_is_corrected(self):
        existing = {"conditions": {"options": {"caseSensitive": True, "version": 2},
                                   "conditions": [{"leftValue": "a", "rightValue": "b"}]}}
        params = build_if_params({"leftValue": "a", "rightValue": "b"},
                                  existing=existing, node_version=2.4)
        self.assertEqual(params["conditions"]["options"]["version"], 4)


class TestFilterParams(unittest.TestCase):

    def test_the_value_lands_inside_the_condition(self):
        params = build_filter_params(
            {"leftValue": "={{ $json.active }}", "rightValue": "false"},
            existing={"conditions": {"conditions": [{"leftValue": "={{ $json.active }}",
                                                     "rightValue": True,
                                                     "operator": {"type": "boolean", "operation": "equals"}}]}},
        )
        cond = params["conditions"]["conditions"][0]
        self.assertIs(cond["rightValue"], False)
        self.assertNotIn("rightValue", params)


class TestSwitchParams(unittest.TestCase):

    def test_rules_json_becomes_an_object(self):
        params = build_switch_params({"mode": "rules", "numberOutputs": "3",
                                      "rules": '{"values": [{"conditions": {}}]}'})
        self.assertEqual(params["mode"], "rules")
        self.assertEqual(params["numberOutputs"], 3)
        self.assertIsInstance(params["rules"], dict)
        self.assertEqual(len(params["rules"]["values"]), 1)

    def test_invalid_json_is_kept_for_the_user_to_fix(self):
        params = build_switch_params({"rules": "{nao é json"})
        self.assertEqual(params["rules"], "{nao é json")

    def test_empty_rules(self):
        params = build_switch_params({"rules": ""})
        self.assertEqual(params["rules"], {"values": []})


class TestSetParams(unittest.TestCase):

    def test_assignments_go_to_the_n8n_shape(self):
        params = build_set_params({"assignments": [{"name": "status", "value": "ok", "type": "string"}]})
        self.assertEqual(
            params["assignments"],
            {"assignments": [{"name": "status", "value": "ok", "type": "string"}]},
        )

    def test_the_old_values_key_is_removed(self):
        params = build_set_params({"assignments": [{"name": "a", "value": "b", "type": "string"}]},
                                  existing={"values": {"a": "b"}})
        self.assertNotIn("values", params)


class TestBuildNestedParametersDispatch(unittest.TestCase):

    def test_known_type_uses_its_builder(self):
        params = build_nested_parameters("n8n-nodes-base.if", {"leftValue": "a", "rightValue": "b"})
        self.assertIn("conditions", params)

    def test_unknown_type_keeps_the_value_the_user_typed(self):
        # A node type without a nested shape keeps its values in plain
        # keys, so the value typed has to replace the old one. Keeping
        # the old value is what made the node come back with its default.
        existing = {"chatId": "123", "text": "antigo"}
        params = build_nested_parameters("n8n-nodes-base.telegram", {"text": "oi"}, existing)
        self.assertEqual(params["text"], "oi")
        self.assertEqual(params["chatId"], "123")


class TestNormalizeRepairsLegacyWorkflows(unittest.TestCase):

    def test_flat_if_values_are_moved_into_the_condition(self):
        nodes = [{
            "name": "if",
            "type": "n8n-nodes-base.if",
            "parameters": {
                "conditions": {"conditions": [{"leftValue": "={{ $json.status }}",
                                               "rightValue": "success",
                                               "operator": {"type": "string", "operation": "equals"}}]},
                "leftValue": "={{ $json.status }}",
                "rightValue": "sucesso",
            },
        }]
        changed = normalize_workflow_parameters(nodes)
        self.assertEqual(changed, 1)
        cond = nodes[0]["parameters"]["conditions"]["conditions"][0]
        self.assertEqual(cond["rightValue"], "sucesso")
        self.assertNotIn("rightValue", nodes[0]["parameters"])
        self.assertNotIn("leftValue", nodes[0]["parameters"])

    def test_a_correct_if_is_left_alone(self):
        # The condition is right and the node says version 2.4, so
        # nothing has to be changed.
        nodes = [{
            "name": "if",
            "type": "n8n-nodes-base.if",
            "typeVersion": 2.4,
            "parameters": {"conditions": {"options": {"version": 4, "caseSensitive": True,
                                                     "typeValidation": "strict",
                                                     "leftValue": ""},
                                          "conditions": [{"leftValue": "a", "rightValue": "b",
                                                          "operator": {"type": "string", "operation": "equals"}}],
                                          "combinator": "and"}},
        }]
        self.assertEqual(normalize_workflow_parameters(nodes), 0)

    def test_the_credential_reference_survives(self):
        nodes = [{
            "name": "enviamsg",
            "type": "n8n-nodes-base.telegram",
            "credentials": {"telegramApi": {"id": "881VXr43CBat1jLH", "name": "Telegram Boletim"}},
            "parameters": {"chatId": "629988007"},
        }]
        normalize_workflow_parameters(nodes)
        self.assertEqual(nodes[0]["credentials"]["telegramApi"]["id"], "881VXr43CBat1jLH")


if __name__ == "__main__":
    unittest.main()
