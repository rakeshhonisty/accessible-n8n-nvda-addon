# -*- coding: utf-8 -*-
"""
n8n REST API v1 Client.
Uses standard urllib for zero-dependency operation in NVDA Python environment.
"""

import json
import urllib.request
import urllib.error
import urllib.parse
from typing import Dict, Any, List, Optional, Tuple


class N8nApiError(Exception):
    """Custom exception representing n8n API errors."""
    def __init__(self, message: str, status_code: Optional[int] = None, details: Optional[Any] = None):
        super().__init__(message)
        self.status_code = status_code
        self.details = details


class N8nApiClient:
    """Client for interacting with n8n's public REST API v1."""

    def __init__(self, base_url: str = "http://localhost:5678", api_key: str = "", timeout: int = 15):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.timeout = timeout

    def set_credentials(self, base_url: str, api_key: str):
        """Update instance URL and API Key."""
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()

    def _make_request(
        self,
        endpoint: str,
        method: str = "GET",
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Perform HTTP request against n8n API."""
        url = f"{self.base_url}/api/v1/{endpoint.lstrip('/')}"
        if params:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            if query:
                url = f"{url}?{query}"

        headers = {
            "Accept": "application/json",
            "User-Agent": "Accessible-n8n-NVDA-Addon/1.0.0"
        }
        if self.api_key:
            headers["X-N8N-API-KEY"] = self.api_key

        body_bytes = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            body_bytes = json.dumps(data).encode("utf-8")

        req = urllib.request.Request(url=url, data=body_bytes, headers=headers, method=method.upper())

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                resp_bytes = resp.read()
                if resp_bytes:
                    return json.loads(resp_bytes.decode("utf-8"))
                return {}
        except urllib.error.HTTPError as err:
            error_body = None
            try:
                raw_err = err.read().decode("utf-8")
                error_body = json.loads(raw_err)
                msg = error_body.get("message") or error_body.get("error") or str(err)
            except Exception:
                msg = f"HTTP {err.code}: {err.reason}"
            finally:
                err.close()

            if err.code == 401:
                msg = "Unauthorized: Invalid or missing n8n API key."
            elif err.code == 403:
                msg = "Forbidden: Insufficient permissions for this n8n instance."
            elif err.code == 404:
                msg = f"Resource not found: {endpoint}"

            raise N8nApiError(msg, status_code=err.code, details=error_body) from err
        except urllib.error.URLError as err:
            raise N8nApiError(f"Connection failed: Cannot reach n8n at {self.base_url}. Ensure n8n is running.", details=str(err)) from err
        except Exception as err:
            raise N8nApiError(f"Unexpected error: {str(err)}") from err

    # Health & Connectivity
    def test_connection(self) -> Tuple[bool, str]:
        """Test whether n8n is reachable and the API key is valid."""
        try:
            res = self.get_workflows(limit=1)
            count = len(res.get("data", []))
            return True, f"Connection successful! Connected to n8n instance at {self.base_url}."
        except N8nApiError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    # Workflows
    def get_workflows(self, active: Optional[bool] = None, tags: Optional[List[str]] = None, limit: int = 100, cursor: Optional[str] = None) -> Dict[str, Any]:
        """List workflows."""
        params = {"limit": limit}
        if active is not None:
            params["active"] = "true" if active else "false"
        if tags:
            params["tags"] = ",".join(tags)
        if cursor:
            params["cursor"] = cursor
        return self._make_request("workflows", method="GET", params=params)

    def get_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Retrieve full details of a specific workflow including nodes and connections."""
        return self._make_request(f"workflows/{workflow_id}", method="GET")

    def create_workflow(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new workflow."""
        return self._make_request("workflows", method="POST", data=workflow_data)

    def update_workflow(self, workflow_id: str, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing workflow."""
        return self._make_request(f"workflows/{workflow_id}", method="PUT", data=workflow_data)

    def delete_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Delete a workflow."""
        return self._make_request(f"workflows/{workflow_id}", method="DELETE")

    def activate_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Activate a workflow."""
        return self._make_request(f"workflows/{workflow_id}/activate", method="POST")

    def deactivate_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Deactivate a workflow."""
        return self._make_request(f"workflows/{workflow_id}/deactivate", method="POST")

    # Executions
    def get_executions(self, workflow_id: Optional[str] = None, status: Optional[str] = None, limit: int = 50, cursor: Optional[str] = None) -> Dict[str, Any]:
        """List execution records."""
        params = {"limit": limit}
        if workflow_id:
            params["workflowId"] = workflow_id
        if status:
            params["status"] = status
        if cursor:
            params["cursor"] = cursor
        return self._make_request("executions", method="GET", params=params)

    def get_execution(self, execution_id: str, include_data: bool = True) -> Dict[str, Any]:
        """Get details of a specific execution."""
        params = {"includeData": "true" if include_data else "false"}
        return self._make_request(f"executions/{execution_id}", method="GET", params=params)

    def delete_execution(self, execution_id: str) -> Dict[str, Any]:
        """Delete an execution record."""
        return self._make_request(f"executions/{execution_id}", method="DELETE")

    # Credentials
    def get_credentials(self) -> Dict[str, Any]:
        """List configured credentials."""
        return self._make_request("credentials", method="GET")

    def create_credential(self, name: str, credential_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new credential."""
        payload = {
            "name": name,
            "type": credential_type,
            "data": data
        }
        return self._make_request("credentials", method="POST", data=payload)

    def update_credential(self, credential_id: str, name: str, credential_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing credential.

        n8n's public API exposes PATCH on /credentials/{id} (PUT/POST are rejected
        with 405), so the method is PATCH and not PUT.
        """
        payload = {
            "name": name,
            "type": credential_type,
            "data": data
        }
        return self._make_request(f"credentials/{credential_id}", method="PATCH", data=payload)

    def delete_credential(self, credential_id: str) -> Dict[str, Any]:
        """Delete a credential."""
        return self._make_request(f"credentials/{credential_id}", method="DELETE")

    def get_credential_schema(self, credential_type: str) -> Dict[str, Any]:
        """Retrieve schema for a credential type.

        The schema lists the exact field names the credential requires
        (e.g. telegramApi -> accessToken). Never guess these names: the n8n
        API rejects unknown fields with HTTP 400.
        """
        return self._make_request(f"credentials/schema/{credential_type}", method="GET")

    # Workflows (read-only fields)
    # ------------------------------------------------------------------
    # n8n rejects "active" inside the workflow body ("request/body/active is
    # read-only"). Activation is a separate endpoint, so the payload builders
    # below keep it out and the editor activates explicitly.

    def build_workflow_payload(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Strip read-only fields from a workflow body before sending it to n8n."""
        payload = dict(workflow_data or {})
        for read_only in ("active", "id", "createdAt", "updatedAt", "versionId",
                          "versionCounter", "activeVersionId", "activeVersion",
                          "shared", "nodeGroups", "meta", "triggerCount",
                          "sourceWorkflowId", "isArchived", "staticData"):
            payload.pop(read_only, None)

        # n8n 2.x reads the schedule from `rule`, not from the old flat
        # interval_type / interval_value keys. Normalising here means a
        # workflow built with the old keys starts firing on the intended
        # schedule instead of silently falling back to every hour.
        #
        # The same applies to the condition nodes: n8n 2.x reads the value
        # of an `if` from conditions.conditions[0].rightValue, so a flat
        # update would leave the old value in place.
        try:
            from parameter_builders import normalize_workflow_parameters
        except ImportError:
            try:
                from .parameter_builders import normalize_workflow_parameters
            except (ImportError, ValueError):
                normalize_workflow_parameters = None
        if normalize_workflow_parameters:
            try:
                normalize_workflow_parameters(payload.get("nodes"))
            except Exception:
                # Never block a save because of a parameter fix-up.
                pass
        return payload

    def create_workflow(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new workflow (read-only fields removed automatically)."""
        return self._make_request("workflows", method="POST", data=self.build_workflow_payload(workflow_data))

    def update_workflow(self, workflow_id: str, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing workflow (read-only fields removed automatically)."""
        return self._make_request(f"workflows/{workflow_id}", method="PUT", data=self.build_workflow_payload(workflow_data))
