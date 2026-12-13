# -*- coding: utf-8 -*-
"""
Accessible Execution Viewer and Log Inspector for n8n.
Displays execution runs, node execution states, input/output JSON payloads,
and error messages in an accessible format for screen readers.
"""

import json
try:
    import wx
except ImportError:
    wx = None

from typing import Dict, Any

try:
    from ..speech_helper import speak, play_success_sound
    from ..execution_errors import (
        describe_failure,
        error_stack,
        find_failed_nodes,
        summarize_execution,
    )
except (ImportError, ValueError):
    from speech_helper import speak, play_success_sound
    from execution_errors import (
        describe_failure,
        error_stack,
        find_failed_nodes,
        summarize_execution,
    )


class ExecutionViewerDialog:
    """Dialog to inspect full details of an n8n execution."""

    def __init__(self, parent, execution_data: Dict[str, Any]):
        if not wx:
            return
        self.execution = execution_data
        self.dialog = wx.Dialog(
            parent,
            title=f"Execution Details: #{self.execution.get('id', 'Unknown')}",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.dialog.SetMinSize((650, 500))
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Meta summary
        exec_id = self.execution.get("id", "N/A")
        status = "Finished (Success)" if self.execution.get("finished") and not self.execution.get("stoppedAt") is None else "Status: In progress or with errors"
        if self.execution.get("status"):
            status = self.execution.get("status").capitalize()

        mode = self.execution.get("mode", "manual")
        started = self.execution.get("startedAt", "N/A")
        stopped = self.execution.get("stoppedAt", "N/A")

        summary_text = (
            f"Execution ID: {exec_id} | Status: {status} | Mode: {mode}\n"
            f"Started: {started} | Finished: {stopped}"
        )
        summary_ctrl = wx.StaticText(self.dialog, label=summary_text)
        main_sizer.Add(summary_ctrl, 0, wx.ALL, 10)

        # The failure reason, in plain words. "ERROR" alone is a dead end
        # for someone who cannot see the screen.
        self.summary = summarize_execution(self.execution)
        self.failed = find_failed_nodes(self.execution)

        if self.failed or self.summary.get("error_message"):
            lines = []
            for entry in self.failed:
                where = ""
                if entry.get("previous_node"):
                    where = f" (after '{entry['previous_node']}')"
                lines.append(f"Node '{entry['node']}'{where}: {entry['message']}")
            if not lines and self.summary.get("error_message"):
                lines.append(self.summary["error_message"])

            # A StaticBox belongs to its StaticBoxSizer, so the box sizer
            # itself goes into the main sizer - the box must never be added
            # to a second one, wx refuses that.
            self.error_box = wx.StaticBox(self.dialog, label="What went wrong")
            self.error_sizer = wx.StaticBoxSizer(self.error_box, wx.VERTICAL)

            self.error_text = wx.StaticText(
                self.error_box, label="\n".join(lines)
            )
            self.error_text.Wrap(600)
            self.error_sizer.Add(self.error_text, 0, wx.ALL, 8)

            self.copy_error_btn = wx.Button(
                self.error_box, label="Copy &Error Details"
            )
            self.copy_error_btn.Bind(wx.EVT_BUTTON, self._on_copy_error)
            self.error_sizer.Add(self.copy_error_btn, 0, wx.LEFT | wx.BOTTOM, 8)

            main_sizer.Add(self.error_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        # Splitter or horizontal layout for Nodes list and Node Output Data
        content_sizer = wx.BoxSizer(wx.HORIZONTAL)

        # Left: Nodes list
        left_box = wx.StaticBox(self.dialog, label="Executed Nodes")
        left_sizer = wx.StaticBoxSizer(left_box, wx.VERTICAL)

        # The controls of a StaticBox must be children of the box, not of
        # the dialog: wx refuses a window that belongs to two sizers.
        nodes_label = wx.StaticText(left_box, label="&Select Node to view output:")
        left_sizer.Add(nodes_label, 0, wx.BOTTOM, 4)

        self.nodes_list = wx.ListBox(left_box, style=wx.LB_SINGLE)
        self.nodes_list.Bind(wx.EVT_LISTBOX, self._on_node_selected)
        left_sizer.Add(self.nodes_list, 1, wx.EXPAND)
        content_sizer.Add(left_sizer, 1, wx.EXPAND | wx.RIGHT, 8)

        # Right: Node details & JSON output
        right_box = wx.StaticBox(self.dialog, label="Node Output & Data")
        right_sizer = wx.StaticBoxSizer(right_box, wx.VERTICAL)

        out_label = wx.StaticText(right_box, label="&Output JSON / Logs:")
        right_sizer.Add(out_label, 0, wx.BOTTOM, 4)

        self.output_text = wx.TextCtrl(
            right_box,
            style=wx.TE_MULTILINE | wx.TE_READONLY
        )
        right_sizer.Add(self.output_text, 1, wx.EXPAND | wx.BOTTOM, 6)

        # Action buttons for right pane
        btn_pane_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.copy_btn = wx.Button(right_box, label="Copy Output &JSON")
        self.copy_btn.Bind(wx.EVT_BUTTON, self._on_copy_output)
        btn_pane_sizer.Add(self.copy_btn, 0, wx.RIGHT, 6)

        self.copy_all_btn = wx.Button(right_box, label="Copy &Full Execution JSON")
        self.copy_all_btn.Bind(wx.EVT_BUTTON, self._on_copy_all)
        btn_pane_sizer.Add(self.copy_all_btn, 0)

        right_sizer.Add(btn_pane_sizer, 0, wx.EXPAND)
        content_sizer.Add(right_sizer, 2, wx.EXPAND)

        main_sizer.Add(content_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # Bottom Close button
        close_btn = wx.Button(self.dialog, wx.ID_CLOSE, label="&Close")
        close_btn.Bind(wx.EVT_BUTTON, lambda evt: self.dialog.EndModal(wx.ID_OK))
        main_sizer.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)

        self._populate_nodes()
        self.dialog.SetSizer(main_sizer)
        self.nodes_list.SetFocus()

        # Speak what happened, not just that something happened.
        if self.failed:
            speak(describe_failure(self.execution))
        else:
            speak(self.summary.get("headline", ""))

    def _populate_nodes(self):
        self.run_data = self.execution.get("data", {}).get("resultData", {}).get("runData", {})
        if not self.run_data:
            self.nodes_list.Append("No detailed node run data in this execution.")
            self.output_text.SetValue(json.dumps(self.execution, indent=2))
            return

        for node_name, runs in self.run_data.items():
            run_count = len(runs)
            first_run = runs[0] if runs else {}
            has_error = "error" in first_run
            status_text = "ERROR" if has_error else "SUCCESS"
            label = f"{node_name} [{status_text}] ({run_count} run{'s' if run_count > 1 else ''})"
            self.nodes_list.Append(label, clientData=node_name)

        if self.nodes_list.GetCount() > 0:
            self.nodes_list.SetSelection(0)
            self._display_selected_node()

    def _on_node_selected(self, event):
        self._display_selected_node()

    def _display_selected_node(self):
        sel = self.nodes_list.GetSelection()
        if sel == wx.NOT_FOUND:
            return
        node_name = self.nodes_list.GetClientData(sel)
        if not node_name or node_name not in self.run_data:
            return

        node_runs = self.run_data[node_name]
        formatted = json.dumps(node_runs, indent=2)
        self.output_text.SetValue(formatted)
        # The failure was already announced when the dialog opened; do not
        # repeat it every time the selection changes.
        speak(f"Viewing output data for node {node_name}")

    def _on_copy_error(self, event):
        """Copy the error message and the raw stack trace."""
        result_data = (self.execution.get("data") or {}).get("resultData") or {}
        details = []
        for entry in self.failed:
            details.append(f"Node '{entry['node']}': {entry['message']}")
        if not details and self.summary.get("error_message"):
            details.append(self.summary["error_message"])

        top_level = result_data.get("error")
        stack = error_stack(top_level)
        if stack:
            details.append("")
            details.append("Stack trace:")
            details.append(stack)

        txt = "\n".join(details)
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(txt))
            wx.TheClipboard.Close()
            play_success_sound()
            speak("Error details copied to clipboard.")

    def _on_copy_output(self, event):
        txt = self.output_text.GetValue()
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(txt))
            wx.TheClipboard.Close()
            play_success_sound()
            speak("Node output JSON copied to clipboard.")

    def _on_copy_all(self, event):
        all_json = json.dumps(self.execution, indent=2)
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(all_json))
            wx.TheClipboard.Close()
            play_success_sound()
            speak("Full execution JSON copied to clipboard.")

    def ShowModal(self):
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        self.dialog.Destroy()
        return res
