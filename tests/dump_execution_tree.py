#!/usr/bin/env python3
"""
Dump the accessible tree of the execution viewer, so the labels NVDA
announces can be checked without a screen.
"""
import os
import sys

HERE = os.path.abspath(os.path.dirname(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "ui"))

import wx
from execution_viewer_dialog import ExecutionViewerDialog

FAILED = {
    "id": "123", "status": "error", "finished": True, "mode": "webhook",
    "startedAt": "2026-12-13T09:00:00.000-05:00",
    "stoppedAt": "2026-12-13T09:00:01.000-05:00",
    "data": {"resultData": {
        "runData": {
            "Receber nota": [{"executionStatus": "success", "source": [],
                              "data": {"main": [[{"json": {"texto": "oi"}}]]}}],
            "Preparar nota": [{
                "executionStatus": "error",
                "source": [{"previousNode": "Receber nota", "previousNodeOutput": 0}],
                "error": {"name": "WrappedExecutionError", "message": "Texto vazio [line 3]",
                          "lineNumber": 3, "stack": "stack"},
            }],
        },
        "error": {"name": "WrappedExecutionError", "message": "Texto vazio [line 3]"},
    }},
}


def dump(window, depth=0):
    acc = window.GetAccessible()
    if acc is None:
        return
    try:
        name = acc.GetName()
        role = acc.GetRole()
        value = acc.GetValue()
    except Exception:
        return
    if name or value:
        extra = f" = {value}" if value and value != name else ""
        print(f"{'  ' * depth}- [{role}] {name}{extra}")
    try:
        count = acc.GetChildCount()
    except Exception:
        return
    for i in range(count):
        try:
            child = acc.GetChild(i)
        except Exception:
            continue
        if child is not None:
            dump(child, depth + 1)


app = wx.App(False)
frame = wx.Frame(None)
dlg = ExecutionViewerDialog(frame, FAILED)
dlg.dialog.Show()
dlg.dialog.Layout()
app.ProcessPendingEvents()
wx.Yield()

print("=== ARVORE ACESSIVEL DO DIALOGO DE EXECUCAO COM ERRO ===")
dump(dlg.dialog)

print("\n=== TEXTOS QUE O NVDA ANUNCIA ===")
print("error_text :", dlg.error_text.GetLabel())
print("botao      :", dlg.copy_error_btn.GetLabel())
for i in range(dlg.nodes_list.GetCount()):
    print(f"no {i}       :", dlg.nodes_list.GetString(i))

dlg.dialog.Destroy()
frame.Destroy()
app.Destroy()
