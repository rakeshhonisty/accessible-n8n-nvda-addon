# -*- coding: utf-8 -*-
"""
Accessible Node Configuration Dialog.
Presents accessible controls for configuring node parameters, expressions, and credentials.
"""

import json
try:
    import wx
except ImportError:
    wx = None

try:
    from ..node_catalog import get_node_definition, get_node_credentials
    from ..workflow_builder import Node
    from ..speech_helper import speak
    from ..parameter_builders import build_schedule_trigger_params
    from ..nested_parameters import build_nested_parameters, read_node_fields
    from .credential_picker_dialog import CredentialPickerDialog
except (ImportError, ValueError):
    from node_catalog import get_node_definition, get_node_credentials
    from workflow_builder import Node
    from speech_helper import speak
    from parameter_builders import build_schedule_trigger_params
    from nested_parameters import build_nested_parameters, read_node_fields
    from credential_picker_dialog import CredentialPickerDialog


class NodeConfigDialog:
    """wx.Dialog for editing parameters of an n8n node."""

    def __init__(self, parent, node: Node, api_client=None):
        if not wx:
            return
        self.node = node
        self.api = api_client
        self.definition = get_node_definition(node.type)
        self.field_controls = {}
        self.credential_buttons = {}

        self.dialog = wx.Dialog(
            parent,
            title=f"Configure Node: {node.name} ({self.definition.get('name', node.type)})",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )

        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Node Name
        name_sizer = wx.BoxSizer(wx.HORIZONTAL)
        name_label = wx.StaticText(self.dialog, label="&Node Name:")
        self.name_ctrl = wx.TextCtrl(self.dialog, value=self.node.name)
        name_sizer.Add(name_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        name_sizer.Add(self.name_ctrl, 1, wx.EXPAND)
        main_sizer.Add(name_sizer, 0, wx.EXPAND | wx.ALL, 8)

        # Node Description
        desc_text = self.definition.get("description", "")
        if desc_text:
            desc_label = wx.StaticText(self.dialog, label=f"Info: {desc_text}")
            desc_label.Wrap(450)
            main_sizer.Add(desc_label, 0, wx.ALL, 8)

        # Parameter fields from definition
        fields = self.definition.get("fields", [])
        # n8n stores the real value inside a container for some node types
        # (the condition of an `if` node, the script of a `code` node).
        # The dialog shows one field per row, so the values are read back
        # from the place n8n keeps them.
        stored = read_node_fields(self.node.type, self.node.parameters)
        if fields:
            fields_box = wx.StaticBox(self.dialog, label="Parameters")
            fields_sizer = wx.StaticBoxSizer(fields_box, wx.VERTICAL)

            for fld in fields:
                key = fld["key"]
                label_text = fld.get("label", key)
                fld_type = fld.get("type", "string")
                current_val = stored.get(key, fld.get("default", ""))

                row_sizer = wx.BoxSizer(wx.VERTICAL)
                # The controls of a StaticBox must be children of the box,
                # not of the dialog: wx refuses a window that belongs to
                # two sizers, and a screen reader then reads the wrong
                # group name.
                field_label = wx.StaticText(fields_box, label=f"{label_text}:")
                row_sizer.Add(field_label, 0, wx.BOTTOM, 2)

                if fld_type == "choice":
                    choices = fld.get("choices", [])
                    ctrl = wx.Choice(fields_box, choices=choices)
                    if str(current_val) in choices:
                        ctrl.SetStringSelection(str(current_val))
                    elif choices:
                        ctrl.SetSelection(0)
                elif fld_type == "text":
                    # No TE_PROCESS_TAB: the Tab key becomes a tab
                    # character inside the box instead of moving to the
                    # next control, so the user gets stuck in the field
                    # and can neither go forward nor back.
                    ctrl = wx.TextCtrl(
                        fields_box,
                        value=str(current_val) if current_val is not None else "",
                        style=wx.TE_MULTILINE,
                        size=(-1, 100)
                    )
                elif fld_type == "boolean":
                    ctrl = wx.CheckBox(fields_box, label=label_text)
                    ctrl.SetValue(bool(current_val))
                else: # string / number
                    ctrl = wx.TextCtrl(
                        fields_box,
                        value=str(current_val) if current_val is not None else ""
                    )

                self.field_controls[key] = (ctrl, fld_type)
                row_sizer.Add(ctrl, 1 if fld_type == "text" else 0, wx.EXPAND | wx.BOTTOM, 6)
                fields_sizer.Add(row_sizer, 1 if fld_type == "text" else 0, wx.EXPAND | wx.ALL, 4)

            main_sizer.Add(fields_sizer, 1, wx.EXPAND | wx.ALL, 8)
        else:
            # Raw JSON parameters fallback
            raw_box = wx.StaticBox(self.dialog, label="Node Parameters (Raw JSON)")
            raw_sizer = wx.StaticBoxSizer(raw_box, wx.VERTICAL)
            raw_label = wx.StaticText(self.dialog, label="&Parameters JSON:")
            raw_sizer.Add(raw_label, 0, wx.BOTTOM, 4)

            formatted_json = json.dumps(self.node.parameters, indent=2)
            self.raw_params_ctrl = wx.TextCtrl(
                self.dialog,
                value=formatted_json,
                style=wx.TE_MULTILINE,
                size=(-1, 150)
            )
            raw_sizer.Add(self.raw_params_ctrl, 1, wx.EXPAND)
            main_sizer.Add(raw_sizer, 1, wx.EXPAND | wx.ALL, 8)

        # Credentials section -----------------------------------------------------
        cred_slots = get_node_credentials(self.node.type)
        if cred_slots:
            cred_box = wx.StaticBox(self.dialog, label="Credentials (n8n refuses to activate without them)")
            cred_sizer = wx.StaticBoxSizer(cred_box, wx.VERTICAL)

            attached = self.node.credentials or {}
            for slot in cred_slots:
                slot_type = slot.get("type", "")
                label = slot.get("label") or slot_type
                if slot.get("required"):
                    label = f"{label} (required)"
                current = attached.get(slot_type)
                current_text = current.get("name") if current else "NOT SET"

                row = wx.BoxSizer(wx.HORIZONTAL)
                lbl = wx.StaticText(cred_box, label=f"{label}:")
                row.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

                value_label = wx.StaticText(cred_box, label=current_text)
                row.Add(value_label, 1, wx.ALIGN_CENTER_VERTICAL)

                btn = wx.Button(cred_box, label="Ch&ange...")
                btn.SetName(slot_type)
                btn.Bind(wx.EVT_BUTTON, self._on_choose_credential)
                row.Add(btn, 0)
                cred_sizer.Add(row, 0, wx.EXPAND | wx.ALL, 6)

                self.credential_buttons[slot_type] = (value_label, btn)

            main_sizer.Add(cred_sizer, 0, wx.EXPAND | wx.ALL, 8)
        elif self.api is not None:
            hint = wx.StaticText(
                self.dialog,
                label="This node type does not declare a credential in n8n."
            )
            main_sizer.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Disabled status checkbox
        self.disabled_chk = wx.CheckBox(self.dialog, label="&Disable this node during execution")
        self.disabled_chk.SetValue(self.node.disabled)
        main_sizer.Add(self.disabled_chk, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Standard dialog buttons
        btn_sizer = self.dialog.CreateButtonSizer(wx.OK | wx.CANCEL)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((480, 400))
        self.name_ctrl.SetFocus()

    def _on_choose_credential(self, event):
        """Open the credential picker for the slot whose button was pressed."""
        if not self.api:
            speak("Connect to n8n first to manage credentials.")
            return

        slot_type = event.GetEventObject().GetName() if hasattr(event.GetEventObject(), "GetName") else None
        slot = None
        for candidate in get_node_credentials(self.node.type):
            if candidate.get("type") == slot_type:
                slot = candidate
                break
        if slot is None:
            # Fall back to the first slot when the event did not carry a name.
            slots = get_node_credentials(self.node.type)
            slot = slots[0] if slots else None
        if slot is None:
            return

        dlg = CredentialPickerDialog(self.dialog, self.api, self.node, slot)
        if dlg.ShowModal() == wx.ID_OK:
            if dlg.selected_ref is None:
                self.node.credentials.pop(slot["type"], None)
            else:
                self.node.credentials[slot["type"]] = dlg.selected_ref
            label, _btn = self.credential_buttons.get(slot["type"], (None, None))
            if label:
                label.SetLabel(dlg.selected_ref["name"] if dlg.selected_ref else "NOT SET")

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        if res == wx.ID_OK:
            self._save_values()
        self.dialog.Destroy()
        return res

    def _save_values(self):
        # Update name
        new_name = self.name_ctrl.GetValue().strip()
        if new_name:
            self.node.name = new_name

        self.node.disabled = self.disabled_chk.GetValue()

        # Update fields
        if self.field_controls:
            collected = {}
            for key, (ctrl, fld_type) in self.field_controls.items():
                if fld_type == "choice":
                    collected[key] = ctrl.GetStringSelection()
                elif fld_type == "boolean":
                    collected[key] = ctrl.GetValue()
                else:
                    collected[key] = ctrl.GetValue()

            # Some node types need their parameters reshaped before n8n will
            # honour them (schedule trigger -> rule.interval, if/filter ->
            # conditions.conditions[0]).
            nested = build_nested_parameters(
                self.node.type, collected, self.node.parameters,
                self.node.type_version,
            )
            if nested:
                self.node.parameters = nested
            else:
                self.node.parameters.update(collected)
        elif hasattr(self, "raw_params_ctrl"):
            try:
                parsed = json.loads(self.raw_params_ctrl.GetValue())
                self.node.parameters = parsed
            except Exception:
                speak("Warning: Invalid JSON in parameters. Kept previous parameters.")
