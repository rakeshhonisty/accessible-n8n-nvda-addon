# -*- coding: utf-8 -*-
"""
Builds node parameters for node types whose n8n 2.x schema is not a flat
key/value map.

n8n 2.x moved the schedule trigger to a nested `rule` object and ignores the
old flat `interval_type` / `interval_value` keys. A workflow saved with the
old keys looks configured but never fires on time, because n8n reads
`rule.interval[0].field` and falls back to the default (every hour).
"""

from typing import Any, Dict

import json

try:
    from .nested_parameters import condition_version_for
except (ImportError, ValueError):
    try:
        from nested_parameters import condition_version_for
    except (ImportError, ValueError):
        def condition_version_for(node_version: Any) -> int:
            """
            The `conditions.options.version` value n8n expects for a node
            version: 2.4 wants 4, 2.3 wants 3, 2.2 wants 2, 2.1 wants 1.
            """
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

INTERVAL_FIELDS = {
    "hours": "hoursInterval",
    "minutes": "minutesInterval",
    "days": "daysInterval",
    "weeks": "weeksInterval",
    "months": "monthsInterval",
}


def build_schedule_trigger_params(
    interval_type: str = "hours",
    interval_value: Any = 1,
    existing: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Return the parameters for a schedule trigger node in the format n8n 2.x
    actually reads. Keeps any other parameter the node already had.
    """
    params: Dict[str, Any] = dict(existing or {})

    # Drop the flat legacy keys: n8n 2.x ignores them and they only confuse
    # whoever reads the workflow later.
    params.pop("interval_type", None)
    params.pop("interval_value", None)

    interval_type = (interval_type or "hours").strip()
    value = str(interval_value).strip() if interval_value not in (None, "") else "1"

    if interval_type == "cronExpression":
        params["rule"] = {"interval": [{"field": "cronExpression", "expression": value}]}
        return params

    key = INTERVAL_FIELDS.get(interval_type)
    if key is None:
        # Unknown type: keep whatever was there and do not invent one.
        params.setdefault("rule", {"interval": [{"field": "hours", "hoursInterval": 1}]})
        return params

    try:
        number = max(1, int(float(value)))
    except (TypeError, ValueError):
        # The value is not a number. Keeping it lets n8n report the
        # problem instead of the schedule silently going back to the
        # default and the user never knowing why.
        params["rule"] = {"interval": [{"field": interval_type, key: value}]}
        return params

    params["rule"] = {"interval": [{"field": interval_type, key: number}]}
    return params


def build_parameters(node_type: str, fields: Dict[str, Any], existing: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Apply the parameter builder for `node_type`, if it has one. Other node
    types keep the plain field values.
    """
    if node_type == "n8n-nodes-base.scheduleTrigger":
        return build_schedule_trigger_params(
            interval_type=fields.get("interval_type", "hours"),
            interval_value=fields.get("interval_value", 1),
            existing=existing,
        )
    return dict(existing or {})


def _needs_condition_v2(node: Dict[str, Any]) -> bool:
    """
    Does this condition node have to move to version 2?

    A node that says version 1 is read by the old code, which expects
    the condition in conditions.string[] with value1/value2. A node that
    carries the version 2 shape (conditions.conditions[0] with
    leftValue/rightValue) but still says version 1 is never compared, so
    it always takes the same branch. The version has to follow the
    parameters.
    """
    try:
        version = float(node.get("typeVersion", 1))
    except (TypeError, ValueError):
        version = 1.0
    if version >= 2.0:
        return False

    params = node.get("parameters") or {}
    container = params.get("conditions")
    if not isinstance(container, dict):
        return False

    # The old shape: conditions.string[] with value1/value2.
    if isinstance(container.get("string"), list):
        return False

    # The new shape without the version marker: conditions.conditions[0].
    conditions = container.get("conditions")
    if isinstance(conditions, list) and conditions:
        first = conditions[0]
        if isinstance(first, dict) and ("leftValue" in first or "rightValue" in first):
            return True

    return False


def normalize_workflow_parameters(nodes: Any) -> int:
    """
    Fix the parameters of every node in a workflow in place and return how
    many nodes were changed.

    This runs on every save, so a workflow that was created with the old
    flat `interval_type` / `interval_value` keys gets the `rule` n8n 2.x
    actually reads, instead of silently firing on the default schedule.

    The same happens for the condition nodes: when the add-on wrote the
    `if` fields flat (leftValue / rightValue at the top level), n8n kept
    using the value inside conditions.conditions[0]. Moving the flat
    values into the condition repairs those workflows too.
    """
    if not nodes:
        return 0

    changed = 0
    for node in nodes:
        if not isinstance(node, dict):
            continue
        node_type = node.get("type")
        params = node.get("parameters")
        if not isinstance(params, dict):
            continue

        before = json.dumps(params, sort_keys=True)

        if node_type == "n8n-nodes-base.scheduleTrigger":
            interval_type = params.get("interval_type")
            interval_value = params.get("interval_value")

            if interval_type is None and interval_value is None:
                # No legacy keys: the rule is already in the modern format.
                if "rule" not in params:
                    params["rule"] = {"interval": [{"field": "hours", "hoursInterval": 1}]}
                    changed += 1
                continue

            params_new = build_schedule_trigger_params(
                interval_type=interval_type or "hours",
                interval_value=interval_value if interval_value not in (None, "") else 1,
                existing=params,
            )
            node["parameters"] = params_new

        elif node_type in ("n8n-nodes-base.if", "n8n-nodes-base.filter"):
            # The version of the node decides the shape of the condition.
            # Version 1 keeps it in conditions.string[] with value1/value2
            # and the operation "equal"; version 2 keeps it in
            # conditions.conditions[0] with leftValue/rightValue and the
            # operation "equals". The parameters the add-on builds are
            # the version 2 shape, so a node that still says version 1
            # never compares anything and always takes the same branch.
            if _needs_condition_v2(node):
                node["typeVersion"] = 2.4

            # A flat leftValue / rightValue means the value never reached
            # the condition n8n reads.
            flat = {k: params[k] for k in ("leftValue", "rightValue", "operation") if k in params}
            if flat:
                container = params.get("conditions")
                conditions = (container or {}).get("conditions") if isinstance(container, dict) else None
                if conditions and isinstance(conditions, list) and conditions:
                    condition = conditions[0]
                    if isinstance(condition, dict):
                        if "leftValue" in flat:
                            condition["leftValue"] = flat["leftValue"]
                        if "rightValue" in flat:
                            condition["rightValue"] = flat["rightValue"]
                        if "operation" in flat:
                            op = condition.get("operator") or {}
                            op["operation"] = flat["operation"]
                            condition["operator"] = op
                for k in flat:
                    params.pop(k, None)

            # The version 2 condition needs its version marker, otherwise
            # n8n stores it but never compares it. The marker follows the
            # version of the node: 2.4 wants 4, 2.3 wants 3, and so on.
            container = params.get("conditions")
            if isinstance(container, dict):
                options = container.get("options")
                if not isinstance(options, dict):
                    options = {}
                    container["options"] = options
                wanted = condition_version_for(node.get("typeVersion", 2.4))
                if options.get("version") != wanted:
                    options["version"] = wanted
                options.setdefault("caseSensitive", True)
                options.setdefault("typeValidation", "strict")
                options.setdefault("leftValue", "")

        elif node_type == "n8n-nodes-base.code":
            # n8n reads the script from jsCode or pythonCode. A script
            # written to the flat `code` key is ignored and the node runs
            # empty.
            flat_code = params.get("code")
            if flat_code is not None:
                language = params.get("language") or "javaScript"
                is_python = str(language).lower() in ("python", "py", "python3")
                if is_python:
                    params["pythonCode"] = flat_code
                    params.pop("jsCode", None)
                else:
                    params["jsCode"] = flat_code
                    params.pop("pythonCode", None)
                params.pop("code", None)

        if json.dumps(node.get("parameters"), sort_keys=True) != before:
            changed += 1

    return changed
