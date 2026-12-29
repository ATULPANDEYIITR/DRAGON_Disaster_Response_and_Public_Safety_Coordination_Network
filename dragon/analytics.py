"""Derived operational summaries for the local DRAGON workspace.

Metrics describe records entered in this application. They do not verify field
conditions, incident severity, responder availability, or task completion.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .store import INCIDENT_CATEGORIES, INCIDENT_STATUSES, PRIORITIES, RESOURCE_KINDS, RESOURCE_STATUSES, TASK_STATUSES


def _counts(records: list[dict[str, Any]], field: str, choices: tuple[str, ...]) -> list[dict[str, Any]]:
    counts = Counter(record[field] for record in records)
    return [{"label": choice, "count": counts.get(choice, 0)} for choice in choices]


def _task_summary(task: dict[str, Any], incident_titles: dict[str, str]) -> dict[str, Any]:
    return {
        "id": task["id"],
        "title": task["title"],
        "incident_title": incident_titles.get(task["incident_id"], "Incident record unavailable"),
        "assignee": task["assignee"],
        "priority": task["priority"],
        "status": task["status"],
        "due_date": task["due_date"],
    }


def build_analytics(state: dict[str, Any], *, as_of: date | None = None) -> dict[str, Any]:
    """Calculate summaries from a state snapshot using UTC calendar dates."""
    if not isinstance(state, dict):
        raise ValueError("Analytics state must be an object.")
    incidents = state.get("incidents", [])
    resources = state.get("resources", [])
    tasks = state.get("tasks", [])
    today = as_of or datetime.now(timezone.utc).date()
    next_week = today + timedelta(days=7)
    incident_titles = {item["id"]: item["title"] for item in incidents}
    incomplete = [item for item in tasks if item["status"] != "Completed"]
    overdue = [item for item in incomplete if item["due_date"] and date.fromisoformat(item["due_date"]) < today]
    due_today = [item for item in incomplete if item["due_date"] == today.isoformat()]
    due_soon = [item for item in incomplete if item["due_date"] and today < date.fromisoformat(item["due_date"]) <= next_week]
    open_incidents = [item for item in incidents if item["status"] != "Resolved"]
    critical = [item for item in open_incidents if item["priority"] == "P1"]
    available = [item for item in resources if item["status"] == "Available"]
    completed = [item for item in tasks if item["status"] == "Completed"]
    active_blocked = [item for item in tasks if item["status"] in ("Active", "Blocked")]

    workload: dict[str, dict[str, Any]] = {}
    overdue_ids = {item["id"] for item in overdue}
    for task in incomplete:
        row = workload.setdefault(task["assignee"], {
            "assignee": task["assignee"], "open_tasks": 0,
            "overdue_tasks": 0, "active_or_blocked": 0,
        })
        row["open_tasks"] += 1
        row["overdue_tasks"] += int(task["id"] in overdue_ids)
        row["active_or_blocked"] += int(task["status"] in ("Active", "Blocked"))

    return {
        "as_of": today.isoformat(),
        "totals": {
            "incidents": len(incidents), "resources": len(resources), "tasks": len(tasks),
            "open_incidents": len(open_incidents), "critical_incidents": len(critical),
            "available_resources": len(available), "overdue_tasks": len(overdue),
            "due_today_tasks": len(due_today), "due_next_7_days": len(due_soon),
            "completed_tasks": len(completed), "active_or_blocked_tasks": len(active_blocked),
        },
        "summary": {
            "open_incidents": len(open_incidents), "critical_incidents": len(critical),
            "overdue_tasks": len(overdue), "due_today_tasks": len(due_today),
            "due_next_7_days": len(due_soon),
            "task_completion_rate": round(len(completed) * 100 / len(tasks)) if tasks else 0,
            "resource_availability_rate": round(len(available) * 100 / len(resources)) if resources else 0,
        },
        "incident_status": _counts(incidents, "status", INCIDENT_STATUSES),
        "incident_priority": _counts(incidents, "priority", PRIORITIES),
        "incident_category": _counts(incidents, "category", INCIDENT_CATEGORIES),
        "resource_status": _counts(resources, "status", RESOURCE_STATUSES),
        "resource_kind": _counts(resources, "kind", RESOURCE_KINDS),
        "task_status": _counts(tasks, "status", TASK_STATUSES),
        "workload": sorted(workload.values(), key=lambda item: (-item["open_tasks"], item["assignee"].casefold()))[:8],
        "overdue_items": [_task_summary(item, incident_titles) for item in overdue[:8]],
        "upcoming_items": [
            _task_summary(item, incident_titles)
            for item in sorted(due_today + due_soon, key=lambda item: (item["due_date"], item["title"].casefold()))[:8]
        ],
        "notes": {
            "date_basis": "UTC calendar date",
            "data_basis": "records stored in this local workspace",
            "operational_warning": "Derived metrics are not independent verification of field conditions or resource availability.",
        },
    }
