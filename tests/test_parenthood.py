# -*- coding: utf-8 -*-
"""
No control may live in a group while being the child of the window.

A control added to a StaticBoxSizer must be a child of the StaticBox.
When it is a child of the dialog instead, the window belongs to two
sizers and a screen reader reads the wrong group name.

The check is made by walking the window: every StaticBox is asked for
the controls its sizer holds, and the parent of each of them is
compared with the box.
"""
import os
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
from workflow_builder import WorkflowBuilder


def misplaced_controls(window):
    """
    The controls of `window` that are in a group but are not its child.

    A StaticBoxSizer is not a child of the box: the box stays a child of
    the window and the sizer holds the controls. The parent of every
    control the group holds is therefore compared with the box.

    Returns a list of readable descriptions.
    """
    problems = []

    def check(box, sizer, path):
        """
        Every control the group holds, and the parent of each of them.

        The controls sit in row sizers inside the group, so the search
        goes down through the nested sizers.
        """
        if sizer is None:
            return
        for item in sizer.GetChildren():
            control = item.GetWindow() if hasattr(item, "GetWindow") else None
            if control is not None:
                if control.GetParent() is not box:
                    label = ""
                    try:
                        label = control.GetLabel()
                    except Exception:
                        pass
                    problems.append(
                        "%s: '%s' esta no grupo '%s' mas o pai e %s" % (
                            path,
                            (label or control.GetName() or "").replace("&", ""),
                            box.GetLabel(),
                            control.GetParent().GetClassName(),
                        )
                    )
                continue
            sub = item.GetSizer() if hasattr(item, "GetSizer") else None
            if sub is not None:
                check(box, sub, path)

    def walk_sizers(sizer, path):
        """
        Every group under `sizer`, with the controls it holds.

        A sizer item holds either a window or another sizer, so both
        are followed. A StaticBoxSizer knows the box it belongs to.
        """
        if sizer is None:
            return
        for item in sizer.GetChildren():
            sub = item.GetSizer() if hasattr(item, "GetSizer") else None
            if sub is None:
                continue
            if sub.GetClassName() == "wxStaticBoxSizer":
                box = sub.GetStaticBox()
                if box is not None:
                    check(box, sub, path)
                    walk_sizers(sub, path + "/" + box.GetLabel())
                    continue
            walk_sizers(sub, path)

    walk_sizers(window.GetSizer(), window.GetClassName())
    return problems


class TestParenthood(unittest.TestCase):

    def setUp(self):
        self.app = wx.App(False)
        self.frame = wx.Frame(None)

    def tearDown(self):
        self.frame.Destroy()
        self.app.Destroy()

    def _every_window(self):
        builder = WorkflowBuilder()
        node = builder.add_node(node_type="n8n-nodes-base.telegram", name="Teste")

        main = AccessibleN8nMainDialog(self.frame)
        main.api = None
        windows = [("main dialog", main.dialog)]

        windows.append(("workflow editor", WorkflowEditorDialog(self.frame, builder, None).dialog))
        windows.append(("add node", AddNodeDialog(self.frame).dialog))
        windows.append(("connect nodes", ConnectNodesDialog(self.frame, builder).dialog))
        windows.append(("node config", NodeConfigDialog(self.frame, node, None).dialog))
        windows.append(("credential picker", CredentialPickerDialog(
            self.frame, None, node,
            {"type": "telegramApi", "label": "Telegram Bot Account"}).dialog))
        windows.append(("execution viewer", ExecutionViewerDialog(self.frame, {}).dialog))
        return windows

    def test_no_control_is_in_a_group_and_a_child_of_another_window(self):
        problems = []
        for name, window in self._every_window():
            for problem in misplaced_controls(window):
                problems.append("%s -> %s" % (name, problem))
        if problems:
            for problem in problems:
                print("\n  %s" % problem)
        self.assertEqual(problems, [],
                         "controles dentro de um grupo com o pai errado")


if __name__ == "__main__":
    unittest.main()
