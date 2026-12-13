# -*- coding: utf-8 -*-
"""
Headless UI tests for the credential picker flow.

These run the real wx dialogs under Xvfb, so the wiring between the node
configuration dialog, the credential picker and the n8n API client is
exercised for real instead of being mocked away.

Run with:
    xvfb-run -a .venv-wx/bin/python -m pytest tests/test_ui_credentials.py -q
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n", "ui")))

import wx

from workflow_builder import Node
from node_catalog import get_node_credentials
from api_client import N8nApiClient, N8nApiError


class FakeApiClient(N8nApiClient):
    """Stands in for n8n, recording what the dialogs ask it to do."""

    def __init__(self, credentials=None, schema=None):
        super().__init__(base_url="http://localhost:5678", api_key="fake")
        self.credentials = credentials if credentials is not None else [
            {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim", "type": "telegramApi"},
        ]
        self.schema = schema if schema is not None else {
            "type": "object",
            "properties": {"accessToken": {"type": "string"}},
            "required": ["accessToken"],
        }
        self.created = []

    def get_credentials(self):
        return {"data": list(self.credentials)}

    def get_credential_schema(self, credential_type):
        return self.schema

    def create_credential(self, name, credential_type, data):
        self.created.append((name, credential_type, data))
        new = {"id": "NEWID", "name": name, "type": credential_type}
        self.credentials.append(new)
        return new


class TestCredentialDialogs(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = wx.App(False)

    def _picker(self, api, node, slot):
        from credential_picker_dialog import CredentialPickerDialog
        dlg = CredentialPickerDialog(None, api, node, slot)
        return dlg

    def test_picker_lists_only_matching_credential_type(self):
        api = FakeApiClient(credentials=[
            {"id": "c1", "name": "Telegram Boletim", "type": "telegramApi"},
            {"id": "c2", "name": "Dialagram", "type": "httpHeaderAuth"},
            {"id": "c3", "name": "Postgres memoria", "type": "postgres"},
        ])
        node = Node(name="Enviar", node_type="n8n-nodes-base.telegram")
        slot = get_node_credentials("n8n-nodes-base.telegram")[0]

        dlg = self._picker(api, node, slot)
        try:
            # Only the telegramApi credential belongs in this picker.
            self.assertEqual(dlg.list_ctrl.GetCount(), 1)
            self.assertEqual(len(dlg.available), 1)
            self.assertEqual(dlg.available[0]["name"], "Telegram Boletim")
        finally:
            dlg.dialog.Destroy()

    def test_picker_reports_when_no_credential_exists(self):
        api = FakeApiClient(credentials=[
            {"id": "c2", "name": "Dialagram", "type": "httpHeaderAuth"},
        ])
        node = Node(name="Enviar", node_type="n8n-nodes-base.telegram")
        slot = get_node_credentials("n8n-nodes-base.telegram")[0]

        dlg = self._picker(api, node, slot)
        try:
            self.assertEqual(len(dlg.available), 0)
            self.assertFalse(dlg.use_btn.IsEnabled())
            self.assertIn("No 'telegramApi' credential", self._picker_text(dlg))
        finally:
            dlg.dialog.Destroy()

    def test_selecting_a_credential_returns_the_n8n_reference(self):
        api = FakeApiClient()
        node = Node(name="Enviar", node_type="n8n-nodes-base.telegram")
        slot = get_node_credentials("n8n-nodes-base.telegram")[0]

        dlg = self._picker(api, node, slot)
        try:
            dlg.list_ctrl.SetSelection(0)
            dlg._on_use(None)
            self.assertIsNotNone(dlg.selected_ref)
            self.assertEqual(dlg.selected_ref["id"], "WwgseUZswsLwQ00W")
            self.assertEqual(dlg.selected_ref["name"], "Telegram Boletim")
        finally:
            if dlg.dialog:
                dlg.dialog.Destroy()

    def test_removing_a_credential_returns_none(self):
        api = FakeApiClient()
        node = Node(name="Enviar", node_type="n8n-nodes-base.telegram")
        slot = get_node_credentials("n8n-nodes-base.telegram")[0]

        dlg = self._picker(api, node, slot)
        try:
            dlg._on_remove(None)
            self.assertIsNone(dlg.selected_ref)
        finally:
            if dlg.dialog:
                dlg.dialog.Destroy()

    def test_create_credential_dialog_uses_the_n8n_schema(self):
        """The dialog must ask for accessToken, never a guessed field name."""
        from credential_picker_dialog import CreateCredentialDialog

        api = FakeApiClient()
        dlg = CreateCredentialDialog(None, api, "telegramApi")
        try:
            # The only field rendered comes from the schema.
            self.assertIn("accessToken", dlg.field_controls)
            self.assertEqual(len(dlg.field_controls), 1)
            # The field is masked because it carries a secret.
            ctrl = dlg.field_controls["accessToken"][0]
            self.assertTrue(ctrl.GetWindowStyle() & wx.TE_PASSWORD)
        finally:
            dlg.dialog.Destroy()

    def test_create_credential_sends_the_schema_fields(self):
        from credential_picker_dialog import CreateCredentialDialog

        api = FakeApiClient()
        dlg = CreateCredentialDialog(None, api, "telegramApi")
        try:
            dlg.name_ctrl.SetValue("Meu Telegram")
            dlg.field_controls["accessToken"][0].SetValue("123:FAKE")
            dlg._create()
            self.assertEqual(len(api.created), 1)
            name, cred_type, data = api.created[0]
            self.assertEqual(name, "Meu Telegram")
            self.assertEqual(cred_type, "telegramApi")
            self.assertEqual(data, {"accessToken": "123:FAKE"})
            self.assertEqual(dlg.created_id, "NEWID")
        finally:
            dlg.dialog.Destroy()

    def test_node_config_dialog_shows_the_credential_section(self):
        from node_config_dialog import NodeConfigDialog

        api = FakeApiClient()
        node = Node(name="Enviar", node_type="n8n-nodes-base.telegram")
        dlg = NodeConfigDialog(None, node, api)
        try:
            self.assertIn("telegramApi", dlg.credential_buttons)
            label, _btn = dlg.credential_buttons["telegramApi"]
            self.assertEqual(label.GetLabel(), "NOT SET")
        finally:
            dlg.dialog.Destroy()

    def test_node_config_dialog_shows_the_attached_credential(self):
        from node_config_dialog import NodeConfigDialog

        api = FakeApiClient()
        node = Node(
            name="Enviar",
            node_type="n8n-nodes-base.telegram",
            credentials={"telegramApi": {"id": "abc", "name": "Telegram Boletim"}},
        )
        dlg = NodeConfigDialog(None, node, api)
        try:
            label, _btn = dlg.credential_buttons["telegramApi"]
            self.assertEqual(label.GetLabel(), "Telegram Boletim")
        finally:
            dlg.dialog.Destroy()

    def test_node_without_credentials_has_no_credential_section(self):
        from node_config_dialog import NodeConfigDialog

        api = FakeApiClient()
        node = Node(name="Agenda", node_type="n8n-nodes-base.scheduleTrigger")
        dlg = NodeConfigDialog(None, node, api)
        try:
            self.assertEqual(dlg.credential_buttons, {})
        finally:
            dlg.dialog.Destroy()

    @staticmethod
    def _picker_text(dlg):
        out = []
        for i in range(dlg.list_ctrl.GetCount()):
            out.append(dlg.list_ctrl.GetString(i))
        return " ".join(out)


if __name__ == "__main__":
    unittest.main()
