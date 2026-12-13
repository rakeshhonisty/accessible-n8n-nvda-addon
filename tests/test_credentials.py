# -*- coding: utf-8 -*-
"""
Regression tests for the credential and workflow-payload fixes.

Each test maps to a bug that was reproduced against a live n8n 2.49.8
instance before being fixed. The n8n behaviours asserted here were observed
directly, not guessed.
"""

import os
import sys
import unittest

# Add addon directory to path (same pattern as the other test modules).
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n")))

from workflow_builder import WorkflowBuilder, Node, missing_required_credentials
from node_catalog import get_node_credentials, node_requires_credential
from api_client import N8nApiClient


class TestCredentialCatalog(unittest.TestCase):
    """The catalog must declare which credential each node needs."""

    def test_telegram_declares_required_credential(self):
        slots = get_node_credentials("n8n-nodes-base.telegram")
        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0]["type"], "telegramApi")
        self.assertTrue(slots[0]["required"])

    def test_node_without_credentials_returns_empty(self):
        self.assertEqual(get_node_credentials("n8n-nodes-base.webhook"), [])
        self.assertFalse(node_requires_credential("n8n-nodes-base.webhook"))

    def test_http_request_has_optional_auth_slots(self):
        types = [s["type"] for s in get_node_credentials("n8n-nodes-base.httpRequest")]
        self.assertIn("httpHeaderAuth", types)
        self.assertIn("httpBearerAuth", types)


class TestMissingCredentialDetection(unittest.TestCase):
    """n8n refuses to activate a workflow whose node lacks a required credential."""

    def test_missing_required_credential_is_reported(self):
        node = Node(name="Enviar Telegram", node_type="n8n-nodes-base.telegram")
        self.assertEqual(missing_required_credentials(node), ["Telegram Bot Account"])

    def test_attached_credential_satisfies_requirement(self):
        node = Node(
            name="Enviar Telegram",
            node_type="n8n-nodes-base.telegram",
            credentials={"telegramApi": {"id": "abc123", "name": "Telegram Boletim"}}
        )
        self.assertEqual(missing_required_credentials(node), [])

    def test_validate_reports_missing_credential(self):
        wb = WorkflowBuilder(name="Teste")
        wb.add_node("n8n-nodes-base.scheduleTrigger", "Agenda")
        wb.add_node("n8n-nodes-base.telegram", "Enviar")
        wb.connect_nodes("Agenda", "Enviar")
        issues = wb.validate()
        self.assertTrue(any("Telegram Bot Account" in i for i in issues), issues)

    def test_validate_passes_with_credential(self):
        wb = WorkflowBuilder(name="Teste")
        wb.add_node("n8n-nodes-base.scheduleTrigger", "Agenda")
        wb.add_node(
            "n8n-nodes-base.telegram", "Enviar",
            credentials={"telegramApi": {"id": "abc", "name": "Bot"}}
        )
        wb.connect_nodes("Agenda", "Enviar")
        issues = wb.validate()
        self.assertFalse(any("Telegram Bot Account" in i for i in issues), issues)


class TestCredentialSerialization(unittest.TestCase):
    """The node must serialize credentials the way n8n expects."""

    def test_credentials_are_serialized_as_type_to_id_name(self):
        node = Node(
            name="Enviar Telegram",
            node_type="n8n-nodes-base.telegram",
            credentials={"telegramApi": {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim"}}
        )
        data = node.to_dict()
        self.assertIn("credentials", data)
        self.assertEqual(
            data["credentials"]["telegramApi"],
            {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim"}
        )


class TestWebhookIdPreservation(unittest.TestCase):
    """
    Dropping webhookId makes n8n regenerate it and the webhook stops
    answering until it is re-registered.
    """

    def test_from_dict_keeps_webhook_id(self):
        raw = {
            "id": "n1",
            "name": "Abrir formulario",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2.2,
            "position": [0, 0],
            "parameters": {"path": "nota-d7b6022b1771de0d"},
            "webhookId": "85594dbd-932b-41b4-a861-80be0e3b0039",
        }
        node = Node.from_dict(raw)
        self.assertEqual(node.to_dict()["webhookId"], "85594dbd-932b-41b4-a861-80be0e3b0039")

    def test_unknown_fields_are_preserved(self):
        raw = {
            "id": "n1",
            "name": "Teste",
            "type": "n8n-nodes-base.code",
            "typeVersion": 2,
            "parameters": {},
            "onError": "continueErrorOutput",
        }
        node = Node.from_dict(raw)
        self.assertEqual(node.to_dict()["onError"], "continueErrorOutput")

    def test_round_trip_keeps_every_field(self):
        raw = {
            "id": "n1",
            "name": "Abrir formulario",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2.2,
            "position": [240, 300],
            "parameters": {"path": "abc", "httpMethod": "GET"},
            "webhookId": "web-1",
            "credentials": {"telegramApi": {"id": "c1", "name": "Bot"}},
            "onError": "stopWorkflow",
        }
        out = Node.from_dict(raw).to_dict()
        for key, value in raw.items():
            self.assertEqual(out.get(key), value, f"field {key} lost")


class TestWorkflowPayload(unittest.TestCase):
    """
    n8n rejects read-only fields inside the workflow body with
    "request/body/active is read-only".
    """

    def test_to_dict_does_not_include_active(self):
        wb = WorkflowBuilder(name="Teste", active=True)
        wb.add_node("n8n-nodes-base.manualTrigger", "When")
        self.assertNotIn("active", wb.to_dict())

    def test_build_workflow_payload_strips_read_only_fields(self):
        client = N8nApiClient(base_url="http://localhost:5678", api_key="k")
        payload = client.build_workflow_payload({
            "name": "Teste",
            "nodes": [],
            "connections": {},
            "settings": {},
            "active": True,
            "id": "old-id",
            "createdAt": "2026-01-01",
            "versionId": "v1",
            "shared": [],
            "nodeGroups": [],
            "triggerCount": 3,
        })
        for key in ("active", "id", "createdAt", "versionId", "shared",
                    "nodeGroups", "triggerCount"):
            self.assertNotIn(key, payload)
        self.assertEqual(payload["name"], "Teste")

    def test_create_workflow_payload_is_clean(self):
        client = N8nApiClient(base_url="http://localhost:5678", api_key="k")
        payload = client.build_workflow_payload({"name": "X", "active": False})
        self.assertNotIn("active", payload)


class TestCatalogVersions(unittest.TestCase):
    """typeVersion must match the n8n version actually running."""

    def test_known_versions(self):
        from node_catalog import get_node_definition
        expected = {
            "n8n-nodes-base.httpRequest": 4.5,
            "n8n-nodes-base.set": 3.5,
            "n8n-nodes-base.if": 2.4,
            "n8n-nodes-base.filter": 2.4,
            "n8n-nodes-base.itemLists": 3.1,
            "n8n-nodes-base.respondToWebhook": 1.5,
            "n8n-nodes-base.webhook": 2.2,
            "n8n-nodes-base.telegram": 1.2,
            "n8n-nodes-base.code": 2.0,
            "n8n-nodes-base.emailSend": 2.1,
        }
        for node_type, version in expected.items():
            self.assertEqual(
                get_node_definition(node_type)["typeVersion"], version, node_type
            )


if __name__ == "__main__":
    unittest.main()
