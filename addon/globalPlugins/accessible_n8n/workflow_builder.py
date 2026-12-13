# -*- coding: utf-8 -*-
"""
Accessible Workflow and Node Graph Data Model for n8n.
Enables full creation, editing, wiring, and validation of workflow graphs
without visual canvas drag-and-drop.
"""

import uuid
import json
from typing import Dict, Any, List, Optional, Tuple

try:
    from .node_catalog import get_node_credentials, get_node_definition
except (ImportError, ValueError):
    try:
        from node_catalog import get_node_credentials, get_node_definition
    except ImportError:
        def get_node_credentials(node_type: str) -> List[Dict[str, Any]]:
            return []

        def get_node_definition(node_type: str) -> Optional[Dict[str, Any]]:
            return None


def missing_required_credentials(node) -> List[str]:
    """
    Return the labels of the required credential slots a node still lacks.

    n8n refuses to activate a workflow whose node has no credential attached
    for a slot the node declares as required.
    """
    missing: List[str] = []
    attached = node.credentials or {}
    for slot in get_node_credentials(node.type):
        if not slot.get("required"):
            continue
        if not attached.get(slot.get("type")):
            label = slot.get("label") or slot.get("type") or "credential"
            missing.append(str(label))
    return missing


class Node:
    """
    Represents a single n8n workflow node.

    Unknown node attributes are preserved in ``extra`` so that saving an
    existing workflow back to n8n never silently drops fields the add-on
    does not model (webhookId, onError, and anything a newer n8n adds).
    """

    # Attributes that have an explicit model field and must not be duplicated.
    _KNOWN_KEYS = frozenset((
        "id", "name", "type", "typeVersion", "parameters",
        "credentials", "position", "disabled", "notes",
    ))

    def __init__(
        self,
        name: str,
        node_type: str,
        type_version: float = 1.0,
        parameters: Optional[Dict[str, Any]] = None,
        credentials: Optional[Dict[str, Any]] = None,
        position: Optional[List[int]] = None,
        node_id: Optional[str] = None,
        disabled: bool = False,
        notes: str = "",
        extra: Optional[Dict[str, Any]] = None
    ):
        self.id = node_id or str(uuid.uuid4())
        self.name = name
        self.type = node_type
        self.type_version = type_version
        self.parameters = parameters or {}
        self.credentials = credentials or {}
        self.position = position or [240, 300]
        self.disabled = disabled
        self.notes = notes
        self.extra = dict(extra or {})

    def to_dict(self) -> Dict[str, Any]:
        """Convert Node to n8n workflow node JSON format."""
        data = {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "typeVersion": self.type_version,
            "position": self.position,
            "parameters": self.parameters,
        }
        if self.credentials:
            data["credentials"] = self.credentials
        if self.disabled:
            data["disabled"] = True
        if self.notes:
            data["notes"] = self.notes
        # Preserve anything the add-on does not model (webhookId, onError, ...).
        for key, value in self.extra.items():
            data.setdefault(key, value)
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Node":
        """Construct Node from n8n node JSON dictionary."""
        extra = {
            k: v for k, v in data.items()
            if k not in cls._KNOWN_KEYS and k != "webhookId"
        }
        # webhookId ties the node to n8n's webhook registry. Dropping it makes
        # n8n generate a new id and the webhook stops answering until it is
        # re-registered, so it is carried over explicitly.
        if data.get("webhookId"):
            extra["webhookId"] = data["webhookId"]
        return cls(
            name=data.get("name", "Unnamed Node"),
            node_type=data.get("type", "n8n-nodes-base.noOp"),
            type_version=data.get("typeVersion", 1.0),
            parameters=data.get("parameters", {}),
            credentials=data.get("credentials", {}),
            position=data.get("position", [240, 300]),
            node_id=data.get("id"),
            disabled=data.get("disabled", False),
            notes=data.get("notes", ""),
            extra=extra
        )


