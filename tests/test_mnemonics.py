# -*- coding: utf-8 -*-
"""
List every mnemonic of every button of a dialog and report the clashes.

The buttons advertise shortcuts in their label ("&Add Node...", "&Save to
n8n"). Two buttons in the same dialog with the same mnemonic means one of
them can never be reached with the key it advertises.
"""
import os
import re
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

import wx

from main_dialog import AccessibleN8nMainDialog
from workflow_editor_dialog import (AddNodeDialog, ConnectNodesDialog,
                                    WorkflowEditorDialog)
from node_config_dialog import NodeConfigDialog
from credential_picker_dialog import CredentialPickerDialog
from execution_viewer_dialog import ExecutionViewerDialog


def mnemonic_of(label):
    """The Alt key of a wx label, or None."""
    m = re.search(r"&([^&])", label or "")
    return m.group(1).lower() if m else None


def collect_mnemonics(window):
    """{key: [path of the control]} for every window under `window`."""
    found = {}

    def walk(w, path):
        for child in w.GetChildren():
            name = "%s/%s" % (path, child.GetClassName())
            if isinstance(child, (wx.Button, wx.CheckBox, wx.RadioButton, wx.TextCtrl,
                                  wx.ComboBox, wx.ListBox, wx.StaticText, wx.ToggleButton)):
                label = ""
                try:
                    label = child.GetLabel()
                except Exception:
                    pass
                key = mnemonic_of(label)
                if key:
                    found.setdefault(key, []).append(
                        "%s '%s'" % (name, label.replace("&", "")))
            walk(child, name)

    walk(window, window.GetClassName())
    return found


class TestMnemonics(unittest.TestCase):

    def setUp(self):
        self.app = wx.App(False)
        self.frame = wx.Frame(None)

    def tearDown(self):
        self.frame.Destroy()
        self.app.Destroy()

    def _report(self, title, found):
        clashes = {k: v for k, v in found.items() if len(v) > 1}
        print("\n=== %s ===" % title)
        for key in sorted(found):
            mark = "  <-- CONFLITO" if key in clashes else ""
            print("  Alt+%s : %s%s" % (key.upper(), " | ".join(found[key]), mark))
        return clashes

    def _mnemonics_per_tab(self, dialog):
        """
        The mnemonics of every tab of the notebook, one dict per tab.

        A mnemonic only works on the focused window, and a notebook tab
        is a window of its own: two buttons of the same tab with the same
        mnemonic means one of them can never be reached by the key it
        advertises. Two buttons of different tabs do not clash.
        """
        result = {}
        notebook = None
        for child in dialog.GetChildren():
            if isinstance(child, wx.Notebook):
                notebook = child
                break
        if notebook is None:
            return result
        for index in range(notebook.GetPageCount()):
            page = notebook.GetPage(index)
            result[notebook.GetPageText(index)] = collect_mnemonics(page)
        return result

    def _assert_no_clash_per_tab(self, per_tab):
        clashes = {}
        for tab, found in per_tab.items():
            for key, controls in found.items():
                if len(controls) > 1:
                    clashes.setdefault(tab, {})[key] = controls
        for tab, found in sorted(clashes.items()):
            print("\n  CONFLITO na aba '%s':" % tab)
            for key, controls in sorted(found.items()):
                print("    Alt+%s -> %s" % (key.upper(), " | ".join(controls)))
        return clashes

    def test_main_dialog_mnemonics(self):
        dlg = AccessibleN8nMainDialog(self.frame)
        dlg.api = None
        per_tab = self._mnemonics_per_tab(dlg.dialog)
        for tab, found in sorted(per_tab.items()):
            print("\n=== Main Dialog / aba %s ===" % tab)
            for key in sorted(found):
                controls = found[key]
                mark = "  <-- CONFLITO" if len(controls) > 1 else ""
                print("  Alt+%s : %s%s" % (key.upper(), " | ".join(controls), mark))
        clashes = self._assert_no_clash_per_tab(per_tab)
        self.assertEqual(clashes, {}, "mnemonicos em conflito dentro de uma aba")

    def test_workflow_editor_mnemonics(self):
        from workflow_builder import WorkflowBuilder
        builder = WorkflowBuilder()
        dlg = WorkflowEditorDialog(self.frame, builder, None)
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Workflow Editor", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito no editor")

    def test_connect_nodes_dialog_mnemonics(self):
        from workflow_builder import WorkflowBuilder
        builder = WorkflowBuilder()
        dlg = ConnectNodesDialog(self.frame, builder)
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Connect Nodes", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito em Connect Nodes")

    def test_add_node_dialog_mnemonics(self):
        dlg = AddNodeDialog(self.frame)
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Add Node", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito em Add Node")

    def test_node_config_dialog_mnemonics(self):
        from workflow_builder import WorkflowBuilder
        builder = WorkflowBuilder()
        node = builder.add_node(node_type="n8n-nodes-base.telegram", name="Teste")
        dlg = NodeConfigDialog(self.frame, node, None)
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Node Config", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito em Node Config")

    def test_credential_picker_mnemonics(self):
        from workflow_builder import WorkflowBuilder
        node = WorkflowBuilder().add_node(node_type="n8n-nodes-base.telegram", name="T")
        dlg = CredentialPickerDialog(self.frame, None, node, {"type": "telegramApi", "label": "Telegram Bot Account"})
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Credential Picker", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito no Credential Picker")

    def test_execution_viewer_mnemonics(self):
        dlg = ExecutionViewerDialog(self.frame, {})
        found = collect_mnemonics(dlg.dialog)
        clashes = self._report("Execution Viewer", found)
        self.assertEqual(clashes, {}, "mnemonicos em conflito no Execution Viewer")


if __name__ == "__main__":
    unittest.main()
