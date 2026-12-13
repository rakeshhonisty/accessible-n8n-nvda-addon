# -*- coding: utf-8 -*-
"""
Accessible Workflow Editor and Graph Builder for n8n.
Provides keyboard-driven node management, accessible parameter configuration,
and connection wiring without drag-and-drop.
"""

import json
try:
    import wx
except ImportError:
    wx = None

from typing import Optional, List, Dict, Any

try:
    from ..workflow_builder import WorkflowBuilder, Node
    from ..node_catalog import NODE_CATEGORIES, get_nodes_by_category, get_node_definition
    from ..api_client import N8nApiClient, N8nApiError
    from ..speech_helper import speak, play_success_sound, play_error_sound
    from .node_config_dialog import NodeConfigDialog
except (ImportError, ValueError):
    from workflow_builder import WorkflowBuilder, Node
    from node_catalog import NODE_CATEGORIES, get_nodes_by_category, get_node_definition
    from api_client import N8nApiClient, N8nApiError
    from speech_helper import speak, play_success_sound, play_error_sound
    from node_config_dialog import NodeConfigDialog


class ConnectNodesDialog:
    """Accessible dialog to wire source node output to target node input."""

    def __init__(self, parent, builder: WorkflowBuilder, preselect_source: Optional[str] = None):
        if not wx:
            return
        self.builder = builder
        self.dialog = wx.Dialog(
            parent,
            title="Connect Nodes (Wire Connection)",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.node_names = [n.name for n in self.builder.nodes]
        self._init_ui(preselect_source)

    def _init_ui(self, preselect_source: Optional[str]):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        info_label = wx.StaticText(
            self.dialog,
            label="Select the source node (output) and the target destination node (input):"
        )
        main_sizer.Add(info_label, 0, wx.ALL, 10)

        grid_sizer = wx.FlexGridSizer(rows=4, cols=2, vgap=8, hgap=10)
        grid_sizer.AddGrowableCol(1, 1)

        # Source Node
        grid_sizer.Add(wx.StaticText(self.dialog, label="&Source Node (From):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.src_choice = wx.Choice(self.dialog, choices=self.node_names)
        if preselect_source and preselect_source in self.node_names:
            self.src_choice.SetStringSelection(preselect_source)
        elif self.node_names:
            self.src_choice.SetSelection(0)
        grid_sizer.Add(self.src_choice, 1, wx.EXPAND)

        # Source Output Index
        grid_sizer.Add(wx.StaticText(self.dialog, label="Source Out&put Slot:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.src_output_choice = wx.Choice(self.dialog, choices=["Main Output 0 (Default / True)", "Main Output 1 (False / Branch 2)", "Output 2", "Output 3"])
        self.src_output_choice.SetSelection(0)
        grid_sizer.Add(self.src_output_choice, 1, wx.EXPAND)

        # Target Node
        grid_sizer.Add(wx.StaticText(self.dialog, label="&Target Node (To):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.target_choice = wx.Choice(self.dialog, choices=self.node_names)
        if len(self.node_names) > 1:
            # Pick a different default than source
            cur_src = self.src_choice.GetSelection()
            target_idx = 1 if cur_src == 0 else 0
            self.target_choice.SetSelection(target_idx)
        elif self.node_names:
            self.target_choice.SetSelection(0)
        grid_sizer.Add(self.target_choice, 1, wx.EXPAND)

        # Target Input Index
        grid_sizer.Add(wx.StaticText(self.dialog, label="Target &Input Slot:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.target_input_choice = wx.Choice(self.dialog, choices=["Main Input 0 (Default)", "Input 1", "Input 2"])
        self.target_input_choice.SetSelection(0)
        grid_sizer.Add(self.target_input_choice, 1, wx.EXPAND)

        main_sizer.Add(grid_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # Buttons
        btn_sizer = self.dialog.CreateButtonSizer(wx.OK | wx.CANCEL)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 10)

        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((460, 260))

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        if res == wx.ID_OK:
            src = self.src_choice.GetStringSelection()
            tgt = self.target_choice.GetStringSelection()
            src_out = self.src_output_choice.GetSelection()
            tgt_in = self.target_input_choice.GetSelection()

            if src == tgt:
                play_error_sound()
                speak("Cannot connect a node to itself.")
                return wx.ID_CANCEL

            success = self.builder.connect_nodes(src, tgt, source_output=src_out, target_input=tgt_in)
            if success:
                play_success_sound()
                speak(f"Connected {src} to {tgt}.")
            else:
                play_error_sound()
                speak("Failed to create connection.")
        self.dialog.Destroy()
        return res


class AddNodeDialog:
    """Accessible dialog to select and add a new node type."""

    def __init__(self, parent):
        if not wx:
            return
        self.dialog = wx.Dialog(
            parent,
            title="Add New Node",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.selected_node_type: Optional[str] = None
        self.selected_name: Optional[str] = None
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Category Choice
        cat_sizer = wx.BoxSizer(wx.HORIZONTAL)
        cat_label = wx.StaticText(self.dialog, label="Cate&gory:")
        self.cat_choice = wx.Choice(self.dialog, choices=NODE_CATEGORIES)
        self.cat_choice.SetSelection(0)
        self.cat_choice.Bind(wx.EVT_CHOICE, self._on_category_changed)
        cat_sizer.Add(cat_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        cat_sizer.Add(self.cat_choice, 1, wx.EXPAND)
        main_sizer.Add(cat_sizer, 0, wx.EXPAND | wx.ALL, 8)

        # Node Types List
        node_label = wx.StaticText(self.dialog, label="&Available Node Types:")
        main_sizer.Add(node_label, 0, wx.LEFT | wx.RIGHT, 8)

        self.nodes_list = wx.ListBox(self.dialog, style=wx.LB_SINGLE)
        self.nodes_list.Bind(wx.EVT_LISTBOX, self._on_node_selected)
        main_sizer.Add(self.nodes_list, 1, wx.EXPAND | wx.ALL, 8)

        # Description text
        self.desc_text = wx.StaticText(self.dialog, label="")
        self.desc_text.Wrap(420)
        main_sizer.Add(self.desc_text, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Node Custom Name
        name_sizer = wx.BoxSizer(wx.HORIZONTAL)
        name_label = wx.StaticText(self.dialog, label="&Node Label (Optional):")
        self.name_ctrl = wx.TextCtrl(self.dialog)
        name_sizer.Add(name_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        name_sizer.Add(self.name_ctrl, 1, wx.EXPAND)
        main_sizer.Add(name_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Buttons
        btn_sizer = self.dialog.CreateButtonSizer(wx.OK | wx.CANCEL)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

        self._populate_category_nodes()
        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((480, 420))
        self.nodes_list.SetFocus()

    def _on_category_changed(self, event):
        self._populate_category_nodes()

    def _populate_category_nodes(self):
        cat = self.cat_choice.GetStringSelection()
        nodes = get_nodes_by_category(cat)
        self.nodes_list.Clear()
        self.category_nodes = nodes
        for item in nodes:
            self.nodes_list.Append(f"{item['name']} - {item['description'][:60]}...", clientData=item["node_type"])

        if self.nodes_list.GetCount() > 0:
            self.nodes_list.SetSelection(0)
            self._update_description()

    def _on_node_selected(self, event):
        self._update_description()

    def _update_description(self):
        sel = self.nodes_list.GetSelection()
        if sel != wx.NOT_FOUND and sel < len(self.category_nodes):
            item = self.category_nodes[sel]
            self.desc_text.SetLabel(f"Description: {item.get('description', '')}")
            if not self.name_ctrl.GetValue():
                self.name_ctrl.SetValue(item["name"])

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        if res == wx.ID_OK:
            sel = self.nodes_list.GetSelection()
            if sel != wx.NOT_FOUND:
                self.selected_node_type = self.nodes_list.GetClientData(sel)
                self.selected_name = self.name_ctrl.GetValue().strip()
        self.dialog.Destroy()
        return res


class WorkflowEditorDialog:
    """Main Accessible Workflow Builder Dialog."""

    def __init__(self, parent, builder: WorkflowBuilder, api_client: N8nApiClient):
        if not wx:
            return
        self.builder = builder
        self.api = api_client
        self.parent = parent

        self.dialog = wx.Dialog(
            parent,
            title=f"Workflow Editor: {builder.name}",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.dialog.SetMinSize((700, 520))
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Header Info: Workflow Name and Active State
        header_sizer = wx.BoxSizer(wx.HORIZONTAL)
        name_label = wx.StaticText(self.dialog, label="Workflow Name:")
        self.wf_name_ctrl = wx.TextCtrl(self.dialog, value=self.builder.name)
        header_sizer.Add(name_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        header_sizer.Add(self.wf_name_ctrl, 1, wx.EXPAND | wx.RIGHT, 12)

        self.active_chk = wx.CheckBox(self.dialog, label="Active (Listening)")
        self.active_chk.SetValue(self.builder.active)
        header_sizer.Add(self.active_chk, 0, wx.ALIGN_CENTER_VERTICAL)
        main_sizer.Add(header_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Center area: Nodes list and connection details
        center_sizer = wx.BoxSizer(wx.HORIZONTAL)

        # Left pane: Nodes list
        nodes_box = wx.StaticBox(self.dialog, label="Workflow Nodes")
        nodes_box_sizer = wx.StaticBoxSizer(nodes_box, wx.VERTICAL)

        nodes_desc = wx.StaticText(nodes_box, label="Nodes in Workflow:")
        nodes_box_sizer.Add(nodes_desc, 0, wx.BOTTOM, 4)

        self.nodes_list = wx.ListBox(nodes_box, style=wx.LB_SINGLE)
        self.nodes_list.Bind(wx.EVT_LISTBOX, self._on_node_selection_changed)
        nodes_box_sizer.Add(self.nodes_list, 1, wx.EXPAND | wx.BOTTOM, 6)

        # Node action buttons
        btn_grid = wx.GridSizer(rows=2, cols=3, vgap=4, hgap=4)

        self.add_node_btn = wx.Button(nodes_box, label="&Add Node...")
        self.add_node_btn.Bind(wx.EVT_BUTTON, self._on_add_node)
        btn_grid.Add(self.add_node_btn, 0, wx.EXPAND)

        self.cfg_node_btn = wx.Button(nodes_box, label="Configure &Node...")
        self.cfg_node_btn.Bind(wx.EVT_BUTTON, self._on_config_node)
        btn_grid.Add(self.cfg_node_btn, 0, wx.EXPAND)

        self.del_node_btn = wx.Button(nodes_box, label="Remove Node")
        self.del_node_btn.Bind(wx.EVT_BUTTON, self._on_remove_node)
        btn_grid.Add(self.del_node_btn, 0, wx.EXPAND)

        self.connect_btn = wx.Button(nodes_box, label="&Wire / Connect...")
        self.connect_btn.Bind(wx.EVT_BUTTON, self._on_connect_nodes)
        btn_grid.Add(self.connect_btn, 0, wx.EXPAND)

        self.disconnect_btn = wx.Button(nodes_box, label="&Disconnect...")
        self.disconnect_btn.Bind(wx.EVT_BUTTON, self._on_disconnect_nodes)
        btn_grid.Add(self.disconnect_btn, 0, wx.EXPAND)

        self.summary_btn = wx.Button(nodes_box, label="&Inspect Flow")
        self.summary_btn.Bind(wx.EVT_BUTTON, self._on_inspect_flow)
        btn_grid.Add(self.summary_btn, 0, wx.EXPAND)

        nodes_box_sizer.Add(btn_grid, 0, wx.EXPAND)
        center_sizer.Add(nodes_box_sizer, 1, wx.EXPAND | wx.RIGHT, 8)

        # Right pane: Details & Wiring Inspector of selected node
        details_box = wx.StaticBox(self.dialog, label="Selected Node Wiring & Info")
        details_box_sizer = wx.StaticBoxSizer(details_box, wx.VERTICAL)

        self.node_info_text = wx.TextCtrl(
            details_box,
            style=wx.TE_MULTILINE | wx.TE_READONLY
        )
        details_box_sizer.Add(self.node_info_text, 1, wx.EXPAND)
        center_sizer.Add(details_box_sizer, 1, wx.EXPAND)

        main_sizer.Add(center_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # Bottom Bar: Validate, Save to n8n, Close
        bottom_sizer = wx.BoxSizer(wx.HORIZONTAL)

        self.validate_btn = wx.Button(self.dialog, label="&Validate Graph")
        self.validate_btn.Bind(wx.EVT_BUTTON, self._on_validate)
        bottom_sizer.Add(self.validate_btn, 0, wx.RIGHT, 8)

        self.save_btn = wx.Button(self.dialog, label="&Save to n8n")
        self.save_btn.Bind(wx.EVT_BUTTON, self._on_save_to_n8n)
        bottom_sizer.Add(self.save_btn, 0, wx.RIGHT, 8)

        close_btn = wx.Button(self.dialog, wx.ID_CLOSE, label="&Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda evt: self.dialog.EndModal(wx.ID_OK))
        bottom_sizer.Add(close_btn, 0)

        main_sizer.Add(bottom_sizer, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)

        self._refresh_nodes_list()
        self.dialog.SetSizer(main_sizer)
        self.nodes_list.SetFocus()

    def _refresh_nodes_list(self):
        self.nodes_list.Clear()
        for idx, node in enumerate(self.builder.nodes, 1):
            inc, outg = self.builder.get_node_connections(node.name)
            conn_badge = f"[In: {len(inc)}, Out: {len(outg)}]"
            status_badge = " [DISABLED]" if node.disabled else ""
            label = f"{idx}. {node.name} - {node.type.split('.')[-1]} {conn_badge}{status_badge}"
            self.nodes_list.Append(label, clientData=node.name)

        if self.nodes_list.GetCount() > 0:
            self.nodes_list.SetSelection(0)
            self._update_node_details()

    def _on_node_selection_changed(self, event):
        self._update_node_details()

    def _update_node_details(self):
        sel = self.nodes_list.GetSelection()
        if sel == wx.NOT_FOUND:
            self.node_info_text.SetValue("No node selected.")
            return

        node_name = self.nodes_list.GetClientData(sel)
        node = self.builder.get_node(node_name)
        if not node:
            return

        inc, outg = self.builder.get_node_connections(node.name)
        lines = [
            f"Node Name: {node.name}",
            f"Node Type: {node.type} (v{node.type_version})",
            f"Status: {'Disabled' if node.disabled else 'Active'}",
            "",
            "--- INCOMING CONNECTIONS ---"
        ]
        if inc:
            for c in inc:
                lines.append(f"  * From [{c['source_node']}] (Output slot {c['source_output']}) -> (Input slot {c['target_input']})")
        else:
            lines.append("  (None - Workflow Trigger / Entry point)")

        lines.append("\n--- OUTGOING CONNECTIONS ---")
        if outg:
            for c in outg:
                lines.append(f"  * Sends to [{c['target_node']}] (Output slot {c['source_output']}) -> (Input slot {c['target_input']})")
        else:
            lines.append("  (None - Terminal node)")

        lines.append("\n--- CURRENT PARAMETERS ---")
        lines.append(json.dumps(node.parameters, indent=2))

        self.node_info_text.SetValue("\n".join(lines))

    def _on_add_node(self, event):
        dlg = AddNodeDialog(self.dialog)
        if dlg.ShowModal() == wx.ID_OK and dlg.selected_node_type:
            def_data = get_node_definition(dlg.selected_node_type)
            params = dict(def_data.get("defaultParameters", {}))
            new_node = self.builder.add_node(
                node_type=dlg.selected_node_type,
                name=dlg.selected_name,
                parameters=params
            )
            self._refresh_nodes_list()
            # Select newly added node
            for i in range(self.nodes_list.GetCount()):
                if self.nodes_list.GetClientData(i) == new_node.name:
                    self.nodes_list.SetSelection(i)
                    self._update_node_details()
                    break
            play_success_sound()
            speak(f"Added node {new_node.name}.")

    def _on_config_node(self, event):
        sel = self.nodes_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a node first.")
            return
        node_name = self.nodes_list.GetClientData(sel)
        node = self.builder.get_node(node_name)
        if not node:
            return
        dlg = NodeConfigDialog(self.dialog, node, self.api)
        if dlg.ShowModal() == wx.ID_OK:
            self._refresh_nodes_list()
            speak(f"Configured node {node.name}.")

    def _on_remove_node(self, event):
        sel = self.nodes_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a node to remove.")
            return
        node_name = self.nodes_list.GetClientData(sel)
        if wx.MessageBox(f"Are you sure you want to remove node '{node_name}' and all its connections?", "Confirm Remove Node", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
            self.builder.remove_node(node_name)
            self._refresh_nodes_list()
            play_success_sound()
            speak(f"Removed node {node_name}.")

    def _on_connect_nodes(self, event):
        if len(self.builder.nodes) < 2:
            speak("At least two nodes are required to wire connections.")
            return
        sel = self.nodes_list.GetSelection()
        src_name = self.nodes_list.GetClientData(sel) if sel != wx.NOT_FOUND else None
        dlg = ConnectNodesDialog(self.dialog, self.builder, preselect_source=src_name)
        if dlg.ShowModal() == wx.ID_OK:
            self._refresh_nodes_list()

    def _on_disconnect_nodes(self, event):
        sel = self.nodes_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a node to manage connections.")
            return
        node_name = self.nodes_list.GetClientData(sel)
        inc, outg = self.builder.get_node_connections(node_name)
        all_conns = []
        for c in outg:
            all_conns.append((f"Disconnect Outgoing: {node_name} -> {c['target_node']}", c['source_node'], c['target_node'], c['source_output'], c['target_input']))
        for c in inc:
            all_conns.append((f"Disconnect Incoming: {c['source_node']} -> {node_name}", c['source_node'], c['target_node'], c['source_output'], c['target_input']))

        if not all_conns:
            speak(f"Node {node_name} has no connections to disconnect.")
            return

        choices = [item[0] for item in all_conns]
        choice_dlg = wx.SingleChoiceDialog(self.dialog, "Select connection to remove:", "Disconnect Nodes", choices)
        if choice_dlg.ShowModal() == wx.ID_OK:
            idx = choice_dlg.GetSelection()
            item = all_conns[idx]
            self.builder.disconnect_nodes(item[1], item[2], source_output=item[3], target_input=item[4])
            self._refresh_nodes_list()
            play_success_sound()
            speak("Connection removed.")
        choice_dlg.Destroy()

    def _on_inspect_flow(self, event):
        summary = self.builder.get_readable_summary()
        flow_dlg = wx.Dialog(self.dialog, title="Workflow Flow Summary", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        f_sizer = wx.BoxSizer(wx.VERTICAL)
        f_text = wx.TextCtrl(flow_dlg, value=summary, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(500, 350))
        f_sizer.Add(f_text, 1, wx.EXPAND | wx.ALL, 10)
        btn = flow_dlg.CreateButtonSizer(wx.OK)
        f_sizer.Add(btn, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)
        flow_dlg.SetSizer(f_sizer)
        flow_dlg.ShowModal()
        flow_dlg.Destroy()

    def _on_validate(self, event):
        issues = self.builder.validate()
        if not issues:
            play_success_sound()
            speak("Workflow graph validation passed! No issues detected.")
            wx.MessageBox("Workflow validation passed with zero errors.", "Validation Success", wx.OK | wx.ICON_INFORMATION)
        else:
            play_error_sound()
            msg = "\n".join([f"- {iss}" for iss in issues])
            speak(f"Validation found {len(issues)} issue(s).")
            wx.MessageBox(f"Validation warnings:\n\n{msg}", "Validation Warnings", wx.OK | wx.ICON_WARNING)

    def _on_save_to_n8n(self, event):
        # Update workflow name and active
        self.builder.name = self.wf_name_ctrl.GetValue().strip() or "Untitled Workflow"
        wants_active = self.active_chk.GetValue()
        self.builder.active = wants_active

        data = self.builder.to_dict()
        try:
            if self.builder.id:
                res = self.api.update_workflow(self.builder.id, data)
                speak(f"Successfully updated workflow {self.builder.name} on n8n.")
            else:
                res = self.api.create_workflow(data)
                self.builder.id = res.get("id")
                speak(f"Successfully created workflow {self.builder.name} on n8n (ID: {self.builder.id}).")

            # "active" is a read-only field in the n8n body, so activation is a
            # separate call made after the workflow exists.
            if wants_active and self.builder.id:
                try:
                    self.api.activate_workflow(self.builder.id)
                    speak("Workflow activated.")
                except N8nApiError as e:
                    play_error_sound()
                    speak(f"Workflow saved but could not be activated: {str(e)}")
            elif not wants_active and self.builder.id:
                try:
                    self.api.deactivate_workflow(self.builder.id)
                except N8nApiError:
                    pass

            play_success_sound()
        except N8nApiError as e:
            play_error_sound()
            speak(f"Error saving workflow: {str(e)}")
            wx.MessageBox(f"Failed to save workflow to n8n:\n\n{str(e)}", "n8n API Error", wx.OK | wx.ICON_ERROR)
        except Exception as e:
            play_error_sound()
            speak(f"Unexpected error: {str(e)}")

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        self.dialog.Destroy()
        return res
