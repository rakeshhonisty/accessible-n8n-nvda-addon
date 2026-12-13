# -*- coding: utf-8 -*-
"""Tests for the execution error extraction."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "globalPlugins", "accessible_n8n")))

from execution_errors import (
    describe_failure,
    error_stack,
    extract_error_message,
    find_failed_nodes,
    summarize_execution,
)

# The real shape of an n8n 2.49.8 failed execution (execution 123).
REAL_ERROR_EXECUTION = {
    "id": "123",
    "status": "error",
    "finished": True,
    "data": {
        "resultData": {
            "runData": {
                "Receber nota": [{"executionStatus": "success", "source": []}],
                "Preparar nota": [{
                    "executionStatus": "error",
                    "source": [{"previousNode": "Receber nota", "previousNodeOutput": 0, "previousNodeRun": 0}],
                    "error": {
                        "name": "WrappedExecutionError",
                        "level": "info",
                        "shouldReport": False,
                        "description": None,
                        "tags": {},
                        "lineNumber": 3,
                        "message": "Texto vazio [line 3]",
                        "stack": "WrappedExecutionError: Texto vazio [line 3]\n    at throwExecutionError (/opt/n8n/node_modules/.../throw-execution-error.ts:11:9)",
                    },
                }],
            },
            "error": {
                "name": "WrappedExecutionError",
                "message": "Texto vazio [line 3]",
                "lineNumber": 3,
                "stack": "WrappedExecutionError: Texto vazio [line 3]\n    at throwExecutionError",
            },
        }
    },
}


class TestExtractErrorMessage(unittest.TestCase):

    def test_the_real_message_is_returned(self):
        error = REAL_ERROR_EXECUTION["data"]["resultData"]["runData"]["Preparar nota"][0]["error"]
        self.assertEqual(extract_error_message(error), "Texto vazio [line 3]")

    def test_the_wrapper_name_is_stripped(self):
        error = {"name": "WrappedExecutionError", "message": "WrappedExecutionError: algo quebrou"}
        self.assertEqual(extract_error_message(error), "algo quebrou")

    def test_the_line_is_added_when_missing(self):
        error = {"name": "NodeOperationError", "message": "falhou", "lineNumber": 7}
        self.assertEqual(extract_error_message(error), "falhou (line 7)")

    def test_the_line_is_not_repeated(self):
        error = {"name": "NodeOperationError", "message": "falhou [line 3]", "lineNumber": 3}
        self.assertEqual(extract_error_message(error), "falhou [line 3]")

    def test_description_is_used_when_there_is_no_message(self):
        error = {"name": "Error", "description": "detalhe util"}
        self.assertEqual(extract_error_message(error), "detalhe util")

    def test_a_plain_string_still_works(self):
        self.assertEqual(extract_error_message("deu ruim"), "deu ruim")

    def test_an_empty_error_does_not_crash(self):
        self.assertEqual(extract_error_message({}), "Unknown error")


class TestFindFailedNodes(unittest.TestCase):

    def test_the_failing_node_is_found(self):
        failed = find_failed_nodes(REAL_ERROR_EXECUTION)
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["node"], "Preparar nota")
        self.assertEqual(failed[0]["message"], "Texto vazio [line 3]")
        self.assertEqual(failed[0]["previous_node"], "Receber nota")
        self.assertEqual(failed[0]["line"], 3)

    def test_a_successful_execution_has_no_failures(self):
        ok = {"status": "success", "data": {"resultData": {"runData": {
            "A": [{"executionStatus": "success", "source": []}]}}}}
        self.assertEqual(find_failed_nodes(ok), [])

    def test_an_execution_without_data_does_not_crash(self):
        self.assertEqual(find_failed_nodes({}), [])
        self.assertEqual(find_failed_nodes({"data": None}), [])


class TestSummarize(unittest.TestCase):

    def test_the_headline_names_the_node_and_the_reason(self):
        summary = summarize_execution(REAL_ERROR_EXECUTION)
        self.assertIn("Preparar nota", summary["headline"])
        self.assertIn("Texto vazio", summary["headline"])
        self.assertEqual(summary["status"], "error")

    def test_a_success_says_so(self):
        ok = {"status": "success", "finished": True,
              "data": {"resultData": {"runData": {"A": [{"executionStatus": "success"}],
                                                   "B": [{"executionStatus": "success"}]}}}}
        summary = summarize_execution(ok)
        self.assertIn("succeeded", summary["headline"])
        self.assertEqual(summary["nodes_run"], 2)

    def test_a_running_execution_says_it_is_running(self):
        summary = summarize_execution({"status": "running"})
        self.assertIn("running", summary["headline"])

    def test_a_cancelled_execution_says_so(self):
        summary = summarize_execution({"status": "canceled"})
        self.assertIn("cancelled", summary["headline"])


class TestDescribeFailure(unittest.TestCase):

    def test_the_sentence_mentions_the_node_and_the_chain(self):
        text = describe_failure(REAL_ERROR_EXECUTION)
        self.assertIn("Preparar nota", text)
        self.assertIn("Texto vazio", text)
        self.assertIn("Receber nota", text)

    def test_the_stack_is_not_spoken(self):
        text = describe_failure(REAL_ERROR_EXECUTION)
        self.assertNotIn("at throwExecutionError", text)

    def test_the_stack_is_available_for_copying(self):
        error = REAL_ERROR_EXECUTION["data"]["resultData"]["error"]
        self.assertIn("at throwExecutionError", error_stack(error))


if __name__ == "__main__":
    unittest.main()
