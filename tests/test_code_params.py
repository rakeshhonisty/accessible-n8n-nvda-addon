# -*- coding: utf-8 -*-
"""
The `code` node: n8n reads the script from jsCode or pythonCode.

The add-on collects a single "Source Code" field. Written flat as
`parameters.code`, n8n ignores it and the node runs empty. These tests
lock the mapping in place.
"""
import os
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)

from nested_parameters import build_code_params, build_nested_parameters
from parameter_builders import normalize_workflow_parameters


class TestCodeParams(unittest.TestCase):

    def test_javascript_goes_to_jscode(self):
        params = build_code_params({
            "language": "javaScript",
            "code": "return [{ json: { status: 'erro' } }];",
        })
        self.assertIn("jsCode", params)
        self.assertEqual(params["jsCode"], "return [{ json: { status: 'erro' } }];")
        self.assertNotIn("code", params)

    def test_python_goes_to_pythoncode(self):
        params = build_code_params({
            "language": "python",
            "code": "return [{'json': {'status': 'erro'}}]",
        })
        self.assertIn("pythonCode", params)
        self.assertNotIn("jsCode", params)
        self.assertNotIn("code", params)

    def test_the_language_is_recorded(self):
        params = build_code_params({"language": "python", "code": "x"})
        self.assertEqual(params["language"], "python")
        params = build_code_params({"language": "javaScript", "code": "x"})
        self.assertEqual(params["language"], "javaScript")

    def test_switching_language_removes_the_other_script(self):
        params = build_code_params({"language": "javaScript", "code": "js"})
        params = build_code_params({"language": "python", "code": "py"}, params)
        self.assertNotIn("jsCode", params)
        self.assertIn("pythonCode", params)

    def test_the_builder_is_registered_for_the_code_node(self):
        params = build_nested_parameters(
            "n8n-nodes-base.code",
            {"language": "javaScript", "code": "return [];"},
            {},
            2.0,
        )
        self.assertIn("jsCode", params)

    def test_nothing_is_written_when_no_source_is_given(self):
        params = build_code_params({"language": "javaScript"}, {"jsCode": "old"})
        self.assertEqual(params["jsCode"], "old")

    def test_a_legacy_workflow_is_repaired_on_save(self):
        nodes = [{
            "type": "n8n-nodes-base.code",
            "parameters": {"language": "javaScript", "code": "return [{json:{a:1}}];"},
        }]
        changed = normalize_workflow_parameters(nodes)
        params = nodes[0]["parameters"]
        self.assertEqual(changed, 1)
        self.assertIn("jsCode", params)
        self.assertNotIn("code", params)

    def test_a_workflow_that_is_already_right_is_left_alone(self):
        nodes = [{
            "type": "n8n-nodes-base.code",
            "parameters": {"language": "javaScript", "jsCode": "return [];"},
        }]
        changed = normalize_workflow_parameters(nodes)
        self.assertEqual(changed, 0)
        self.assertIn("jsCode", nodes[0]["parameters"])


if __name__ == "__main__":
    unittest.main()