class WorkflowBuilder:
    """Manages an n8n workflow graph with accessible operations."""

    def __init__(
        self,
        workflow_id: Optional[str] = None,
        name: str = "New Accessible Workflow",
        active: bool = False,
        tags: Optional[List[str]] = None,
        settings: Optional[Dict[str, Any]] = None
    ):
        self.id = workflow_id
        self.name = name
        self.active = active
        self.tags = tags or []
        self.settings = settings or {
            "executionOrder": "v1"
        }
        self.nodes: List[Node] = []
        # connections: { sourceNodeName: { "main": [ [ { "node": targetNodeName, "type": "main", "index": targetIndex } ] ] } }
        self.connections: Dict[str, Dict[str, List[List[Dict[str, Any]]]]] = {}

    def get_node(self, name_or_id: str) -> Optional[Node]:
        """Find node by name or unique ID."""
        for node in self.nodes:
            if node.name == name_or_id or node.id == name_or_id:
                return node
        return None

    def add_node(
        self,
        node_type: str,
        name: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        credentials: Optional[Dict[str, Any]] = None,
        position: Optional[List[int]] = None,
        type_version: Optional[float] = None
    ) -> Node:
        """Add a new node with automatic unique naming and layout coordinates."""
        if not name:
            base_name = node_type.split(".")[-1]
            base_name = base_name[0].upper() + base_name[1:] if base_name else "Node"
            count = 1
            name = base_name
            existing_names = {n.name for n in self.nodes}
            while name in existing_names:
                count += 1
                name = f"{base_name} {count}"

        if not position:
            idx = len(self.nodes)
            position = [240 + (idx * 220), 300]

        # The version of the node decides the shape of its parameters.
        # An `if` node with version 1 keeps its condition in
        # conditions.string[] with value1/value2, while version 2 keeps it
        # in conditions.conditions[0] with leftValue/rightValue. A node
        # that was added without a version got 1.0 and the parameters the
        # add-on builds were never read, so the node always took the same
        # branch.
        if type_version is None:
            definition = get_node_definition(node_type)
            type_version = (definition or {}).get("typeVersion", 1.0)

        node = Node(
            name=name,
            node_type=node_type,
            type_version=type_version,
            parameters=parameters or {},
            credentials=credentials or {},
            position=position
        )
        self.nodes.append(node)
        return node

    def remove_node(self, name_or_id: str) -> bool:
        """Remove a node and cleanly remove all attached connections."""
        node = self.get_node(name_or_id)
        if not node:
            return False

        target_name = node.name
        self.nodes = [n for n in self.nodes if n.name != target_name and n.id != target_name]

        # Remove outgoing connections
        if target_name in self.connections:
            del self.connections[target_name]

        # Remove incoming connections
        for src_name, type_map in list(self.connections.items()):
            for out_type, output_lists in list(type_map.items()):
                new_output_lists = []
                for output_group in output_lists:
                    new_group = [conn for conn in output_group if conn.get("node") != target_name]
                    new_output_lists.append(new_group)
                type_map[out_type] = new_output_lists

        return True

    def connect_nodes(
        self,
        source_name: str,
        target_name: str,
        source_output: int = 0,
        target_input: int = 0,
        output_type: str = "main",
        input_type: str = "main"
    ) -> bool:
        """Connect source node output slot to target node input slot."""
        if not self.get_node(source_name) or not self.get_node(target_name):
            return False

        if source_name == target_name:
            return False  # Prevent direct self-loop

        if source_name not in self.connections:
            self.connections[source_name] = {}

        if output_type not in self.connections[source_name]:
            self.connections[source_name][output_type] = []

        output_slots = self.connections[source_name][output_type]

        # Expand output slots array if needed
        while len(output_slots) <= source_output:
            output_slots.append([])

        target_conn = {
            "node": target_name,
            "type": input_type,
            "index": target_input
        }

        # Avoid duplicate connection
        for conn in output_slots[source_output]:
            if conn.get("node") == target_name and conn.get("index") == target_input and conn.get("type") == input_type:
                return True

        output_slots[source_output].append(target_conn)
        return True

    def disconnect_nodes(
        self,
        source_name: str,
        target_name: str,
        source_output: Optional[int] = None,
        target_input: Optional[int] = None
    ) -> bool:
        """Disconnect two connected nodes."""
        if source_name not in self.connections:
            return False

        removed = False
        for out_type, output_slots in self.connections[source_name].items():
            for idx, slot_list in enumerate(output_slots):
                if source_output is not None and idx != source_output:
                    continue
                new_list = []
                for conn in slot_list:
                    match_node = conn.get("node") == target_name
                    match_index = target_input is None or conn.get("index") == target_input
                    if match_node and match_index:
                        removed = True
                    else:
                        new_list.append(conn)
                output_slots[idx] = new_list

        return removed

    def get_node_connections(self, node_name: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Get incoming and outgoing connections for a given node.
        Returns (incoming_list, outgoing_list).
        """
        incoming = []
        outgoing = []

        # Outgoing
        if node_name in self.connections:
            for out_type, output_slots in self.connections[node_name].items():
                for out_idx, conns in enumerate(output_slots):
                    for conn in conns:
                        outgoing.append({
                            "source_node": node_name,
                            "source_output": out_idx,
                            "output_type": out_type,
                            "target_node": conn.get("node"),
                            "target_input": conn.get("index", 0),
                            "input_type": conn.get("type", "main")
                        })

        # Incoming
        for src_name, type_map in self.connections.items():
            for out_type, output_slots in type_map.items():
                for out_idx, conns in enumerate(output_slots):
                    for conn in conns:
                        if conn.get("node") == node_name:
                            incoming.append({
                                "source_node": src_name,
                                "source_output": out_idx,
                                "output_type": out_type,
                                "target_node": node_name,
                                "target_input": conn.get("index", 0),
                                "input_type": conn.get("type", "main")
                            })

        return incoming, outgoing

    def get_readable_summary(self) -> str:
        """
        Generates a clear, screen-reader-friendly text summary of the workflow structure.
        """
        lines = [f"Workflow: {self.name} ({'Active' if self.active else 'Inactive'})"]
        lines.append(f"Total Nodes: {len(self.nodes)}")

        if not self.nodes:
            lines.append("No nodes in this workflow. Use Add Node to begin.")
            return "\n".join(lines)

        lines.append("\nNodes List:")
        for idx, node in enumerate(self.nodes, 1):
            inc, outg = self.get_node_connections(node.name)
            status_desc = " [Disabled]" if node.disabled else ""
            in_summary = f"Receives from: {', '.join(c['source_node'] for c in inc)}" if inc else "No incoming connections (Trigger / Entry)"
            out_summary = f"Sends to: {', '.join(c['target_node'] for c in outg)}" if outg else "End of branch (Terminal node)"
            lines.append(f"{idx}. {node.name} ({node.type}){status_desc}")
            lines.append(f"   - {in_summary}")
            lines.append(f"   - {out_summary}")

        lines.append("\nFlow Sequences:")
        # Detect root nodes (no incoming connections)
        root_nodes = [n for n in self.nodes if not self.get_node_connections(n.name)[0]]
        if not root_nodes:
            root_nodes = self.nodes[:1]

        for root in root_nodes:
            chain = self._build_flow_chain(root.name)
            lines.append(f"  * {chain}")

        return "\n".join(lines)

    def _build_flow_chain(self, current_name: str, visited: Optional[set] = None) -> str:
        if visited is None:
            visited = set()
        if current_name in visited:
            return f"[{current_name} (Loop)]"
        visited.add(current_name)

        _, outgoing = self.get_node_connections(current_name)
        if not outgoing:
            return f"[{current_name}]"

        next_branches = []
        for out in outgoing:
            target = out["target_node"]
            next_branches.append(self._build_flow_chain(target, set(visited)))

        if len(next_branches) == 1:
            return f"[{current_name}] -> {next_branches[0]}"
        else:
            branches_str = " AND ".join(next_branches)
            return f"[{current_name}] -> Branches: ({branches_str})"

    def validate(self) -> List[str]:
        """Validate workflow structure and return list of warnings/errors."""
        issues = []
        if not self.nodes:
            issues.append("Workflow has no nodes.")
            return issues

        # Check unique node names
        names = [n.name for n in self.nodes]
        if len(names) != len(set(names)):
            issues.append("Duplicate node names detected in workflow.")

        # Check disconnected nodes if more than 1 node
        if len(self.nodes) > 1:
            for node in self.nodes:
                inc, outg = self.get_node_connections(node.name)
                if not inc and not outg:
                    issues.append(f"Warning: Node '{node.name}' is completely disconnected.")

        # Check required credentials
        for node in self.nodes:
            missing = missing_required_credentials(node)
            if missing:
                issues.append(
                    f"Error: Node '{node.name}' ({node.type}) is missing required "
                    f"credential(s): {', '.join(missing)}. n8n will refuse to activate "
                    f"this workflow until they are set."
                )

        return issues

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert entire workflow to n8n REST API payload format.

        "active" is deliberately NOT included: n8n rejects it inside the body
        ("request/body/active is read-only"). Activation goes through
        POST /workflows/{id}/activate.
        """
        data = {
            "name": self.name,
            "nodes": [node.to_dict() for node in self.nodes],
            "connections": self.connections,
            "settings": self.settings
        }
        if self.tags:
            data["tags"] = self.tags
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowBuilder":
        """Construct WorkflowBuilder from n8n workflow JSON."""
        wb = cls(
            workflow_id=data.get("id"),
            name=data.get("name", "Untitled Workflow"),
            active=data.get("active", False),
            tags=data.get("tags", []),
            settings=data.get("settings", {"executionOrder": "v1"})
        )
        for node_data in data.get("nodes", []):
            wb.nodes.append(Node.from_dict(node_data))
        wb.connections = data.get("connections", {})
        return wb
