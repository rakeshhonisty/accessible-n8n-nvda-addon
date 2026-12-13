# -*- coding: utf-8 -*-
"""
Reshapes node parameters for node types whose n8n 2.x schema nests the real
values inside a container object.

n8n 2.x moved the condition of `if` and `filter` into
`parameters.conditions.conditions[0]`, and the rules of `switch` into
`parameters.rules.values[]`. A flat update of `parameters` therefore writes
the new value next to the old structure instead of inside it: the add-on
would report "saved" while n8n kept using the previous value.

Each builder here takes the flat fields the UI collects and returns the
parameters in the shape n8n actually reads.
"""

import json
from typing import Any, Dict, List, Optional

try:
    from .parameter_builders import INTERVAL_FIELDS, build_schedule_trigger_params
except (ImportError, ValueError):
    from parameter_builders import INTERVAL_FIELDS, build_schedule_trigger_params


def _first_condition(params: Dict[str, Any]) -> Dict[str, Any]:
    """Return the first condition of a conditions container, creating it."""
    container = params.get("conditions")
    if not isinstance(container, dict):
        container = {}
        params["conditions"] = container

    conditions = container.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        conditions = [{}]
        container["conditions"] = conditions

    condition = conditions[0]
    if not isinstance(condition, dict):
        condition = {}
        conditions[0] = condition

    return condition


def _read_condition_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    The flat fields of the first condition of a `conditions` container.

    This is the inverse of `build_if_params` and `build_filter_params`.
    Without it the dialog reads `parameters.rightValue`, which n8n never
    writes: the value the user typed is stored inside
    `conditions.conditions[0]` and comes back as the default.
    """
    container = params.get("conditions")
    if not isinstance(container, dict):
        return {}

    conditions = container.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        return {}

    condition = conditions[0]
    if not isinstance(condition, dict):
        return {}

    fields: Dict[str, Any] = {}

    left_value = condition.get("leftValue")
    if left_value is not None:
        fields["leftValue"] = left_value

    right_value = condition.get("rightValue")
    if right_value is not None:
        fields["rightValue"] = right_value

    operator = condition.get("operator")
    if isinstance(operator, dict):
        operation = operator.get("operation")
        if operation is not None:
            fields["operation"] = operation

    return fields


def _read_code_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    The flat fields of a `code` node.

    The inverse of `build_code_params`: the script lives in `jsCode` or
    `pythonCode`, never in `code`.
    """
    fields: Dict[str, Any] = {}

    language = params.get("language")
    if language is not None:
        fields["language"] = language

    if "pythonCode" in params:
        fields["code"] = params["pythonCode"]
    elif "jsCode" in params:
        fields["code"] = params["jsCode"]
    elif "code" in params:
        fields["code"] = params["code"]

    return fields


def _read_set_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    The flat fields of a `set` node.

    The inverse of `build_set_params`: the assignments live in
    `assignments.assignments[]`. The text the user typed is kept next to
    them, so the dialog shows the same text and not a reformatted copy.
    """
    fields: Dict[str, Any] = {}

    mode = params.get("mode")
    if mode is not None:
        fields["mode"] = mode

    if "rawJson" in params:
        fields["rawJson"] = params["rawJson"]
        return fields

    container = params.get("assignments")
    assignments = None
    if isinstance(container, dict):
        assignments = container.get("assignments")
    elif isinstance(container, list):
        assignments = container

    if isinstance(assignments, list) and assignments:
        fields["rawJson"] = json.dumps(assignments, indent=2, ensure_ascii=False)

    return fields


def _read_switch_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    """The flat fields of a `switch` node."""
    fields: Dict[str, Any] = {}

    for key in ("mode", "numberOutputs"):
        if key in params:
            fields[key] = params[key]

    rules = params.get("rules")
    if isinstance(rules, dict):
        values = rules.get("values")
        fields["rules"] = json.dumps(values, indent=2, ensure_ascii=False)
    elif isinstance(rules, list):
        fields["rules"] = json.dumps(rules, indent=2, ensure_ascii=False)
    elif isinstance(rules, str):
        fields["rules"] = rules

    return fields


def _read_schedule_fields(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    The flat fields of a schedule trigger node.

    The inverse of `build_schedule_trigger_params`: the interval lives in
    `rule.interval[0]`, not in `interval_type` and `interval_value`.
    """
    fields: Dict[str, Any] = {}

    rule = params.get("rule")
    intervals = rule.get("interval") if isinstance(rule, dict) else None
    if not isinstance(intervals, list) or not intervals:
        return fields

    entry = intervals[0]
    if not isinstance(entry, dict):
        return fields

    field_name = entry.get("field")
    if field_name:
        fields["interval_type"] = field_name

    for key in INTERVAL_FIELDS.values():
        if key in entry:
            fields["interval_value"] = entry[key]
            break

    return fields


