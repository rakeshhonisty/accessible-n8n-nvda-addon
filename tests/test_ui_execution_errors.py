# -*- coding: utf-8 -*-
"""
UI test for the execution viewer: the failure reason must be visible and
announced, not just the word "ERROR".
"""
import os
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

import wx

from execution_viewer_dialog import ExecutionViewerDialog
from execution_errors import describe_failure, summarize_execution

REAL_FAILED_EXECUTION = {
    "id": "123",
    "status": "error",
    "finished": True,
    "mode": "webhook",
    "startedAt": "2026-12-13T09:00:00.000-05:00",
    "stoppedAt": "2026-12-13T09:00:01.000-05:00",
    "data": {
        "resultData": {
            "runData": {
                "Receber nota": [{"executionStatus": "success", "source": []}],
                "Preparar nota": [{
                    "executionStatus": "error",
                    "source": [{"previousNode": "Receber nota", "previousNodeOutput": 0}],
                    "error": {
                        "name": "WrappedExecutionError",
                        "message": "Texto vazio [line 3]",
                        "lineNumber": 3,
                        "stack": "WrappedExecutionError: Texto vazio [line 3]\n    at throwExecutionError (/opt/x.ts:11:9)",
                    },
                }],
            },
            "error": {
                "name": "WrappedExecutionError",
                "message": "Texto vazio [line 3]",
                "stack": "WrappedExecutionError: Texto vazio [line 3]",
            },
        }
    },
}

SUCCESS_EXECUTION = {
    "id": "131",
    "status": "success",
    "finished": True,
    "mode": "trigger",
    "startedAt": "2026-12-13T09:08:35.000-05:00",
    "stoppedAt": "2026-12-13T09:08:36.000-05:00",
    "data": {"resultData": {"runData": {
        "cada": [{"executionStatus": "success", "source": []}],
        "enviamsg": [{"executionStatus": "success", "source": []}],
    }}},
}


class TestExecutionErrorReading(unittest.TestCase):

    def test_the_reason_is_in_the_summary(self):
        summary = summarize_execution(REAL_FAILED_EXECUTION)
        self.assertIn("Texto vazio", summary["headline"])
        self.assertIn("Preparar nota", summary["headline"])

    def test_the_sentence_names_the_previous_node(self):
        text = describe_failure(REAL_FAILED_EXECUTION)
        self.assertIn("Receber nota", text)


class TestExecutionViewerDialog(unittest.TestCase):

    def setUp(self):
        self.app = wx.App()
        self.frame = wx.Frame(None)

    def tearDown(self):
        self.frame.Destroy()
        self.app.Destroy()

    def _open(self, execution):
        dlg = ExecutionViewerDialog(self.frame, execution)
        return dlg

    def test_a_failed_execution_shows_the_reason(self):
        dlg = self._open(REAL_FAILED_EXECUTION)
        try:
            # The failure panel must exist and carry the message.
            self.assertTrue(hasattr(dlg, "error_text"))
            label = dlg.error_text.GetLabel()
            self.assertIn("Texto vazio", label)
            self.assertIn("Preparar nota", label)
        finally:
            dlg.dialog.Destroy()

    def test_the_failure_panel_is_not_shown_for_a_successful_run(self):
        dlg = self._open(SUCCESS_EXECUTION)
        try:
            self.assertFalse(hasattr(dlg, "error_text"))
        finally:
            dlg.dialog.Destroy()

    def test_the_node_list_marks_the_failing_node(self):
        dlg = self._open(REAL_FAILED_EXECUTION)
        try:
            labels = [dlg.nodes_list.GetString(i) for i in range(dlg.nodes_list.GetCount())]
            joined = " | ".join(labels)
            self.assertIn("Preparar nota", joined)
            self.assertIn("ERROR", joined)
            self.assertIn("Receber nota", joined)
            self.assertIn("SUCCESS", joined)
        finally:
            dlg.dialog.Destroy()

    def test_the_copy_error_button_exists(self):
        dlg = self._open(REAL_FAILED_EXECUTION)
        try:
            self.assertTrue(hasattr(dlg, "copy_error_btn"))
            self.assertIn("Error", dlg.copy_error_btn.GetLabel())
        finally:
            dlg.dialog.Destroy()


if __name__ == "__main__":
    unittest.main()
