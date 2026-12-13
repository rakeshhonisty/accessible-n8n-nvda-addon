# -*- coding: utf-8 -*-
"""
Renders the real credential dialogs to PNG so the layout can be inspected
without a screen reader. Run under Xvfb.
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

OUT = os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)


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


def shot(frame, name):
    path = os.path.join(OUT, name)
    frame.SetSize(wx.Size(frame.GetSize().GetWidth(), frame.GetSize().GetHeight()))
    frame.Layout()
    frame.Refresh()
    frame.Update()
    wx.Yield()
    bitmap = wx.Bitmap(frame.GetSize())
    mdc = wx.MemoryDC(bitmap)
    mdc.Blit(0, 0, frame.GetSize().GetWidth(), frame.GetSize().GetHeight(),
             wx.ClientDC(frame), 0, 0)
    del mdc
    bitmap.SaveFile(path, wx.BITMAP_TYPE_PNG)
    print("saved:", path)


def main():
    app = wx.App(False)

    from credential_picker_dialog import CredentialPickerDialog, CreateCredentialDialog
    from node_config_dialog import NodeConfigDialog

    api = FakeApi([
        {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim", "type": "telegramApi"},
        {"id": "r6SJBw2DQ0oMsBIz", "name": "NVIDIA Build", "type": "httpHeaderAuth"},
        {"id": "EPR5xZmxnhDpbNKs", "name": "Dialagram", "type": "httpHeaderAuth"},
    ])

    node = Node(name="Enviar Telegram", node_type="n8n-nodes-base.telegram")

    # 1) Credential picker
    slot = get_node_credentials("n8n-nodes-base.telegram")[0]
    picker = CredentialPickerDialog(None, api, node, slot)
    picker.dialog.SetSize(wx.Size(560, 460))
    picker.dialog.Show()
    app.Yield()
    shot(picker.dialog, "01-credential-picker.png")
    picker.dialog.Destroy()

    # 2) Create credential dialog
    create = CreateCredentialDialog(None, api, "telegramApi")
    create.dialog.SetSize(wx.Size(560, 420))
    create.dialog.Show()
    app.Yield()
    shot(create.dialog, "02-create-credential.png")
    create.dialog.Destroy()

    # 3) Node config dialog with credential section
    node2 = Node(name="Enviar Telegram", node_type="n8n-nodes-base.telegram",
                 credentials={"telegramApi": {"id": "WwgseUZswsLwQ00W", "name": "Telegram Boletim"}})
    cfg = NodeConfigDialog(None, node2, api)
    cfg.dialog.SetSize(wx.Size(560, 620))
    cfg.dialog.Show()
    app.Yield()
    shot(cfg.dialog, "03-node-config-with-credential.png")
    cfg.dialog.Destroy()

    # 4) Node config for a node without credential
    node3 = Node(name="Ler log NTL", node_type="n8n-nodes-base.readWriteFile")
    cfg2 = NodeConfigDialog(None, node3, api)
    cfg2.dialog.SetSize(wx.Size(560, 520))
    cfg2.dialog.Show()
    app.Yield()
    shot(cfg2.dialog, "04-node-config-no-credential.png")
    cfg2.dialog.Destroy()

    print("OK - 4 screenshots em", OUT)


if __name__ == "__main__":
    main()
