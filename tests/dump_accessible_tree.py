# -*- coding: utf-8 -*-
"""
Dumps the accessible structure of the credential dialogs.

For a screen reader user the layout that matters is not the pixels but the
label of every control and the focus order. This script walks the real
dialogs and prints exactly that.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "addon", "globalPlugins", "accessible_n8n"))
sys.path.insert(0, os.path.join(ROOT, "addon", "globalPlugins", "accessible_n8n", "ui"))

import wx
from workflow_builder import Node
from node_catalog import get_node_credentials
from api_client import N8nApiClient


class FakeApi(N8nApiClient):
    def __init__(self, creds):
        super().__init__(base_url="http://localhost:5678", api_key="fake")
        self.credentials = creds

    def get_credentials(self):
        return {"data": list(self.credentials)}

    def get_credential_schema(self, credential_type):
        return {
            "type": "object",
            "properties": {
                "accessToken": {"type": "string", "displayName": "Access Token"},
                "baseUrl": {"type": "string", "displayName": "Base URL"},
            },
            "required": ["accessToken"],
        }


def walk(window, depth=0):
    """Print every child control with the label a screen reader would announce."""
    for child in window.GetChildren():
        label = ""
        if hasattr(child, "GetLabel"):
            try:
                label = child.GetLabel()
            except Exception:
                label = ""
        name = ""
        if hasattr(child, "GetName"):
            try:
                name = child.GetName()
            except Exception:
                name = ""
        kind = type(child).__name__
        value = ""
        if kind in ("TextCtrl", "CheckBox"):
            try:
                value = f" value={child.GetValue()!r}"
            except Exception:
                pass
        print("   " + "  " * depth + f"- {kind} label={label!r} name={name!r}{value}")
        walk(child, depth + 1)


def main():
    app = wx.App(False)

    from credential_picker_dialog import CredentialPickerDialog, CreateCredentialDialog
    from node_config_dialog import NodeConfigDialog

    api = FakeApi([
        {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim", "type": "telegramApi"},
        {"id": "r6SJBw2DQ0oMsBIz", "name": "NVIDIA Build", "type": "httpHeaderAuth"},
    ])

    node = Node(name="Enviar Telegram", node_type="n8n-nodes-base.telegram",
                credentials={"telegramApi": {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim"}})

    print("=" * 78)
    print("1) DIALOGO DE CONFIGURACAO DO NO (com credencial anexada)")
    print("=" * 78)
    cfg = NodeConfigDialog(None, node, api)
    cfg.dialog.Show()
    app.Yield()
    print(f"   titulo: {cfg.dialog.GetTitle()!r}")
    walk(cfg.dialog)
    cfg.dialog.Destroy()

    print()
    print("=" * 78)
    print("2) SELETOR DE CREDENCIAL")
    print("=" * 78)
    slot = get_node_credentials("n8n-nodes-base.telegram")[0]
    picker = CredentialPickerDialog(None, api, node, slot)
    picker.dialog.Show()
    app.Yield()
    print(f"   titulo: {picker.dialog.GetTitle()!r}")
    print(f"   credenciais listadas: {[c['name'] for c in picker.available]}")
    walk(picker.dialog)
    picker.dialog.Destroy()

    print()
    print("=" * 78)
    print("3) DIALOGO DE CRIAR CREDENCIAL (campos vindos do schema do n8n)")
    print("=" * 78)
    create = CreateCredentialDialog(None, api, "telegramApi")
    create.dialog.Show()
    app.Yield()
    print(f"   titulo: {create.dialog.GetTitle()!r}")
    print(f"   campos: {list(create.field_controls.keys())}")
    walk(create.dialog)
    create.dialog.Destroy()

    print()
    print("=" * 78)
    print("4) DIALOGO DE CONFIGURACAO DE NO SEM CREDENCIAL")
    print("=" * 78)
    node3 = Node(name="Ler log NTL", node_type="n8n-nodes-base.readWriteFile")
    cfg2 = NodeConfigDialog(None, node3, api)
    cfg2.dialog.Show()
    app.Yield()
    print(f"   titulo: {cfg2.dialog.GetTitle()!r}")
    print(f"   botoes de credencial: {list(cfg2.credential_buttons.keys())} (vazio = esperado)")
    walk(cfg2.dialog)
    cfg2.dialog.Destroy()


if __name__ == "__main__":
    main()
