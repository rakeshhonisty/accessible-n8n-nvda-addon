# -*- coding: utf-8 -*-
"""
Accessible Credential Dialog for n8n nodes.

Lets a screen reader user attach one of the credentials already stored in the
n8n instance to a node, or create a brand new credential directly from the
node configuration screen.

The credential data itself is never handled here: n8n keeps the secret and
the add-on only stores the {id, name} reference that n8n expects.
"""

import json
try:
    import wx
except ImportError:
    wx = None

from typing import Any, Dict, List, Optional

try:
    from ..api_client import N8nApiClient, N8nApiError
    from ..speech_helper import speak, play_success_sound, play_error_sound
except (ImportError, ValueError):
    from api_client import N8nApiClient, N8nApiError
    from speech_helper import speak, play_success_sound, play_error_sound


# Human friendly names for the credential types this dialog can create.
CREDENTIAL_TYPE_LABELS = {
    "telegramApi": "Telegram Bot",
    "openAiApi": "OpenAI Account",
    "anthropicApi": "Anthropic Account",
    "httpHeaderAuth": "HTTP Header Auth",
    "httpBasicAuth": "HTTP Basic Auth",
    "httpBearerAuth": "HTTP Bearer Auth",
    "postgres": "Postgres Database",
    "mySql": "MySQL Database",
    "slackApi": "Slack Account",
    "discordBotApi": "Discord Bot",
    "smtp": "SMTP Account",
    "githubApi": "GitHub Account",
    "notionApi": "Notion Account",
    "s3": "AWS S3",
    "jwtAuth": "JWT Auth",
}