# The reader that goes with each builder. A node type without one keeps
# its parameters flat, and the dialog reads them as they are.
NODE_READERS = {
    "n8n-nodes-base.if": _read_condition_fields,
    "n8n-nodes-base.filter": _read_condition_fields,
    "n8n-nodes-base.switch": _read_switch_fields,
    "n8n-nodes-base.set": _read_set_fields,
    "n8n-nodes-base.code": _read_code_fields,
    "n8n-nodes-base.scheduleTrigger": _read_schedule_fields,
}


def read_node_fields(node_type: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    The values of a node as the configuration dialog shows them.

    `params` are the parameters as n8n stores them. The result has one
    entry per field of the node, ready to be shown in a control.
    """
    if not params:
        return {}

    reader = NODE_READERS.get(node_type)
    if reader is None:
        return dict(params)

    return reader(params)


def _operator_map(operation: str, current: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Build the operator object n8n expects: {"type": ..., "operation": ...}.

    The type is kept when the node already has one, otherwise it is derived
    from the operation so n8n does not reject the condition.
    """
    op_type = ""
    single_value = None
    if isinstance(current, dict):
        op_type = str(current.get("type") or "")
        single_value = current.get("singleValue")

    if not op_type:
        op_type = {
            "equals": "string",
            "notEquals": "string",
            "contains": "string",
            "startsWith": "string",
            "endsWith": "string",
            "isEmpty": "boolean",
            "isNotEmpty": "boolean",
            "exists": "boolean",
            "notExists": "boolean",
            "greaterThan": "number",
            "lessThan": "number",
            "gte": "number",
            "lte": "number",
        }.get(operation, "string")

    operator: Dict[str, Any] = {"type": op_type, "operation": operation}
    if single_value is not None:
        operator["singleValue"] = single_value
    return operator


# n8n 2.x only evaluates the condition when the options carry the version
# marker. The value depends on the node's typeVersion:
#   typeVersion 2.4 -> version 4
#   typeVersion 2.3 -> version 3
#   typeVersion 2.2 -> version 2
#   typeVersion 2.1 -> version 1
# The n8n source spells this out in the filter typeOptions of the If node:
#   version: '{{ $nodeVersion >= 2.4 ? 4 : $nodeVersion >= 2.3 ? 3 : ... }}'
# Without the right version the condition is stored but never compared, so
# the `if` always takes the same branch.
_CONDITION_VERSION_BY_NODE_VERSION = {
    2.1: 1,
    2.2: 2,
    2.3: 3,
    2.4: 4,
}


def condition_version_for(node_version: Any) -> int:
    """The `options.version` value n8n expects for a given node typeVersion."""
    try:
        version = float(node_version)
    except (TypeError, ValueError):
        version = 2.4
    if version >= 2.4:
        return 4
    if version >= 2.3:
        return 3
    if version >= 2.2:
        return 2
    return 1


_CONDITION_OPTIONS = {
    "caseSensitive": True,
    "leftValue": "",
    "typeValidation": "strict",
    "version": 4,
}


def _coerce(value: Any, op_type: str) -> Any:
    """n8n wants a real boolean/number when the operator compares one."""
    if op_type == "boolean" and isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "yes", "1"):
            return True
        if low in ("false", "no", "0"):
            return False
    if op_type == "number" and isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                return value
    return value


