# -*- coding: utf-8 -*-
"""
The if node has to compare, and take the branch that matches.

The version of the node decides the shape of the condition. Version 1
keeps it in conditions.string[] with value1/value2 and the operation
"equal". Version 2 keeps it in conditions.conditions[0] with
leftValue/rightValue and the operation "equals".

The parameters the add-on builds are the version 2 shape, so a node that
still says version 1 is never compared: it stores the condition and
always takes the same branch, whatever the user typed.
"""
import os
import sys
import unittest

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)

from parameter_builders import normalize_workflow_parameters
from workflow_builder import WorkflowBuilder


def if_node(type_version, right_value="inexistente"):
    return {
        "name": "no3",
        "type": "n8n-nodes-base.if",
        "typeVersion": type_version,
        "position": [0, 0],
        "parameters": {
            "conditions": {
                "options": {"caseSensitive": True, "leftValue": "", "version": 1,
                            "typeValidation": "strict"},
                "conditions": [
                    {
                        "leftValue": "={{ $json.status }}",
                        "rightValue": right_value,
                        "operator": {"type": "string", "operation": "equals"},
                    }
                ],
                "combinator": "and",
            },
            "looseTypeValidation": False,
            "options": {},
        },
    }


class TestTheIfNodeCompares(unittest.TestCase):

    def test_a_node_of_version_1_moves_to_version_2(self):
        nodes = [if_node(1)]
        normalize_workflow_parameters(nodes)
        self.assertEqual(nodes[0]["typeVersion"], 2.4)

    def test_the_marker_follows_the_version_of_the_node(self):
        nodes = [if_node(1)]
        normalize_workflow_parameters(nodes)
        options = nodes[0]["parameters"]["conditions"]["options"]
        # 2.4 wants the marker 4, otherwise n8n stores the condition
        # but never compares it.
        self.assertEqual(options["version"], 4)

    def test_a_node_of_version_2_is_left_alone(self):
        nodes = [if_node(2.4)]
        normalize_workflow_parameters(nodes)
        self.assertEqual(nodes[0]["typeVersion"], 2.4)

    def test_the_old_shape_is_left_alone(self):
        # A node that really uses the version 1 shape keeps it: its
        # condition lives in conditions.string[] with value1/value2.
        nodes = [{
            "name": "no3",
            "type": "n8n-nodes-base.if",
            "typeVersion": 1,
            "parameters": {
                "conditions": {"string": [{"value1": "a", "value2": "b", "operation": "equal"}]},
                "combineOperation": "all",
            },
        }]
        normalize_workflow_parameters(nodes)
        self.assertEqual(nodes[0]["typeVersion"], 1)

    def test_a_new_node_gets_the_version_of_the_catalogue(self):
        builder = WorkflowBuilder(name="t")
        node = builder.add_node("n8n-nodes-base.if", name="no3")
        # Without a version the node got 1.0 and never compared.
        self.assertEqual(node.type_version, 2.4)

    def test_a_new_node_of_every_type_gets_the_version_of_the_catalogue(self):
        from node_catalog import NODE_DEFINITIONS

        for node_type, definition in NODE_DEFINITIONS.items():
            builder = WorkflowBuilder(name="t")
            node = builder.add_node(node_type)
            self.assertEqual(
                node.type_version, definition.get("typeVersion", 1.0),
                "%s ficou com a versão errada" % node_type)


if __name__ == "__main__":
    unittest.main()
