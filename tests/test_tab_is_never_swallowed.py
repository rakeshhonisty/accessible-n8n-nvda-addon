# -*- coding: utf-8 -*-
"""
The Tab key has to move to the next control, everywhere in the add-on.

A text box created with TE_PROCESS_TAB takes the Tab key and types a tab
character instead of letting the focus move on. The user gets stuck in
the field and can neither go forward nor back.
"""
import ast
import os
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
UI = os.path.join(BASE, "ui")
sys.path.insert(0, BASE)
sys.path.insert(0, UI)


def _text_controls(path):
    """Every wx.TextCtrl of a file, with the style it was created with."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "TextCtrl":
            continue
        style = None
        for keyword in node.keywords:
            if keyword.arg == "style":
                style = keyword.value
        found.append((node.lineno, style))
    return found


class TestTabIsNeverSwallowed(unittest.TestCase):

    def _check(self, path):
        for lineno, style in _text_controls(path):
            if style is None:
                continue
            text = ast.unparse(style)
            self.assertNotIn(
                "TE_PROCESS_TAB", text,
                "%s linha %d: a caixa engole o Tab" % (os.path.basename(path), lineno))

    def test_no_text_box_processes_the_tab_key(self):
        for folder in (BASE, UI):
            for name in sorted(os.listdir(folder)):
                if not name.endswith(".py"):
                    continue
                self._check(os.path.join(folder, name))

    def test_the_dialog_of_a_node_lets_the_tab_move_on(self):
        import wx
        from node_config_dialog import NodeConfigDialog
        from workflow_builder import Node

        app = wx.App(False)
        frame = wx.Frame(None)

        for node_type in ("n8n-nodes-base.code", "n8n-nodes-base.webhook",
                          "n8n-nodes-base.set", "n8n-nodes-base.httpRequest"):
            node = Node(name="n1", node_type=node_type, type_version=2.0)
            dialog = NodeConfigDialog(frame, node, None)
            for key, (ctrl, kind) in dialog.field_controls.items():
                if kind == "text":
                    self.assertFalse(
                        ctrl.GetWindowStyleFlag() & wx.TE_PROCESS_TAB,
                        "%s / %s engole o Tab" % (node_type, key))
            dialog.dialog.Destroy()

        frame.Destroy()
        app.Destroy()
