# -*- coding: utf-8 -*-
"""
Main Accessible Dialog for Accessible n8n NVDA Add-on.
Hosts the complete workflow manager, template hub, execution inspector,
multi-service API hub, and local server controller with full keyboard accessibility.
"""

import json
try:
    import wx
except ImportError:
    wx = None

from typing import Optional, List, Dict, Any

try:
    from ..api_client import N8nApiClient, N8nApiError
    from ..workflow_builder import WorkflowBuilder
    from ..credential_hub import CredentialHub, API_SERVICE_PROFILES
    from ..template_manager import TemplateManager
    from ..server_manager import LocalServerManager
    from ..speech_helper import speak, play_success_sound, play_error_sound
    from ..execution_errors import (
        describe_failure,
        find_failed_nodes,
        summarize_execution,
    )

    from .workflow_editor_dialog import WorkflowEditorDialog
    from .node_config_dialog import NodeConfigDialog
    from .execution_viewer_dialog import ExecutionViewerDialog
    from .credential_dialog import ServiceConfigDialog
    from .template_dialog import SaveCustomTemplateDialog, TemplateBrowserDialog
except (ImportError, ValueError):
    from api_client import N8nApiClient, N8nApiError
    from workflow_builder import WorkflowBuilder
    from credential_hub import CredentialHub, API_SERVICE_PROFILES
    from template_manager import TemplateManager
    from server_manager import LocalServerManager
    from speech_helper import speak, play_success_sound, play_error_sound
    from execution_errors import (
        describe_failure,
        find_failed_nodes,
        summarize_execution,
    )

    from workflow_editor_dialog import WorkflowEditorDialog
    from node_config_dialog import NodeConfigDialog
    from execution_viewer_dialog import ExecutionViewerDialog
    from credential_dialog import ServiceConfigDialog
    from template_dialog import SaveCustomTemplateDialog, TemplateBrowserDialog


