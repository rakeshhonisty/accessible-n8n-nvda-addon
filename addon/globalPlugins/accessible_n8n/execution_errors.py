# -*- coding: utf-8 -*-
"""
Extracts human-readable error information from an n8n execution.

n8n puts the failure in two places:
- `data.resultData.error` - the error that stopped the whole execution
- `data.resultData.runData[<node>][n].error` - the error of one node run

The message is the part a person needs. The stack trace is noise for a
screen reader user: it is a wall of file paths that cannot be acted on.
This module picks out the useful part and keeps the stack available but
separated, so the UI can show it on demand.
"""

from typing import Any, Dict, List, Optional, Tuple

# Errors that are really "the previous node failed", not a fault of this node.
_CHAINING_ERRORS = (
    "n8n caused an error",
    "workflow could not be executed",
    "executable sub-workflow",
    "last node executed",
)


def _clean(text: Any) -> str:
    if text is None:
        return ""
    return str(text).strip()


def extract_error_message(error: Any) -> str:
    """
    Return the single most useful sentence about an error.

    n8n wraps errors in a `WrappedExecutionError` whose message is often
    something like "Credentials not found" or "Texto vazio [line 3]".
    """
    if not isinstance(error, dict):
        return _clean(error)

    message = _clean(error.get("message"))
    name = _clean(error.get("name"))

    if message and name and name != "NodeOperationError":
        # "WrappedExecutionError: Texto vazio [line 3]" reads better as
        # "Texto vazio [line 3]" - the wrapper name is noise.
        if message.startswith(name + ":"):
            message = message[len(name) + 1:].strip()

    if not message:
        message = _clean(error.get("description"))

    if not message:
        return name or "Unknown error"

    line = error.get("lineNumber")
    if line and "[line" not in message:
        message = f"{message} (line {line})"

    return message


def find_failed_nodes(execution: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Return one entry per node that failed, with the node name, the message
    and where in the chain it happened.
    """
    result_data = (execution.get("data") or {}).get("resultData") or {}
    run_data = result_data.get("runData") or {}

    failed: List[Dict[str, Any]] = []

    for node_name, runs in run_data.items():
        if not isinstance(runs, list):
            continue
        for run in runs:
            if not isinstance(run, dict):
                continue
            error = run.get("error")
            if not error:
                continue

            entry = {
                "node": node_name,
                "message": extract_error_message(error),
                "name": _clean(error.get("name")),
                "line": error.get("lineNumber"),
                "previous_node": None,
            }

            source = run.get("source")
            if isinstance(source, list) and source:
                first = source[0]
                if isinstance(first, dict):
                    entry["previous_node"] = first.get("previousNode")

            failed.append(entry)

    return failed


def summarize_execution(execution: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build the summary the add-on announces when an execution is opened and
    when a list of executions is read out.
    """
    result_data = (execution.get("data") or {}).get("resultData") or {}
    run_data = result_data.get("runData") or {}

    failed = find_failed_nodes(execution)
    top_level = result_data.get("error")
    status = _clean(execution.get("status")).lower()

    summary: Dict[str, Any] = {
        "status": status,
        "finished": bool(execution.get("finished")),
        "nodes_run": len(run_data),
        "failed_nodes": failed,
        "error_message": "",
        "headline": "",
    }

    if failed:
        first = failed[0]
        summary["error_message"] = first["message"]
        summary["headline"] = f"Failed at node '{first['node']}': {first['message']}"
        if len(failed) > 1:
            summary["headline"] += f" ({len(failed)} nodes failed)"
    elif top_level:
        summary["error_message"] = extract_error_message(top_level)
        summary["headline"] = f"Execution failed: {summary['error_message']}"
    elif status == "success":
        summary["headline"] = f"Execution succeeded, {len(run_data)} node{'s' if len(run_data) != 1 else ''} ran."
    elif status in ("running", "waiting"):
        summary["headline"] = "Execution is still running."
    elif status == "canceled":
        summary["headline"] = "Execution was cancelled."
    else:
        summary["headline"] = f"Execution status: {status or 'unknown'}."

    return summary


def describe_failure(execution: Dict[str, Any]) -> str:
    """
    A single sentence, ready to be spoken by a screen reader.
    """
    summary = summarize_execution(execution)
    parts = [summary["headline"]]

    for entry in summary["failed_nodes"]:
        if entry.get("previous_node"):
            parts.append(
                f"Node '{entry['node']}' failed after '{entry['previous_node']}'."
            )
    return " ".join(p for p in parts if p)


def error_stack(error: Any) -> str:
    """The raw stack trace, kept for the 'copy details' action."""
    if isinstance(error, dict):
        return _clean(error.get("stack"))
    return ""