class CreateCredentialDialog:
    """
    Creates a new credential in the n8n instance using the schema the
    instance itself reports.

    The schema is authoritative: n8n rejects unknown fields with HTTP 400 and
    names the exact property it expects (for example telegramApi wants
    "accessToken", never "token").
    """

    def __init__(self, parent, api_client: N8nApiClient, credential_type: str):
        if not wx:
            return
        self.api = api_client
        self.credential_type = credential_type
        self.created_id: Optional[str] = None
        self.created_name: Optional[str] = None
        self.field_controls: Dict[str, Any] = {}

        self.dialog = wx.Dialog(
            parent,
            title=f"Create Credential: {CREDENTIAL_TYPE_LABELS.get(credential_type, credential_type)}",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        name_sizer = wx.BoxSizer(wx.HORIZONTAL)
        name_label = wx.StaticText(self.dialog, label="&Credential Name:")
        self.name_ctrl = wx.TextCtrl(self.dialog, value=CREDENTIAL_TYPE_LABELS.get(self.credential_type, self.credential_type))
        name_sizer.Add(name_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        name_sizer.Add(self.name_ctrl, 1, wx.EXPAND)
        main_sizer.Add(name_sizer, 0, wx.EXPAND | wx.ALL, 8)

        schema: Dict[str, Any] = {}
        schema_error = ""
        try:
            schema = self.api.get_credential_schema(self.credential_type) or {}
        except Exception as e:
            schema_error = str(e)

        if schema_error:
            err_label = wx.StaticText(
                self.dialog,
                label=f"Could not read the credential schema: {schema_error}"
            )
            err_label.Wrap(440)
            main_sizer.Add(err_label, 0, wx.ALL, 8)

        properties = (schema.get("properties") or {}) if isinstance(schema, dict) else {}
        required = set(schema.get("required") or []) if isinstance(schema, dict) else set()

        if not properties:
            info = wx.StaticText(
                self.dialog,
                label=(
                    "This n8n instance did not report any field for this credential "
                    "type. It may be a managed credential created in the web UI."
                )
            )
            info.Wrap(440)
            main_sizer.Add(info, 0, wx.ALL, 8)
        else:
            fields_box = wx.StaticBox(self.dialog, label="Credential Fields (as required by n8n)")
            fields_sizer = wx.StaticBoxSizer(fields_box, wx.VERTICAL)

            for prop_key, prop in properties.items():
                if not isinstance(prop, dict):
                    continue
                prop_type = prop.get("type", "string")
                # "notice" entries carry documentation, not a value.
                if prop_type == "notice":
                    note = wx.StaticText(self.dialog, label=str(prop.get("description", "")))
                    note.Wrap(420)
                    fields_sizer.Add(note, 0, wx.ALL, 4)
                    continue

                label_text = prop.get("displayName") or prop_key
                if prop_key in required:
                    label_text = f"{label_text} (required)"

                row = wx.BoxSizer(wx.VERTICAL)
                lbl = wx.StaticText(fields_box, label=f"{label_text}:")
                row.Add(lbl, 0, wx.BOTTOM, 2)

                if prop_type == "boolean":
                    ctrl = wx.CheckBox(fields_box, label=label_text)
                    ctrl.SetValue(bool(prop.get("default", False)))
                    row.Add(ctrl, 0, wx.BOTTOM, 6)
                elif prop_type == "number":
                    ctrl = wx.TextCtrl(fields_box, value=str(prop.get("default", "")))
                    row.Add(ctrl, 0, wx.EXPAND | wx.BOTTOM, 6)
                else:
                    # Anything that can carry a secret is masked.
                    is_secret = prop_key.lower() in (
                        "accesstoken", "token", "apikey", "password", "secret",
                        "clientsecret", "privatekey", "key",
                    ) or "password" in prop_key.lower() or "secret" in prop_key.lower()
                    ctrl = wx.TextCtrl(fields_box, style=wx.TE_PASSWORD if is_secret else 0)
                    row.Add(ctrl, 0, wx.EXPAND | wx.BOTTOM, 6)

                self.field_controls[prop_key] = (ctrl, prop_type)
                fields_sizer.Add(row, 0, wx.EXPAND | wx.ALL, 4)

            main_sizer.Add(fields_sizer, 0, wx.EXPAND | wx.ALL, 8)

        btn_sizer = self.dialog.CreateButtonSizer(wx.OK | wx.CANCEL)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 8)

        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((500, -1))
        self.name_ctrl.SetFocus()

    def ShowModal(self) -> int:
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        if res == wx.ID_OK:
            self._create()
        self.dialog.Destroy()
        return res

    def _collect_data(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        for key, (ctrl, prop_type) in self.field_controls.items():
            if prop_type == "boolean":
                data[key] = ctrl.GetValue()
            elif prop_type == "number":
                raw = ctrl.GetValue().strip()
                try:
                    data[key] = int(raw) if raw else None
                except ValueError:
                    try:
                        data[key] = float(raw)
                    except ValueError:
                        data[key] = raw
            else:
                data[key] = ctrl.GetValue()
        return data

    def _create(self):
        name = self.name_ctrl.GetValue().strip() or CREDENTIAL_TYPE_LABELS.get(self.credential_type, self.credential_type)
        data = self._collect_data()
        try:
            res = self.api.create_credential(name, self.credential_type, data)
        except N8nApiError as e:
            play_error_sound()
            speak(f"Could not create the credential: {str(e)}")
            wx.MessageBox(
                f"n8n refused the credential:\n\n{str(e)}",
                "Credential Not Created",
                wx.OK | wx.ICON_ERROR
            )
            return
        except Exception as e:
            play_error_sound()
            speak(f"Unexpected error creating credential: {str(e)}")
            return

        self.created_id = res.get("id")
        self.created_name = res.get("name", name)
        play_success_sound()
        speak(f"Credential {self.created_name} created in n8n.")


class CredentialPickerDialog:
    """
    Attaches a credential to a node.

    Lists the credentials that already exist in the n8n instance, filtered by
    the type the node needs, and offers to create a new one.
    """

    def __init__(self, parent, api_client: N8nApiClient, node, credential_slot: Dict[str, Any]):
        if not wx:
            return
        self.api = api_client
        self.node = node
        self.slot = credential_slot
        self.cred_type = credential_slot.get("type", "")
        self.selected_ref: Optional[Dict[str, Any]] = None

        self.dialog = wx.Dialog(
            parent,
            title=f"Credential for '{node.name}': {credential_slot.get('label', self.cred_type)}",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self._init_ui()

    def _init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        info_label = wx.StaticText(
            self.dialog,
            label=(
                f"Choose an existing '{self.slot.get('label', self.cred_type)}' credential "
                f"from n8n, or create a new one."
            )
        )
        info_label.Wrap(450)
        main_sizer.Add(info_label, 0, wx.ALL, 10)

        self.list_ctrl = wx.ListBox(self.dialog, style=wx.LB_SINGLE)
        self.available: List[Dict[str, Any]] = []
        self._load_credentials()
        main_sizer.Add(self.list_ctrl, 1, wx.EXPAND | wx.ALL, 10)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)

        self.use_btn = wx.Button(self.dialog, label="&Use Selected")
        self.use_btn.Bind(wx.EVT_BUTTON, self._on_use)
        btn_sizer.Add(self.use_btn, 0, wx.RIGHT, 8)

        self.create_btn = wx.Button(self.dialog, label="Create New Crede&ntial...")
        self.create_btn.Bind(wx.EVT_BUTTON, self._on_create)
        btn_sizer.Add(self.create_btn, 0, wx.RIGHT, 8)

        self.remove_btn = wx.Button(self.dialog, label="&Remove Credential")
        self.remove_btn.Bind(wx.EVT_BUTTON, self._on_remove)
        btn_sizer.Add(self.remove_btn, 0, wx.RIGHT, 8)

        btn_sizer.AddStretchSpacer()
        cancel_btn = wx.Button(self.dialog, wx.ID_CANCEL, label="Clos&e")
        btn_sizer.Add(cancel_btn, 0)

        main_sizer.Add(btn_sizer, 0, wx.EXPAND | wx.ALL, 10)

        self.dialog.SetSizerAndFit(main_sizer)
        self.dialog.SetMinSize((520, 420))
        if self.available:
            self.list_ctrl.SetSelection(0)
        else:
            # The list may hold a placeholder message, so the button state is
            # driven by the real credential count, not by the list length.
            self.use_btn.Enable(False)

    def _load_credentials(self):
        self.list_ctrl.Clear()
        self.available = []
        try:
            res = self.api.get_credentials() or {}
            creds = res.get("data", []) if isinstance(res, dict) else res
        except Exception as e:
            wx.StaticText(self.dialog, label=f"Could not list credentials: {e}")
            return

        for cred in creds or []:
            if cred.get("type") != self.cred_type:
                continue
            self.available.append(cred)
            self.list_ctrl.Append(f"{cred.get('name')}  (id: {cred.get('id')})", clientData=cred)

        if not self.available:
            self.list_ctrl.Append(
                f"No '{self.cred_type}' credential exists in this n8n instance yet."
            )

    def _on_use(self, event):
        sel = self.list_ctrl.GetSelection()
        if sel == wx.NOT_FOUND or sel >= len(self.available):
            speak("Please select a credential first.")
            return
        cred = self.available[sel]
        self.selected_ref = {"id": cred.get("id"), "name": cred.get("name")}
        play_success_sound()
        speak(f"Credential {cred.get('name')} attached to node {self.node.name}.")
        self.dialog.EndModal(wx.ID_OK)

    def _on_create(self, event):
        dlg = CreateCredentialDialog(self.dialog, self.api, self.cred_type)
        if dlg.ShowModal() == wx.ID_OK and dlg.created_id:
            self.selected_ref = {"id": dlg.created_id, "name": dlg.created_name}
            play_success_sound()
            speak(f"Credential {dlg.created_name} created and attached to node {self.node.name}.")
            self.dialog.EndModal(wx.ID_OK)

    def _on_remove(self, event):
        self.selected_ref = None
        speak(f"Credential removed from node {self.node.name}.")
        self.dialog.EndModal(wx.ID_OK)

    def ShowModal(self) -> int:
        if not wx or not self.dialog:
            return 0
        res = self.dialog.ShowModal()
        self.dialog.Destroy()
        return res