def build_if_params(
    fields: Dict[str, Any],
    existing: Dict[str, Any] | None = None,
    node_version: Any = 2.4,
) -> Dict[str, Any]:
    """
    Parameters for an `if` node in the n8n 2.x shape.

    The value the user typed ends up in
    `parameters.conditions.conditions[0].rightValue`, which is where n8n
    reads it from.
    """
    params: Dict[str, Any] = dict(existing or {})

    container = params.get("conditions")
    if not isinstance(container, dict):
        container = {}
        params["conditions"] = container

    condition = _first_condition(params)

    if "leftValue" in fields:
        condition["leftValue"] = fields["leftValue"]

    if "rightValue" in fields:
        operation = fields.get("operation") or (
            (condition.get("operator") or {}).get("operation")
        )
        operator = _operator_map(str(operation or "equals"), condition.get("operator"))
        condition["operator"] = operator
        condition["rightValue"] = _coerce(fields["rightValue"], operator["type"])

    if "operation" in fields:
        operator = _operator_map(fields["operation"], condition.get("operator"))
        condition["operator"] = operator
        if "rightValue" in condition:
            condition["rightValue"] = _coerce(condition["rightValue"], operator["type"])

    container.setdefault("options", dict(_CONDITION_OPTIONS))
    container.setdefault("combinator", "and")

    # The version marker in the options is what makes n8n evaluate the
    # condition at all.
    options = container.get("options")
    if not isinstance(options, dict):
        options = dict(_CONDITION_OPTIONS)
        container["options"] = options
    options["version"] = condition_version_for(node_version)
    options.setdefault("typeValidation", _CONDITION_OPTIONS["typeValidation"])
    options.setdefault("caseSensitive", _CONDITION_OPTIONS["caseSensitive"])
    options.setdefault("leftValue", _CONDITION_OPTIONS["leftValue"])

    params.setdefault("looseTypeValidation", False)
    params.setdefault("options", {})

    return params


def build_filter_params(
    fields: Dict[str, Any],
    existing: Dict[str, Any] | None = None,
    node_version: Any = 2.4,
) -> Dict[str, Any]:
    """
    Parameters for a `filter` node in the n8n 2.x shape.
    """
    params: Dict[str, Any] = dict(existing or {})

    container = params.get("conditions")
    if not isinstance(container, dict):
        container = {}
        params["conditions"] = container

    condition = _first_condition(params)

    if "leftValue" in fields:
        condition["leftValue"] = fields["leftValue"]

    if "rightValue" in fields:
        operator = condition.get("operator") or {"type": "boolean", "operation": "equals"}
        condition["operator"] = operator
        condition["rightValue"] = _coerce(fields["rightValue"], operator.get("type", "boolean"))

    options = container.get("options")
    if not isinstance(options, dict):
        options = dict(_CONDITION_OPTIONS)
        container["options"] = options
    options["version"] = condition_version_for(node_version)
    options.setdefault("typeValidation", _CONDITION_OPTIONS["typeValidation"])

    return params


