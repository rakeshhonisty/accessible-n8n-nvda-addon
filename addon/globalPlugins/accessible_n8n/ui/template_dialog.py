# -*- coding: utf-8 -*-
"""
Accessible Workflow Template Hub and Custom Template Creator Dialog.
Allows browsing built-in automation templates, saving new custom templates,
and importing/exporting reusable workflow templates.
"""

try:
    import wx
except ImportError:
    wx = None

from typing import Optional

try:
    from ..template_manager import TemplateManager
    from ..workflow_builder import WorkflowBuilder
    from ..api_client import N8nApiClient
    from ..speech_helper import speak, play_success_sound, play_error_sound
    from .workflow_editor_dialog import WorkflowEditorDialog
except (ImportError, ValueError):
    from template_manager import TemplateManager
    from workflow_builder import WorkflowBuilder
    from api_client import N8nApiClient
    from speech_helper import speak, play_success_sound, play_error_sound
    from workflow_editor_dialog import WorkflowEditorDialog


class SaveCustomTemplateDialog:
    """Dialog to save an existing workflow as a new reusable template."""

    def __init__(self, parent, workflow_builder: WorkflowBuilder, template_manager: TemplateManager):
        if not wx:
            return
        self.builder = workflow_builder
        self.tpl_mgr = template_manager
        self.dialog = wx.Dialog(
            parent,
            title="Save Workflow as Custom Template",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Template Name
        n_sizer = wx.BoxSizer(wx.VERTICAL)
        n_label = wx.StaticText(self.dialog, label="&Template Name:")
        self.name_ctrl = wx.TextCtrl(self.dialog, value=f"{self.builder.name} Template")
        n_sizer.Add(n_label, 0, wx.BOTTOM, 2)
        n_sizer.Add(self.name_ctrl, 0, wx.EXPAND | wx.BOTTOM, 6)
        main_sizer.Add(n_sizer, 0, wx.EXPAND | wx.ALL, 8)

        # Category
        c_sizer = wx.BoxSizer(wx.VERTICAL)
        c_label = wx.StaticText(self.dialog, label="&Category:")
        self.cat_ctrl = wx.TextCtrl(self.dialog, value="Custom Automation")
        c_sizer.Add(c_label, 0, wx.BOTTOM, 2)
        c_sizer.Add(self.cat_ctrl, 0, wx.EXPAND | wx.BOTTOM, 6)
        main_sizer.Add(c_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Description
        d_sizer = wx.BoxSizer(wx.VERTICAL)
        d_label = wx.StaticText(self.dialog, label="&Description (What this workflow automates):")
        self.desc_ctrl = wx.TextCtrl(self.dialog, style=wx.TE_MULTILINE, size=(-1, 80))
        self.desc_ctrl.SetValue(f"Automated workflow containing {len(self.builder.nodes)} nodes: " + ", ".join(n.name for n in self.builder.nodes[:4]))
        d_sizer.Add(d_label, 0, wx.BOTTOM, 2)
        d_sizer.Add(self.desc_ctrl, 1, wx.EXPAND | wx.BOTTOM, 6)
        main_sizer.Add(d_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Buttons
        btn_sizer = self.dialog.CreateButtonSizer(wx.OK | wx.CANCEL)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((480, 360))

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        if res == wx.ID_OK:
            name = self.name_ctrl.GetValue().strip() or "Custom Workflow Template"
            cat = self.cat_ctrl.GetValue().strip() or "Custom"
            desc = self.desc_ctrl.GetValue().strip()
            self.tpl_mgr.create_custom_template_from_workflow(
                workflow_builder=self.builder,
                template_name=name,
                category=cat,
                description=desc
            )
            play_success_sound()
            speak(f"Saved custom template: {name}")
        self.dialog.Destroy()
        return res


class TemplateBrowserDialog:
    """Accessible Dialog for browsing and instantiating automation templates."""

    def __init__(self, parent, template_manager: TemplateManager, api_client: N8nApiClient):
        if not wx:
            return
        self.parent = parent
        self.tpl_mgr = template_manager
        self.api = api_client
        self.current_templates = []

        self.dialog = wx.Dialog(
            parent,
            title="Workflow Automation Template Hub",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.dialog.SetMinSize((720, 500))
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Search and Category Filter
        filter_sizer = wx.BoxSizer(wx.HORIZONTAL)
        search_label = wx.StaticText(self.dialog, label="&Search Templates:")
        self.search_ctrl = wx.TextCtrl(self.dialog)
        self.search_ctrl.Bind(wx.EVT_TEXT, self._on_filter_changed)
        filter_sizer.Add(search_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        filter_sizer.Add(self.search_ctrl, 1, wx.EXPAND | wx.RIGHT, 12)

        cat_label = wx.StaticText(self.dialog, label="&Category:")
        self.cat_choice = wx.Choice(self.dialog, choices=["All Categories", "Scheduled Sync & Polling", "Webhooks & APIs", "AI & Machine Learning", "Reliability & DevOps", "Logic & Routing", "ETL & Data Transformation", "Custom"])
        self.cat_choice.SetSelection(0)
        self.cat_choice.Bind(wx.EVT_CHOICE, self._on_filter_changed)
        filter_sizer.Add(cat_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        filter_sizer.Add(self.cat_choice, 0)

        main_sizer.Add(filter_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Center split: Template list and Template Details
        center_sizer = wx.BoxSizer(wx.HORIZONTAL)

        # Left: List
        left_box = wx.StaticBox(self.dialog, label="Templates")
        left_sizer = wx.StaticBoxSizer(left_box, wx.VERTICAL)
        t_label = wx.StaticText(self.dialog, label="&Select Template:")
        left_sizer.Add(t_label, 0, wx.BOTTOM, 4)

        self.templates_list = wx.ListBox(self.dialog, style=wx.LB_SINGLE)
        self.templates_list.Bind(wx.EVT_LISTBOX, self._on_template_selected)
        left_sizer.Add(self.templates_list, 1, wx.EXPAND | wx.BOTTOM, 6)

        # Action buttons on left pane
        btn_grid = wx.GridSizer(rows=2, cols=2, vgap=4, hgap=4)

        self.use_btn = wx.Button(self.dialog, label="&Use / Open Workflow...")
        self.use_btn.Bind(wx.EVT_BUTTON, self._on_use_template)
        btn_grid.Add(self.use_btn, 0, wx.EXPAND)

        self.import_btn = wx.Button(self.dialog, label="&Import Template JSON...")
        self.import_btn.Bind(wx.EVT_BUTTON, self._on_import_template)
        btn_grid.Add(self.import_btn, 0, wx.EXPAND)

        self.export_btn = wx.Button(self.dialog, label="&Export Template JSON...")
        self.export_btn.Bind(wx.EVT_BUTTON, self._on_export_template)
        btn_grid.Add(self.export_btn, 0, wx.EXPAND)

        self.del_tpl_btn = wx.Button(self.dialog, label="&Delete Custom Template")
        self.del_tpl_btn.Bind(wx.EVT_BUTTON, self._on_delete_custom)
        btn_grid.Add(self.del_tpl_btn, 0, wx.EXPAND)

        left_sizer.Add(btn_grid, 0, wx.EXPAND)
        center_sizer.Add(left_sizer, 1, wx.EXPAND | wx.RIGHT, 8)

        # Right: Details
        right_box = wx.StaticBox(self.dialog, label="Template Details & Flow")
        right_sizer = wx.StaticBoxSizer(right_box, wx.VERTICAL)
        self.details_text = wx.TextCtrl(
            self.dialog,
            style=wx.TE_MULTILINE | wx.TE_READONLY
        )
        right_sizer.Add(self.details_text, 1, wx.EXPAND)
        center_sizer.Add(right_sizer, 1, wx.EXPAND)

        main_sizer.Add(center_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # Bottom Close button
        close_btn = wx.Button(self.dialog, wx.ID_CLOSE, label="&Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda evt: self.dialog.EndModal(wx.ID_OK))
        main_sizer.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)

        self._refresh_templates()
        self.dialog.SetSizer(main_sizer)
        self.templates_list.SetFocus()

    def _on_filter_changed(self, event):
        self._refresh_templates()

    def _refresh_templates(self):
        cat_sel = self.cat_choice.GetStringSelection()
        cat_filter = None if cat_sel == "All Categories" else cat_sel
        search_q = self.search_ctrl.GetValue().strip()

        self.current_templates = self.tpl_mgr.list_all_templates(
            category_filter=cat_filter,
            search_query=search_q
        )
        self.templates_list.Clear()
        for t in self.current_templates:
            badge = "[CUSTOM]" if t.get("is_custom") else "[BUILT-IN]"
            label = f"{badge} {t['name']} ({t.get('category', 'General')})"
            self.templates_list.Append(label, clientData=t["id"])

        if self.templates_list.GetCount() > 0:
            self.templates_list.SetSelection(0)
            self._update_template_details()
        else:
            self.details_text.SetValue("No templates matching current search filter.")

    def _on_template_selected(self, event):
        self._update_template_details()

    def _update_template_details(self):
        sel = self.templates_list.GetSelection()
        if sel == wx.NOT_FOUND or sel >= len(self.current_templates):
            return
        t = self.current_templates[sel]
        wf = WorkflowBuilder.from_dict(t.get("workflow", {}))
        summary = wf.get_readable_summary()

        lines = [
            f"Template: {t.get('name')}",
            f"Category: {t.get('category')}",
            f"Type: {'Custom User Template' if t.get('is_custom') else 'Official Built-in Template'}",
            f"Tags: {', '.join(t.get('tags', []))}",
            "",
            f"Description: {t.get('description', '')}",
            "",
            "--- WORKFLOW STRUCTURE ---",
            summary
        ]
        self.details_text.SetValue("\n".join(lines))

    def _on_use_template(self, event):
        sel = self.templates_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a template first.")
            return
        tpl_id = self.templates_list.GetClientData(sel)
        wf_builder = self.tpl_mgr.instantiate_template(tpl_id)
        if not wf_builder:
            speak("Failed to instantiate workflow from template.")
            return

        play_success_sound()
        speak(f"Loaded template {wf_builder.name}. Opening accessible workflow editor.")
        editor_dlg = WorkflowEditorDialog(self.dialog, wf_builder, self.api)
        editor_dlg.ShowModal()

    def _on_import_template(self, event):
        with wx.FileDialog(self.dialog, "Import Template JSON File", wildcard="JSON files (*.json)|*.json", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                path = dlg.GetPath()
                try:
                    imported = self.tpl_mgr.import_template_from_file(path)
                    self._refresh_templates()
                    play_success_sound()
                    speak(f"Successfully imported template: {imported.get('name')}")
                except Exception as e:
                    play_error_sound()
                    speak(f"Import error: {str(e)}")

    def _on_export_template(self, event):
        sel = self.templates_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a template to export.")
            return
        tpl_id = self.templates_list.GetClientData(sel)
        tpl = self.tpl_mgr.get_template(tpl_id)
        if not tpl:
            return

        with wx.FileDialog(self.dialog, "Export Template JSON File", defaultFile=f"{tpl['name'].lower().replace(' ', '_')}.json", wildcard="JSON files (*.json)|*.json", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                path = dlg.GetPath()
                self.tpl_mgr.export_template_to_file(tpl_id, path)
                play_success_sound()
                speak(f"Exported template to {path}.")

    def _on_delete_custom(self, event):
        sel = self.templates_list.GetSelection()
        if sel == wx.NOT_FOUND:
            speak("Please select a template.")
            return
        tpl_id = self.templates_list.GetClientData(sel)
        tpl = self.tpl_mgr.get_template(tpl_id)
        if not tpl or not tpl.get("is_custom"):
            play_error_sound()
            speak("Cannot delete built-in official templates. Only custom user templates can be deleted.")
            return

        if wx.MessageBox(f"Delete custom template '{tpl['name']}'?", "Confirm Delete", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
            self.tpl_mgr.delete_custom_template(tpl_id)
            self._refresh_templates()
            play_success_sound()
            speak("Custom template deleted.")

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        self.dialog.Destroy()
        return res
