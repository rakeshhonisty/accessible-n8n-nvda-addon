# -*- coding: utf-8 -*-
"""
Guard against a global keyboard handler coming back.

A wx.EVT_CHAR_HOOK on the main dialog broke the add-on completely on
Windows: neither Tab nor any other key reached the focused control, so
the dialog could not be used at all. The upstream project never had a
keyboard hook, and neither should this add-on.

These tests assert that no window of the add-on installs a char hook or
an accelerator table that could intercept the keys.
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

UI_DIR = os.path.join(BASE, "ui")


class TestNoGlobalKeyboardHook(unittest.TestCase):

    def setUp(self):
        self.app = wx.App(False)
        self.frame = wx.Frame(None)
        self.dlg = AccessibleN8nMainDialog(self.frame)
        self.dlg.api = None

    def tearDown(self):
        self.dlg.dialog.Destroy()
        self.frame.Destroy()
        self.app.Destroy()

    def test_the_dialog_has_no_char_hook_handler(self):
        # The method that caused the bug must not come back.
        self.assertFalse(
            hasattr(self.dlg, "_on_char_hook"),
            "the char hook handler is back, it breaks the keyboard on Windows",
        )

    def test_no_accelerator_is_installed(self):
        self.assertFalse(
            hasattr(self.dlg, "_accelerator_table"),
            "an accelerator table is installed, it can swallow the keys",
        )

    def test_the_source_has_no_char_hook(self):
        # A source level check catches the binding coming back in a
        # different shape, for example inside the notebook.
        for name in os.listdir(UI_DIR):
            if not name.endswith(".py"):
                continue
            path = os.path.join(UI_DIR, name)
            with open(path, "r", encoding="utf-8") as f:
                source = f.read()
            self.assertNotIn(
                "EVT_CHAR_HOOK", source,
                "%s binds a char hook" % name,
            )

    def test_the_dialog_still_opens_and_lists_the_tabs(self):
        # The dialog must keep working: five tabs, in order.
        self.assertEqual(self.dlg.notebook.GetPageCount(), 5)
        for index, label in enumerate(("Workflows", "Templates", "Executions",
                                       "Credentials", "Server")):
            self.assertIn(label, self.dlg.notebook.GetPageText(index))

    def test_the_why_button_is_there_without_a_shortcut(self):
        panel = self.dlg.tab_executions
        labels = [c.GetLabel() for c in panel.GetChildren() if isinstance(c, wx.Button)]
        why = [lb for lb in labels if "Why did it fail" in lb]
        self.assertTrue(why, "the Why did it fail button is missing")
        # The label must not promise a shortcut that does not exist.
        self.assertNotIn("Alt+Y", why[0])


if __name__ == "__main__":
    unittest.main()
