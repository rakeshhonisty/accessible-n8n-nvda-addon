# -*- coding: utf-8 -*-
"""Tests for the n8n 2.x schedule parameter format."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n")))

from parameter_builders import (
    build_schedule_trigger_params,
    normalize_workflow_parameters,
)
from api_client import N8nApiClient


class TestScheduleTriggerParams(unittest.TestCase):

    def test_minutes_produces_the_rule_n8n_actually_reads(self):
        params = build_schedule_trigger_params("minutes", 2)
        self.assertEqual(
            params["rule"],
            {"interval": [{"field": "minutes", "minutesInterval": 2}]},
        )

    def test_legacy_flat_keys_are_removed(self):
        params = build_schedule_trigger_params(
            "minutes", 5, existing={"interval_type": "minutes", "interval_value": "5"}
        )
        self.assertNotIn("interval_type", params)
        self.assertNotIn("interval_value", params)
        self.assertEqual(params["rule"]["interval"][0]["minutesInterval"], 5)

    def test_hours_and_days(self):
        self.assertEqual(
            build_schedule_trigger_params("hours", 3)["rule"]["interval"][0],
            {"field": "hours", "hoursInterval": 3},
        )
        self.assertEqual(
            build_schedule_trigger_params("days", 2)["rule"]["interval"][0],
            {"field": "days", "daysInterval": 2},
        )

    def test_cron_expression(self):
        params = build_schedule_trigger_params("cronExpression", "0 9 * * 1")
        self.assertEqual(
            params["rule"]["interval"][0],
            {"field": "cronExpression", "expression": "0 9 * * 1"},
        )

    def test_invalid_value_is_kept_so_n8n_can_report_it(self):
        # The old behaviour replaced the value with 1, so the schedule
        # silently went back to the default and the user never knew.
        self.assertEqual(
            build_schedule_trigger_params("minutes", "abc")["rule"]["interval"][0]["minutesInterval"],
            "abc",
        )

    def test_other_parameters_are_kept(self):
        params = build_schedule_trigger_params(
            "minutes", 2, existing={"timezone": "America/Sao_Paulo"}
        )
        self.assertEqual(params["timezone"], "America/Sao_Paulo")

    def test_zero_is_clamped_to_one(self):
        self.assertEqual(
            build_schedule_trigger_params("minutes", 0)["rule"]["interval"][0]["minutesInterval"],
            1,
        )


class TestNormalizeWorkflowParameters(unittest.TestCase):

    def test_legacy_workflow_gets_the_rule(self):
        nodes = [{
            "name": "cada",
            "type": "n8n-nodes-base.scheduleTrigger",
            "parameters": {
                "rule": {"interval": [{"field": "hours", "hoursInterval": 1}]},
                "interval_type": "minutes",
                "interval_value": "2",
            },
        }]
        changed = normalize_workflow_parameters(nodes)
        self.assertEqual(changed, 1)
        params = nodes[0]["parameters"]
        self.assertEqual(
            params["rule"],
            {"interval": [{"field": "minutes", "minutesInterval": 2}]},
        )
        self.assertNotIn("interval_type", params)
        self.assertNotIn("interval_value", params)

    def test_modern_workflow_is_left_alone(self):
        nodes = [{
            "name": "cada",
            "type": "n8n-nodes-base.scheduleTrigger",
            "parameters": {"rule": {"interval": [{"field": "minutes", "minutesInterval": 1}]}},
        }]
        self.assertEqual(normalize_workflow_parameters(nodes), 0)
        self.assertEqual(
            nodes[0]["parameters"]["rule"]["interval"][0]["minutesInterval"], 1
        )

    def test_other_node_types_are_untouched(self):
        nodes = [{
            "name": "Enviar",
            "type": "n8n-nodes-base.telegram",
            "parameters": {"interval_type": "minutes", "interval_value": "2"},
        }]
        self.assertEqual(normalize_workflow_parameters(nodes), 0)
        self.assertEqual(nodes[0]["parameters"]["interval_type"], "minutes")

    def test_credential_reference_survives_normalisation(self):
        nodes = [{
            "name": "enviamsg",
            "type": "n8n-nodes-base.telegram",
            "credentials": {"telegramApi": {"id": "881VXr43CBat1jLH", "name": "Telegram Boletim"}},
            "parameters": {},
        }]
        normalize_workflow_parameters(nodes)
        self.assertEqual(
            nodes[0]["credentials"]["telegramApi"]["id"], "881VXr43CBat1jLH"
        )

    def test_empty_node_list(self):
        self.assertEqual(normalize_workflow_parameters([]), 0)
        self.assertEqual(normalize_workflow_parameters(None), 0)


class TestPayloadNormalisation(unittest.TestCase):

    def setUp(self):
        self.api = N8nApiClient(base_url="http://localhost:5678", api_key="fake")

    def test_save_fixes_the_schedule_before_sending(self):
        workflow = {
            "name": "New Automation Workflow",
            "active": True,
            "nodes": [{
                "name": "cada",
                "type": "n8n-nodes-base.scheduleTrigger",
                "parameters": {"interval_type": "minutes", "interval_value": "1"},
            }],
            "connections": {},
        }
        payload = self.api.build_workflow_payload(workflow)
        self.assertNotIn("active", payload)
        self.assertEqual(
            payload["nodes"][0]["parameters"]["rule"],
            {"interval": [{"field": "minutes", "minutesInterval": 1}]},
        )

    def test_other_fields_are_untouched(self):
        workflow = {
            "name": "W",
            "nodes": [{
                "name": "enviamsg",
                "type": "n8n-nodes-base.telegram",
                "webhookId": "6f909bbc-4d17-452f-9b9b-7a588c0d4707",
                "credentials": {"telegramApi": {"id": "881VXr43CBat1jLH", "name": "Telegram Boletim"}},
                "parameters": {"chatId": "629988007"},
            }],
            "connections": {},
        }
        payload = self.api.build_workflow_payload(workflow)
        node = payload["nodes"][0]
        self.assertEqual(node["webhookId"], "6f909bbc-4d17-452f-9b9b-7a588c0d4707")
        self.assertEqual(node["credentials"]["telegramApi"]["id"], "881VXr43CBat1jLH")
        self.assertEqual(node["parameters"]["chatId"], "629988007")


if __name__ == "__main__":
    unittest.main()
