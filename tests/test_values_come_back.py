# -*- coding: utf-8 -*-
"""
The value the user typed must come back when the node is opened again.

n8n keeps the real value of some node types inside a container: the
condition of an `if` node lives in `conditions.conditions[0]`, the
script of a `code` node in `jsCode`. The dialog used to read the flat
key, so the value it showed was the default, never what the user had
typed.

These tests drive the real dialog: they set the value, press OK, open
the node again and check what the control holds.
"""
import os
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

import wx

from node_config_dialog import NodeConfigDialog
from workflow_builder import WorkflowBuilder


class TestValuesComeBack(unittest.TestCase):

    def setUp(self):
        self.app = wx.App(False)
        self.frame = wx.Frame(None)

    def tearDown(self):
        self.frame.Destroy()
        self.app.Destroy()

    def _round_trip(self, node_type, values):
        """
        Type `values`, press OK, open the node again, read the controls.

        Returns {field key: the value the control holds on the second
        opening}.
        """
        builder = WorkflowBuilder()
        node = builder.add_node(node_type=node_type, name="Teste")

        # first opening: the user types
        dlg = NodeConfigDialog(self.frame, node, None)
        for key, value in values.items():
            ctrl, _kind = dlg.field_controls[key]
            if isinstance(ctrl, wx.Choice):
                ctrl.SetStringSelection(value)
            elif isinstance(ctrl, wx.CheckBox):
                ctrl.SetValue(value)
            else:
                ctrl.SetValue(value)
        dlg._save_values()
        dlg.dialog.Destroy()

        # second opening: the value must be there
        again = NodeConfigDialog(self.frame, node, None)
        read = {}
        for key, (ctrl, _kind) in again.field_controls.items():
            if isinstance(ctrl, wx.Choice):
                read[key] = ctrl.GetStringSelection()
            elif isinstance(ctrl, wx.CheckBox):
                read[key] = ctrl.GetValue()
            else:
                read[key] = ctrl.GetValue()
        again.dialog.Destroy()
        return read

    def test_the_script_of_a_code_node_comes_back(self):
        script = "return [{ json: { status: 'erro' } }];"
        read = self._round_trip(
            "n8n-nodes-base.code",
            {"language": "javaScript", "code": script},
        )
        self.assertEqual(read["code"], script)
        self.assertEqual(read["language"], "javaScript")

    def test_the_value_of_an_if_node_comes_back(self):
        read = self._round_trip(
            "n8n-nodes-base.if",
            {"leftValue": "={{ $json.status }}", "operation": "equals", "rightValue": "erro"},
        )
        self.assertEqual(read["rightValue"], "erro")
        self.assertEqual(read["leftValue"], "={{ $json.status }}")
        self.assertEqual(read["operation"], "equals")

    def test_the_value_of_a_filter_node_comes_back(self):
        read = self._round_trip(
            "n8n-nodes-base.filter",
            {"leftValue": "={{ $json.status }}", "rightValue": "erro"},
        )
        self.assertEqual(read["rightValue"], "erro")
        self.assertEqual(read["leftValue"], "={{ $json.status }}")

    def test_the_assignments_of_a_set_node_come_back(self):
        read = self._round_trip(
            "n8n-nodes-base.set",
            {"mode": "manual", "rawJson": '[{"name": "status", "value": "erro", "type": "string"}]'},
        )
        self.assertIn("status", read["rawJson"])
        self.assertIn("erro", read["rawJson"])

    def test_the_interval_of_a_schedule_trigger_comes_back(self):
        read = self._round_trip(
            "n8n-nodes-base.scheduleTrigger",
            {"interval_type": "minutes", "interval_value": "15"},
        )
        self.assertEqual(str(read["interval_type"]), "minutes")
        self.assertEqual(str(read["interval_value"]), "15")

    def test_the_plain_values_of_a_webhook_come_back(self):
        read = self._round_trip(
            "n8n-nodes-base.webhook",
            {"httpMethod": "POST", "path": "teste-if", "responseMode": "onReceived"},
        )
        self.assertEqual(read["path"], "teste-if")
        self.assertEqual(read["httpMethod"], "POST")

    def test_the_message_of_a_telegram_node_comes_back(self):
        read = self._round_trip(
            "n8n-nodes-base.telegram",
            {"chatId": "629988007", "text": "RAMO VERDADEIRO"},
        )
        self.assertEqual(read["text"], "RAMO VERDADEIRO")
        self.assertEqual(read["chatId"], "629988007")

    def test_a_second_opening_does_not_lose_the_value(self):
        """
        Open, type, save, open, save again. The value must survive the
        second round trip too.
        """
        builder = WorkflowBuilder()
        node = builder.add_node(node_type="n8n-nodes-base.if", name="Teste")

        dlg = NodeConfigDialog(self.frame, node, None)
        dlg.field_controls["rightValue"][0].SetValue("primeiro")
        dlg._save_values()
        dlg.dialog.Destroy()

        again = NodeConfigDialog(self.frame, node, None)
        self.assertEqual(again.field_controls["rightValue"][0].GetValue(), "primeiro")
        again.field_controls["rightValue"][0].SetValue("segundo")
        again._save_values()
        again.dialog.Destroy()

        third = NodeConfigDialog(self.frame, node, None)
        self.assertEqual(third.field_controls["rightValue"][0].GetValue(), "segundo")
        third.dialog.Destroy()


if __name__ == "__main__":
    unittest.main()
