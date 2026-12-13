#!/usr/bin/env python3
"""Render the execution viewer with a real failed n8n execution."""
import os
import sys

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

import wx
from execution_viewer_dialog import ExecutionViewerDialog

FAILED = {
    "id": "123",
    "status": "error",
    "finished": True,
    "mode": "webhook",
    "startedAt": "2026-12-13T09:00:00.000-05:00",
    "stoppedAt": "2026-12-13T09:00:01.000-05:00",
    "data": {"resultData": {
        "runData": {
            "Receber nota": [{"executionStatus": "success", "source": [],
                              "data": {"main": [[{"json": {"texto": "oi"}}]]}}],
            "Preparar nota": [{
                "executionStatus": "error",
                "source": [{"previousNode": "Receber nota", "previousNodeOutput": 0}],
                "error": {"name": "WrappedExecutionError",
                          "message": "Texto vazio [line 3]",
                          "lineNumber": 3,
                          "stack": "WrappedExecutionError: Texto vazio [line 3]"},
            }],
        },
        "error": {"name": "WrappedExecutionError", "message": "Texto vazio [line 3]"},
    }},
}

SUCCESS = {
    "id": "131", "status": "success", "finished": True, "mode": "trigger",
    "startedAt": "2026-12-13T09:08:35.000-05:00",
    "stoppedAt": "2026-12-13T09:08:36.000-05:00",
    "data": {"resultData": {"runData": {
        "cada": [{"executionStatus": "success", "source": [],
                  "data": {"main": [[{"json": {"timestamp": "2026-12-13T09:08:35"}}]]}}],
        "enviamsg": [{"executionStatus": "success", "source": [],
                      "data": {"main": [[{"json": {"ok": True, "result": {"message_id": 3323}}}]]}}],
    }}},
}

OUT = os.path.join(HERE, "..", "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)

app = wx.App()
frame = wx.Frame(None)

for name, execution in (("05-execucao-com-erro", FAILED), ("06-execucao-sucesso", SUCCESS)):
    dlg = ExecutionViewerDialog(frame, execution)
    dlg.dialog.SetSize((700, 520))
    dlg.dialog.Show()
    dlg.dialog.Layout()
    dlg.dialog.Refresh()
    dlg.dialog.Update()
    app.ProcessPendingEvents()
    wx.Yield()
    size = dlg.dialog.GetSize()
    bitmap = wx.Bitmap(size)
    mdc = wx.MemoryDC(bitmap)
    mdc.Blit(0, 0, size.GetWidth(), size.GetHeight(),
             wx.ClientDC(dlg.dialog), 0, 0)
    del mdc
    path = os.path.abspath(os.path.join(OUT, name + ".png"))
    bitmap.SaveFile(path, wx.BITMAP_TYPE_PNG)
    print("gerado:", path)
    dlg.dialog.Destroy()

frame.Destroy()
app.Destroy()