class AccessibleN8nMainDialog:
    """Master Accessible wx.Dialog for n8n in NVDA."""

    def __init__(self, parent=None):
        if not wx:
            return

        self.cred_hub = CredentialHub()
        self.tpl_mgr = TemplateManager()
        self.server_mgr = LocalServerManager()

        n8n_url = self.cred_hub.get_n8n_url()
        n8n_key = self.cred_hub.get_n8n_api_key()
        self.api = N8nApiClient(base_url=n8n_url, api_key=n8n_key)

        self.workflows_data = []
        self.executions_data = []

        self.dialog = wx.Dialog(
            parent,
            title="Accessible n8n Workflow Manager",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.dialog.SetMinSize((820, 600))
        self._init_ui()

    def _on_refresh_shortcut(self, event=None):
        """F5 refreshes whichever tab is showing."""
        page = self.notebook.GetCurrentPage()
        if page is self.tab_executions:
            self._refresh_executions()
        elif page is self.tab_workflows:
            self._refresh_workflows()
        else:
            speak("Refresh is available on the Workflows and Executions tabs.")

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        self.notebook = wx.Notebook(self.dialog)

        # Tab 1: Workflows
        self.tab_workflows = self._create_workflows_tab(self.notebook)
        self.notebook.AddPage(self.tab_workflows, "&Workflows (Alt+W)")

        # Tab 2: Templates
        self.tab_templates = self._create_templates_tab(self.notebook)
        self.notebook.AddPage(self.tab_templates, "&Templates Hub (Alt+T)")

        # Tab 3: Executions
        self.tab_executions = self._create_executions_tab(self.notebook)
        self.notebook.AddPage(self.tab_executions, "&Executions Log (Alt+L)")

        # Tab 4: API & Credentials
        self.tab_credentials = self._create_credentials_tab(self.notebook)
        self.notebook.AddPage(self.tab_credentials, "&API & Credentials (Alt+C)")

        # Tab 5: Local Server
        self.tab_server = self._create_server_tab(self.notebook)
        self.notebook.AddPage(self.tab_server, "&Local Server (Alt+S)")

        main_sizer.Add(self.notebook, 1, wx.EXPAND | wx.ALL, 8)

        # Bottom Quick Server & Close Buttons
        bottom_sizer = wx.BoxSizer(wx.HORIZONTAL)
        
        self.quick_start_btn = wx.Button(self.dialog, label="Start &Local n8n Server (Alt+G)")
        self.quick_start_btn.Bind(wx.EVT_BUTTON, self._on_start_server)
        bottom_sizer.Add(self.quick_start_btn, 0, wx.RIGHT, 10)

        close_btn = wx.Button(self.dialog, wx.ID_CLOSE, label="&Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda evt: self.dialog.EndModal(wx.ID_OK))
        bottom_sizer.Add(close_btn, 0)

        main_sizer.Add(bottom_sizer, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 8)

        self.dialog.SetSizer(main_sizer)

        # Auto-load initial data
        wx.CallAfter(self._refresh_workflows)
        wx.CallAfter(self._refresh_server_status)

    # ----------------------------------------------------
    # TAB 1: WORKFLOWS
    # ----------------------------------------------------
    def _create_workflows_tab(self, parent) -> wx.Panel:
        panel = wx.Panel(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)

        # Top search / status
        top_sizer = wx.BoxSizer(wx.HORIZONTAL)
        search_label = wx.StaticText(panel, label="&Search Workflows:")
        self.wf_search_ctrl = wx.TextCtrl(panel)
        self.wf_search_ctrl.Bind(wx.EVT_TEXT, lambda e: self._populate_workflows_list())
        top_sizer.Add(search_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        top_sizer.Add(self.wf_search_ctrl, 1, wx.EXPAND | wx.RIGHT, 10)

        refresh_btn = wx.Button(panel, label="&Refresh (F5)")
        refresh_btn.Bind(wx.EVT_BUTTON, lambda e: self._refresh_workflows())
        top_sizer.Add(refresh_btn, 0)
        sizer.Add(top_sizer, 0, wx.EXPAND | wx.ALL, 8)

        # Workflows ListBox
        list_label = wx.StaticText(panel, label="&Workflows List:")
        sizer.Add(list_label, 0, wx.LEFT | wx.RIGHT, 8)

        self.wf_list = wx.ListBox(panel, style=wx.LB_SINGLE)
        sizer.Add(self.wf_list, 1, wx.EXPAND | wx.ALL, 8)

        # Workflow Action Buttons
        btn_grid = wx.GridSizer(rows=2, cols=5, vgap=6, hgap=6)

        new_btn = wx.Button(panel, label="&New Blank Workflow...")
        new_btn.Bind(wx.EVT_BUTTON, self._on_new_workflow)
        btn_grid.Add(new_btn, 0, wx.EXPAND)

        edit_btn = wx.Button(panel, label="&Open / Edit Workflow...")
        edit_btn.Bind(wx.EVT_BUTTON, self._on_edit_workflow)
        btn_grid.Add(edit_btn, 0, wx.EXPAND)

        toggle_btn = wx.Button(panel, label="&Toggle Active")
        toggle_btn.Bind(wx.EVT_BUTTON, self._on_toggle_active)
        btn_grid.Add(toggle_btn, 0, wx.EXPAND)

        dup_btn = wx.Button(panel, label="Du&plicate")
        dup_btn.Bind(wx.EVT_BUTTON, self._on_duplicate_workflow)
        btn_grid.Add(dup_btn, 0, wx.EXPAND)

        del_btn = wx.Button(panel, label="&Delete Workflow")
        del_btn.Bind(wx.EVT_BUTTON, self._on_delete_workflow)
        btn_grid.Add(del_btn, 0, wx.EXPAND)

        save_tpl_btn = wx.Button(panel, label="Save as Template...")
        save_tpl_btn.Bind(wx.EVT_BUTTON, self._on_save_as_template)
        btn_grid.Add(save_tpl_btn, 0, wx.EXPAND)

        import_btn = wx.Button(panel, label="&Import Workflow JSON...")
        import_btn.Bind(wx.EVT_BUTTON, self._on_import_workflow)
        btn_grid.Add(import_btn, 0, wx.EXPAND)

        export_btn = wx.Button(panel, label="E&xport Workflow JSON...")
        export_btn.Bind(wx.EVT_BUTTON, self._on_export_workflow)
        btn_grid.Add(export_btn, 0, wx.EXPAND)

        run_btn = wx.Button(panel, label="Trigger / Test...")
        run_btn.Bind(wx.EVT_BUTTON, self._on_test_workflow)
        btn_grid.Add(run_btn, 0, wx.EXPAND)

        sizer.Add(btn_grid, 0, wx.EXPAND | wx.ALL, 8)
        panel.SetSizer(sizer)
        return panel

    def _refresh_workflows(self):
        try:
            res = self.api.get_workflows()
            self.workflows_data = res.get("data", [])
            self._populate_workflows_list()
            speak(f"Loaded {len(self.workflows_data)} workflow(s) from n8n.")
        except N8nApiError as e:
            self.wf_list.Clear()
            is_running = self.server_mgr.is_port_open()
            if not is_running:
                msg = "Local n8n server is not running. Press 'Start Local n8n Server' (Alt+G) or NVDA+Shift+Alt+S to start."
                self.wf_list.Append(msg)
                speak(msg)
            else:
                self.wf_list.Append(f"n8n API: {str(e)}")
                speak(f"Failed to fetch workflows: {str(e)}")
        except Exception as e:
            self.wf_list.Clear()
            is_running = self.server_mgr.is_port_open()
            if not is_running:
                msg = "Local n8n is stopped. Press Alt+G to start it in the background."
                self.wf_list.Append(msg)
                speak(msg)
            else:
                speak(f"Connection error: {str(e)}")

    def _populate_workflows_list(self):
        query = self.wf_search_ctrl.GetValue().strip().lower()
        self.wf_list.Clear()
        filtered = []
        for wf in self.workflows_data:
            name = wf.get("name", "Untitled")
            if query and query not in name.lower() and query not in wf.get("id", "").lower():
                continue
            filtered.append(wf)

        for wf in filtered:
            status = "[ACTIVE]" if wf.get("active") else "[INACTIVE]"
            node_count = len(wf.get("nodes", []))
            label = f"{status} {wf.get('name')} ({node_count} nodes) - ID: {wf.get('id')}"
            self.wf_list.Append(label, clientData=wf)

        if self.wf_list.GetCount() > 0:
            self.wf_list.SetSelection(0)

    def _get_selected_workflow(self) -> Optional[Dict[str, Any]]:
        sel = self.wf_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a workflow from the list.")
            return None
        wf_data = self.wf_list.GetClientData(sel)
        if not wf_data:
            speak("No workflow selected.")
            return None
        return wf_data

    def _on_new_workflow(self, event):
        builder = WorkflowBuilder(name="New Automation Workflow")
        builder.add_node("n8n-nodes-base.manualTrigger", "When clicking Test workflow")
        dlg = WorkflowEditorDialog(self.dialog, builder, self.api)
        if dlg.ShowModal() == wx.ID_OK:
            self._refresh_workflows()

    def _on_edit_workflow(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        try:
            full_wf = self.api.get_workflow(wf_meta["id"])
            builder = WorkflowBuilder.from_dict(full_wf)
            dlg = WorkflowEditorDialog(self.dialog, builder, self.api)
            if dlg.ShowModal() == wx.ID_OK:
                self._refresh_workflows()
        except N8nApiError as e:
            play_error_sound()
            speak(f"Failed to fetch workflow details: {str(e)}")

    def _on_toggle_active(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        wf_id = wf_meta["id"]
        is_active = wf_meta.get("active", False)
        try:
            if is_active:
                self.api.deactivate_workflow(wf_id)
                speak(f"Deactivated workflow: {wf_meta.get('name')}")
            else:
                self.api.activate_workflow(wf_id)
                speak(f"Activated workflow: {wf_meta.get('name')}")
            play_success_sound()
            self._refresh_workflows()
        except N8nApiError as e:
            play_error_sound()
            speak(f"Error toggling state: {str(e)}")

    def _on_duplicate_workflow(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        try:
            full_wf = self.api.get_workflow(wf_meta["id"])
            full_wf["name"] = f"{full_wf.get('name', 'Workflow')} (Copy)"
            # The n8n GET returns read-only fields (active, versionId, shared,
            # ...) that the create endpoint rejects with HTTP 400, so the
            # payload is rebuilt from scratch.
            payload = {
                "name": full_wf["name"],
                "nodes": full_wf.get("nodes", []),
                "connections": full_wf.get("connections", {}),
                "settings": full_wf.get("settings", {"executionOrder": "v1"}),
            }
            if full_wf.get("tags"):
                payload["tags"] = full_wf["tags"]
            res = self.api.create_workflow(payload)
            play_success_sound()
            speak(f"Duplicated workflow as '{full_wf['name']}'.")
            self._refresh_workflows()
        except N8nApiError as e:
            play_error_sound()
            speak(f"Duplicate error: {str(e)}")

    def _on_delete_workflow(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        if wx.MessageBox(f"Are you sure you want to permanently delete '{wf_meta.get('name')}'?", "Confirm Delete", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
            try:
                self.api.delete_workflow(wf_meta["id"])
                play_success_sound()
                speak(f"Deleted workflow {wf_meta.get('name')}.")
                self._refresh_workflows()
            except N8nApiError as e:
                play_error_sound()
                speak(f"Failed to delete: {str(e)}")

    def _on_save_as_template(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        try:
            full_wf = self.api.get_workflow(wf_meta["id"])
            builder = WorkflowBuilder.from_dict(full_wf)
            dlg = SaveCustomTemplateDialog(self.dialog, builder, self.tpl_mgr)
            dlg.ShowModal()
        except Exception as e:
            speak(f"Error saving template: {str(e)}")

    def _on_import_workflow(self, event):
        with wx.FileDialog(self.dialog, "Import Workflow JSON", wildcard="JSON files (*.json)|*.json", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                path = dlg.GetPath()
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if "nodes" not in data:
                        raise ValueError("Invalid workflow JSON. Missing 'nodes' array.")
                    # An exported workflow carries n8n read-only fields
                    # (active, id, versionId, shared, ...) that the create
                    # endpoint rejects with HTTP 400.
                    payload = {
                        "name": data.get("name", "Imported Workflow"),
                        "nodes": data.get("nodes", []),
                        "connections": data.get("connections", {}),
                        "settings": data.get("settings", {"executionOrder": "v1"}),
                    }
                    if data.get("tags"):
                        payload["tags"] = data["tags"]
                    res = self.api.create_workflow(payload)
                    play_success_sound()
                    speak(f"Imported workflow: {res.get('name')}")
                    self._refresh_workflows()
                except Exception as e:
                    play_error_sound()
                    speak(f"Import failed: {str(e)}")

    def _on_export_workflow(self, event):
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return
        try:
            full_wf = self.api.get_workflow(wf_meta["id"])
            filename = f"{full_wf.get('name', 'workflow').lower().replace(' ', '_')}.json"
            with wx.FileDialog(self.dialog, "Export Workflow JSON", defaultFile=filename, wildcard="JSON files (*.json)|*.json", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
                if dlg.ShowModal() == wx.ID_OK:
                    with open(dlg.GetPath(), "w", encoding="utf-8") as f:
                        json.dump(full_wf, f, indent=2)
                    play_success_sound()
                    speak(f"Exported workflow to {dlg.GetPath()}")
        except Exception as e:
            speak(f"Export failed: {str(e)}")

    def _on_test_workflow(self, event):
        """
        Test a workflow by triggering its webhook.

        n8n's public API has no endpoint to run a workflow on demand
        (POST /api/v1/workflows/{id}/run -> 405 and the internal /rest route
        requires a browser session, not an API key). The webhook is the only
        way to start a workflow from outside, so the add-on fires it and
        reports the result.
        """
        wf_meta = self._get_selected_workflow()
        if not wf_meta:
            return

        wf_id = wf_meta["id"]
        try:
            full_wf = self.api.get_workflow(wf_id)
        except N8nApiError as e:
            play_error_sound()
            speak(f"Could not read the workflow: {str(e)}")
            return

        webhooks = []
        for node in full_wf.get("nodes", []):
            if node.get("type") != "n8n-nodes-base.webhook":
                continue
            params = node.get("parameters", {}) or {}
            path = params.get("path")
            if not path:
                continue
            method = str(params.get("httpMethod", "GET")).upper()
            webhooks.append((node.get("name", "Webhook"), path, method))

        if not webhooks:
            speak(
                "This workflow has no webhook node, so it cannot be triggered "
                "from outside n8n. Add a Webhook Trigger node, or wait for its "
                "schedule trigger."
            )
            return

        base_url = self.api.base_url.rstrip("/")
        name, path, method = webhooks[0]
        url = f"{base_url}/webhook/{path}"
        if method == "POST":
            url = f"{base_url}/webhook/{path}"

        speak(f"Triggering webhook '{name}' at {url}")
        try:
            import urllib.request
            req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
            with urllib.request.urlopen(req, timeout=self.api.timeout) as resp:
                body = resp.read().decode("utf-8", "replace")[:200]
                play_success_sound()
                speak(f"Webhook triggered. n8n answered: {body}")
        except Exception as e:
            play_error_sound()
            speak(f"Could not trigger the webhook: {str(e)}")
            return

        speak("The execution result appears in the Executions Log tab.")

    # ----------------------------------------------------
    # TAB 2: TEMPLATES HUB
    # ----------------------------------------------------
    def _create_templates_tab(self, parent) -> wx.Panel:
        panel = wx.Panel(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)

        info_label = wx.StaticText(panel, label="Browse and load pre-built or custom workflow automation templates:")
        sizer.Add(info_label, 0, wx.ALL, 8)

        open_hub_btn = wx.Button(panel, label="&Open Full Template Hub Browser...")
        open_hub_btn.Bind(wx.EVT_BUTTON, lambda e: TemplateBrowserDialog(self.dialog, self.tpl_mgr, self.api).ShowModal())
        sizer.Add(open_hub_btn, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        quick_label = wx.StaticText(panel, label="&Quick Automation Templates:")
        sizer.Add(quick_label, 0, wx.LEFT | wx.RIGHT, 8)

        self.quick_tpl_list = wx.ListBox(panel, style=wx.LB_SINGLE)
        sizer.Add(self.quick_tpl_list, 1, wx.EXPAND | wx.ALL, 8)

        quick_use_btn = wx.Button(panel, label="&Create Workflow from Selected Template")
        quick_use_btn.Bind(wx.EVT_BUTTON, self._on_quick_use_template)
        sizer.Add(quick_use_btn, 0, wx.ALL, 8)

        self._populate_quick_templates()
        panel.SetSizer(sizer)
        return panel

    def _populate_quick_templates(self):
        self.quick_tpl_list.Clear()
        all_tpls = self.tpl_mgr.list_all_templates()
        for t in all_tpls:
            badge = "[CUSTOM]" if t.get("is_custom") else "[BUILT-IN]"
            self.quick_tpl_list.Append(f"{badge} {t['name']} - {t.get('description', '')[:70]}...", clientData=t["id"])
        if self.quick_tpl_list.GetCount() > 0:
            self.quick_tpl_list.SetSelection(0)

    def _on_quick_use_template(self, event):
        sel = self.quick_tpl_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a template.")
            return
        tpl_id = self.quick_tpl_list.GetClientData(sel)
        wf_builder = self.tpl_mgr.instantiate_template(tpl_id)
        if wf_builder:
            dlg = WorkflowEditorDialog(self.dialog, wf_builder, self.api)
            if dlg.ShowModal() == wx.ID_OK:
                self._refresh_workflows()

    # ----------------------------------------------------
    # TAB 3: EXECUTIONS & LOGS
    # ----------------------------------------------------
    def _create_executions_tab(self, parent) -> wx.Panel:
        panel = wx.Panel(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)

        top_sizer = wx.BoxSizer(wx.HORIZONTAL)
        status_label = wx.StaticText(panel, label="&Filter Status:")
        self.exec_filter_choice = wx.Choice(panel, choices=["All", "success", "error", "waiting"])
        self.exec_filter_choice.SetSelection(0)
        self.exec_filter_choice.Bind(wx.EVT_CHOICE, lambda e: self._refresh_executions())
        top_sizer.Add(status_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        top_sizer.Add(self.exec_filter_choice, 0, wx.RIGHT, 12)

        ref_btn = wx.Button(panel, label="&Refresh Executions (F5)")
        ref_btn.Bind(wx.EVT_BUTTON, lambda e: self._refresh_executions())
        top_sizer.Add(ref_btn, 0)
        sizer.Add(top_sizer, 0, wx.EXPAND | wx.ALL, 8)

        exec_label = wx.StaticText(panel, label="&Execution History:")
        sizer.Add(exec_label, 0, wx.LEFT | wx.RIGHT, 8)

        self.exec_list = wx.ListBox(panel, style=wx.LB_SINGLE)
        sizer.Add(self.exec_list, 1, wx.EXPAND | wx.ALL, 8)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        view_btn = wx.Button(panel, label="&View Execution Details & Node Output...")
        view_btn.Bind(wx.EVT_BUTTON, self._on_view_execution)
        btn_sizer.Add(view_btn, 0, wx.RIGHT, 8)

        why_btn = wx.Button(panel, label="&Why did it fail?")
        why_btn.Bind(wx.EVT_BUTTON, self._on_speak_execution_error)
        btn_sizer.Add(why_btn, 0, wx.RIGHT, 8)

        del_btn = wx.Button(panel, label="&Delete Execution Record")
        del_btn.Bind(wx.EVT_BUTTON, self._on_delete_execution)
        btn_sizer.Add(del_btn, 0)

        sizer.Add(btn_sizer, 0, wx.ALL, 8)
        panel.SetSizer(sizer)
        return panel

    def _refresh_executions(self):
        status_sel = self.exec_filter_choice.GetStringSelection()
        status_filter = None if status_sel == "All" else status_sel
        try:
            # includeData lets the list carry the failure reason, so a failed
            # run says why it failed without opening it first.
            res = self.api.get_executions(status=status_filter)
            self.executions_data = res.get("data", [])
            self.exec_list.Clear()
            errors = 0
            for ex in self.executions_data:
                # n8n reports the outcome in the "status" field ("success",
                # "error", "waiting", "running", "canceled"). The old logic
                # mixed "finished" with "stoppedAt", which is also set on
                # successful runs, so the status field is read directly.
                st = (ex.get("status") or "UNKNOWN").upper()
                wf_id = ex.get("workflowId", "N/A")
                started = ex.get("startedAt", "N/A")
                label = f"#{ex.get('id')} [{st}] - Started: {started} - Workflow: {wf_id}"
                self.exec_list.Append(label, clientData=ex)
                if st == "ERROR":
                    errors += 1

            if self.exec_list.GetCount() > 0:
                self.exec_list.SetSelection(0)
            speak(f"Loaded {len(self.executions_data)} execution record(s).")
            if errors:
                speak(f"{errors} of them failed. Select one and press V to hear the reason.")
        except Exception as e:
            speak(f"Error fetching executions: {str(e)}")

    def _on_view_execution(self, event):
        sel = self.exec_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select an execution from the list.")
            return
        ex_meta = self.exec_list.GetClientData(sel)
        try:
            full_ex = self.api.get_execution(ex_meta["id"], include_data=True)
            dlg = ExecutionViewerDialog(self.dialog, full_ex)
            dlg.ShowModal()
        except Exception as e:
            play_error_sound()
            speak(f"Failed to load execution details: {str(e)}")

    def _on_speak_execution_error(self, event):
        """
        Read out why a failed execution failed, without opening the window.

        This is the shortcut for someone who does not want to walk through
        the dialog just to learn that "the Telegram token is invalid".
        """
        sel = self.exec_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select an execution from the list.")
            return
        ex_meta = self.exec_list.GetClientData(sel)
        try:
            full_ex = self.api.get_execution(ex_meta["id"], include_data=True)
            failed = find_failed_nodes(full_ex)
            if failed:
                speak(describe_failure(full_ex))
                for entry in failed:
                    speak(f"Node {entry['node']}: {entry['message']}")
            else:
                summary = summarize_execution(full_ex)
                speak(summary.get("headline", "No failure found in this execution."))
        except Exception as e:
            speak(f"Could not read the execution: {str(e)}")

    def _on_delete_execution(self, event):
        sel = self.exec_list.GetSelection()
        if sel == wx.NOT_FOUND:
            return
        ex_meta = self.exec_list.GetClientData(sel)
        if wx.MessageBox(f"Delete execution #{ex_meta.get('id')}?", "Confirm Delete", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
            try:
                self.api.delete_execution(ex_meta["id"])
                play_success_sound()
                speak("Execution deleted.")
                self._refresh_executions()
            except Exception as e:
                speak(f"Delete failed: {str(e)}")

    # ----------------------------------------------------
    # TAB 4: API SERVICES & CREDENTIALS
    # ----------------------------------------------------
    def _create_credentials_tab(self, parent) -> wx.Panel:
        panel = wx.Panel(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)

        info_label = wx.StaticText(panel, label="Configure API keys and credentials for n8n and third-party integrations:")
        sizer.Add(info_label, 0, wx.ALL, 8)

        self.services_list = wx.ListBox(panel, style=wx.LB_SINGLE)
        sizer.Add(self.services_list, 1, wx.EXPAND | wx.ALL, 8)

        btn_grid = wx.GridSizer(rows=2, cols=3, vgap=6, hgap=6)

        cfg_btn = wx.Button(panel, label="Configure / Edit &Key...")
        cfg_btn.Bind(wx.EVT_BUTTON, self._on_configure_service)
        btn_grid.Add(cfg_btn, 0, wx.EXPAND)

        test_btn = wx.Button(panel, label="&Test n8n Connection")
        test_btn.Bind(wx.EVT_BUTTON, self._on_test_n8n_connection)
        btn_grid.Add(test_btn, 0, wx.EXPAND)

        clear_btn = wx.Button(panel, label="Clear &Stored Key")
        clear_btn.Bind(wx.EVT_BUTTON, self._on_clear_service_key)
        btn_grid.Add(clear_btn, 0, wx.EXPAND)

        export_cfg_btn = wx.Button(panel, label="&Export Config...")
        export_cfg_btn.Bind(wx.EVT_BUTTON, self._on_export_credentials)
        btn_grid.Add(export_cfg_btn, 0, wx.EXPAND)

        import_cfg_btn = wx.Button(panel, label="&Import Config...")
        import_cfg_btn.Bind(wx.EVT_BUTTON, self._on_import_credentials)
        btn_grid.Add(import_cfg_btn, 0, wx.EXPAND)

        sizer.Add(btn_grid, 0, wx.EXPAND | wx.ALL, 8)
        self._refresh_services_list()
        panel.SetSizer(sizer)
        return panel

    def _refresh_services_list(self):
        self.services_list.Clear()
        services = self.cred_hub.list_all_services()
        self.active_services_cache = services
        for s in services:
            badge = "[CONFIGURED]" if s.get("is_configured") else "[NOT CONFIGURED]"
            label = f"{badge} {s['name']} ({s.get('category', 'Service')})"
            self.services_list.Append(label, clientData=s)
        if self.services_list.GetCount() > 0:
            self.services_list.SetSelection(0)

    def _on_configure_service(self, event):
        sel = self.services_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a service.")
            return
        service_profile = self.services_list.GetClientData(sel)
        dlg = ServiceConfigDialog(self.dialog, service_profile, self.cred_hub)
        if dlg.ShowModal() == wx.ID_OK:
            self._refresh_services_list()
            self.api.set_credentials(self.cred_hub.get_n8n_url(), self.cred_hub.get_n8n_api_key())

    def _on_test_n8n_connection(self, event):
        self.api.set_credentials(self.cred_hub.get_n8n_url(), self.cred_hub.get_n8n_api_key())
        success, msg = self.api.test_connection()
        if success:
            play_success_sound()
            speak(msg)
            wx.MessageBox(msg, "n8n Connection Test", wx.OK | wx.ICON_INFORMATION)
        else:
            play_error_sound()
            speak(f"Test failed: {msg}")
            wx.MessageBox(f"Connection test failed:\n\n{msg}", "n8n Connection Failed", wx.OK | wx.ICON_ERROR)

    def _on_clear_service_key(self, event):
        sel = self.services_list.GetSelection()
        if sel == wx.NOT_FOUND:
            return
        profile = self.services_list.GetClientData(sel)
        if wx.MessageBox(f"Clear stored credentials for {profile['name']}?", "Confirm Clear", wx.YES_NO) == wx.YES:
            self.cred_hub.delete_service_credential(profile["id"])
            self._refresh_services_list()
            play_success_sound()
            speak(f"Cleared credentials for {profile['name']}.")

    def _on_export_credentials(self, event):
        with wx.FileDialog(self.dialog, "Export Credentials JSON", wildcard="JSON files (*.json)|*.json", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.cred_hub.export_config(dlg.GetPath())
                play_success_sound()
                speak("Credentials exported successfully.")

    def _on_import_credentials(self, event):
        with wx.FileDialog(self.dialog, "Import Credentials JSON", wildcard="JSON files (*.json)|*.json", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.cred_hub.import_config(dlg.GetPath())
                self._refresh_services_list()
                self.api.set_credentials(self.cred_hub.get_n8n_url(), self.cred_hub.get_n8n_api_key())
                play_success_sound()
                speak("Credentials imported successfully.")

    # ----------------------------------------------------
    # TAB 5: LOCAL SERVER CONTROLLER
    # ----------------------------------------------------
    def _create_server_tab(self, parent) -> wx.Panel:
        panel = wx.Panel(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)

        self.server_status_text = wx.StaticText(panel, label="Checking local n8n server status...")
        sizer.Add(self.server_status_text, 0, wx.ALL, 10)

        ctrl_sizer = wx.BoxSizer(wx.HORIZONTAL)

        self.start_srv_btn = wx.Button(panel, label="&Start Local n8n Server")
        self.start_srv_btn.Bind(wx.EVT_BUTTON, self._on_start_server)
        ctrl_sizer.Add(self.start_srv_btn, 0, wx.RIGHT, 8)

        self.stop_srv_btn = wx.Button(panel, label="St&op Local Server")
        self.stop_srv_btn.Bind(wx.EVT_BUTTON, self._on_stop_server)
        ctrl_sizer.Add(self.stop_srv_btn, 0, wx.RIGHT, 8)

        ref_srv_btn = wx.Button(panel, label="Ch&eck Status")
        ref_srv_btn.Bind(wx.EVT_BUTTON, lambda e: self._refresh_server_status())
        ctrl_sizer.Add(ref_srv_btn, 0)

        sizer.Add(ctrl_sizer, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        log_box = wx.StaticBox(panel, label="Local n8n Process Logs")
        log_sizer = wx.StaticBoxSizer(log_box, wx.VERTICAL)

        # The controls of a StaticBox must be children of the box, not of
        # the panel: wx refuses a window that belongs to two sizers.
        self.server_log_ctrl = wx.TextCtrl(
            log_box,
            style=wx.TE_MULTILINE | wx.TE_READONLY
        )
        log_sizer.Add(self.server_log_ctrl, 1, wx.EXPAND | wx.BOTTOM, 6)

        copy_log_btn = wx.Button(log_box, label="&Copy Server Logs to Clipboard")
        copy_log_btn.Bind(wx.EVT_BUTTON, self._on_copy_server_logs)
        log_sizer.Add(copy_log_btn, 0)

        sizer.Add(log_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        panel.SetSizer(sizer)
        return panel

    def _refresh_server_status(self):
        is_running, msg = self.server_mgr.get_status()
        self.server_status_text.SetLabel(f"Server Status: {msg}")
        self.server_log_ctrl.SetValue(self.server_mgr.get_recent_logs())

    def _on_start_server(self, event):
        def _after_ready():
            wx.CallAfter(self._refresh_workflows)
            wx.CallAfter(self._refresh_server_status)

        self.server_mgr.start_server(on_ready=_after_ready)
        self._refresh_server_status()

    def _on_stop_server(self, event):
        self.server_mgr.stop_server()
        self._refresh_server_status()

    def _on_copy_server_logs(self, event):
        logs = self.server_log_ctrl.GetValue()
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(logs))
            wx.TheClipboard.Close()
            play_success_sound()
            speak("Server logs copied to clipboard.")

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        self.dialog.Destroy()
        return res