def build_switch_params(fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Parameters for a `switch` node in the n8n 2.x shape.

    `rules` is a JSON string in the UI, so it is parsed and stored as the
    object n8n expects.
    """
    params: Dict[str, Any] = dict(existing or {})

    if "mode" in fields:
        params["mode"] = fields["mode"]

    if "numberOutputs" in fields:
        try:
            params["numberOutputs"] = int(float(fields["numberOutputs"]))
        except (TypeError, ValueError):
            params["numberOutputs"] = fields["numberOutputs"]

    if "rules" in fields:
        raw = fields["rules"]
        if isinstance(raw, str):
            try:
                params["rules"] = json.loads(raw) if raw.strip() else {"values": []}
            except json.JSONDecodeError:
                # Keep the text so the user can see and fix it; n8n will
                # report the invalid value itself.
                params["rules"] = raw
        else:
            params["rules"] = raw

    return params


def build_set_params(fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Parameters for a `set` node in the n8n 2.x shape.

    n8n 3.x expects `assignments.assignments[]`; the old flat
    `values` key is what breaks it.

    The dialog collects the assignments in a single field, named
    `rawJson`, and it holds a JSON list of `{name, value, type}` objects.
    """
    params: Dict[str, Any] = dict(existing or {})

    if "mode" in fields:
        params["mode"] = fields["mode"]

    raw = fields.get("rawJson")
    if raw is None:
        raw = fields.get("assignments")
    if raw is None:
        raw = fields.get("values")

    if raw is None:
        return params

    assignments: List[Dict[str, Any]] = []

    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            params["assignments"] = {"assignments": []}
            params.pop("values", None)
            return params
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            # Keep the text so the user can see and fix it; n8n will
            # report the invalid value itself.
            params["rawJson"] = raw
            return params
        raw = parsed
        # The text the user typed is kept, so opening the node again
        # shows the same text instead of a reformatted copy of it.
        params["rawJson"] = text

    if isinstance(raw, dict):
        raw = raw.get("assignments") or raw.get("values") or []

    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                assignments.append(item)
            elif isinstance(item, str):
                assignments.append({"name": item, "value": "", "type": "string"})

    params["assignments"] = {"assignments": assignments}
    # The old keys confuse n8n when they are present.
    params.pop("values", None)

    return params


def build_code_params(fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Parameters for a `code` node in the n8n 2.x shape.

    n8n reads the script from `jsCode` or from `pythonCode`, depending on
    the language. The add-on collects a single "Source Code" field, so
    without this the script is written to `parameters.code`, which n8n
    ignores and the node runs empty.
    """
    params: Dict[str, Any] = dict(existing or {})

    source = fields.get("code")
    if source is None:
        source = fields.get("jsCode")
    if source is None:
        source = fields.get("pythonCode")

    if source is None:
        return params

    language = fields.get("language") or params.get("language") or "javaScript"
    is_python = str(language).lower() in ("python", "py", "python3")

    if is_python:
        params["language"] = "python"
        params["pythonCode"] = source
        params.pop("jsCode", None)
    else:
        params["language"] = "javaScript"
        params["jsCode"] = source
        params.pop("pythonCode", None)

    # The flat key confuses n8n when both are present.
    params.pop("code", None)

    return params


def build_schedule_params(fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Parameters for a schedule trigger node in the n8n 2.x shape.

    The interval lives in `rule.interval[0]`.
    """
    return build_schedule_trigger_params(
        interval_type=fields.get("interval_type", "hours"),
        interval_value=fields.get("interval_value", 1),
        existing=existing,
    )


def build_flat_params(fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Parameters for a node type that keeps its values in plain keys.

    This is what every node type without a nested shape needs: the value
    the user typed replaces the one that was there. Without this, opening
    a node, changing a field and saving left the old value in place and
    the node came back with its default.
    """
    params: Dict[str, Any] = dict(existing or {})
    for key, value in fields.items():
        params[key] = value
    return params


NODE_BUILDERS = {
    "n8n-nodes-base.if": build_if_params,
    "n8n-nodes-base.filter": build_filter_params,
    "n8n-nodes-base.switch": build_switch_params,
    "n8n-nodes-base.set": build_set_params,
    "n8n-nodes-base.code": build_code_params,
    "n8n-nodes-base.scheduleTrigger": build_schedule_params,
}


def build_nested_parameters(
    node_type: str,
    fields: Dict[str, Any],
    existing: Dict[str, Any] | None = None,
    node_version: Any = 2.4,
) -> Dict[str, Any]:
    """
    Apply the nested builder of `node_type`, if it has one. Node types
    without one keep their parameters untouched.
    """
    builder = NODE_BUILDERS.get(node_type)
    if builder is None:
        # A node type with plain keys: the value the user typed is the
        # value that is saved.
        return build_flat_params(fields, existing)
    if builder in (build_if_params, build_filter_params):
        return builder(fields, existing, node_version)
    return builder(fields, existing)
