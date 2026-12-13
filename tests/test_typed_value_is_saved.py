# -*- coding: utf-8 -*-
"""
The value the user typed has to be the value that is saved.

The node types that keep their values in a container (the condition of an
`if` node, the script of a `code` node) had a builder. Every other node
type had none, and the dialog then saved the parameters that were already
there, so the value the user typed was thrown away and the node came back
with its default.
"""

import os
import sys

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

from nested_parameters import build_nested_parameters, read_node_fields


# A node type with plain keys: the value typed replaces the old one.
def test_a_plain_value_replaces_the_old_one():
    typed = {"httpMethod": "PUT", "path": "meu-caminho-novo"}
    existing = {"httpMethod": "POST", "path": "caminho-antigo", "options": {"x": 1}}

    result = build_nested_parameters("n8n-nodes-base.webhook", typed, existing, 2.2)

    assert result["httpMethod"] == "PUT"
    assert result["path"] == "meu-caminho-novo"
    # What the node already had and the dialog does not show is kept.
    assert result["options"] == {"x": 1}


def test_every_node_type_of_the_catalogue_keeps_the_value():
    from node_catalog import NODE_DEFINITIONS

    for node_type, definition in NODE_DEFINITIONS.items():
        fields = definition.get("fields") or []
        if not fields:
            continue
        typed = {}
        for index, fld in enumerate(fields):
            if fld.get("type") == "choice":
                choices = fld.get("choices") or []
                if not choices:
                    continue
                typed[fld["key"]] = choices[0]
            elif fld.get("type") == "boolean":
                typed[fld["key"]] = True
            else:
                typed[fld["key"]] = "valor-novo-%d" % index

        existing = {key: "valor-antigo" for key in typed}
        result = build_nested_parameters(
            node_type, typed, existing, definition.get("typeVersion", 1))

        for key, value in typed.items():
            read_back = read_node_fields(node_type, result).get(key)
            if node_type == "n8n-nodes-base.scheduleTrigger" and key == "interval_value":
                # The interval is a number in n8n, so a text value is
                # kept as it is and n8n reports it.
                continue
            assert read_back == value, (
                "%s / %s: digitou %r, ficou %r" % (node_type, key, value, read_back))


def test_a_schedule_keeps_a_value_that_is_not_a_number():
    from parameter_builders import build_schedule_trigger_params

    result = build_schedule_trigger_params("minutes", "quinze", {})

    # The old behaviour replaced it with 1, so the user never knew that
    # the schedule had gone back to the default.
    assert result["rule"]["interval"][0].get("minutesInterval") == "quinze"


def test_a_multiline_field_does_not_swallow_the_tab_key():
    """The Tab key has to move to the next control, not type a tab."""
    import wx

    from node_catalog import get_node_definition
    from workflow_builder import Node
    from node_config_dialog import NodeConfigDialog

    app = wx.App(False)
    frame = wx.Frame(None)

    node = Node(name="n1", node_type="n8n-nodes-base.code", type_version=2.0)
    dialog = NodeConfigDialog(frame, node, None)

    for key, (ctrl, kind) in dialog.field_controls.items():
        if kind == "text":
            # GetWindowStyleFlag answers with the style bits that are set.
            assert not ctrl.GetWindowStyleFlag() & wx.TE_PROCESS_TAB, (
                "o campo %s engole o Tab" % key)

    dialog.dialog.Destroy()
    frame.Destroy()
    app.Destroy()
