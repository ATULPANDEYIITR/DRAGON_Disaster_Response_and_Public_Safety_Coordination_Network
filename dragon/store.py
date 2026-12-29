"""Validated, file-backed application state for DRAGON."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA_VERSION = 1
INCIDENT_CATEGORIES = ("Weather", "Fire", "Flood", "Medical", "Infrastructure", "Hazardous materials", "Other")
PRIORITIES = ("P1", "P2", "P3", "P4")
INCIDENT_STATUSES = ("Open", "Monitoring", "Contained", "Resolved")
RESOURCE_KINDS = ("Team", "Vehicle", "Equipment", "Supply", "Facility")
RESOURCE_STATUSES = ("Available", "Assigned", "Out of service")
TASK_STATUSES = ("Planned", "Active", "Blocked", "Completed")


class ValidationError(ValueError):
    """Raised when an API payload violates the domain contract."""


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _text(value: Any, field: str, minimum: int, maximum: int, *, optional: bool = False) -> str:
    if value is None and optional:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text.")
    cleaned = value.strip()
    if len(cleaned) < minimum:
        raise ValidationError(f"{field} must contain at least {minimum} characters.")
    if len(cleaned) > maximum:
        raise ValidationError(f"{field} must be at most {maximum} characters.")
    if any(ord(character) < 32 and character not in "\t" for character in cleaned):
        raise ValidationError(f"{field} contains unsupported control characters.")
    return cleaned


def _choice(value: Any, field: str, choices: tuple[str, ...], default: str) -> str:
    selected = default if value is None else value
    if not isinstance(selected, str) or selected not in choices:
        raise ValidationError(f"{field} must be one of: {', '.join(choices)}.")
    return selected


def _keys(payload: dict[str, Any], allowed: set[str]) -> None:
    unexpected = set(payload) - allowed
    if unexpected:
        raise ValidationError("Unexpected field(s): " + ", ".join(sorted(unexpected)))


class DataStore:
    """Thread-safe JSON store. Writes are atomic and failed writes are rolled back."""

    def __init__(self, state_path: str | Path):
        self.path = Path(state_path)
        self._lock = threading.RLock()
        self._state = self._load()

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "incidents": [], "resources": [], "tasks": [], "activity": []}

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty_state()
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("The DRAGON state file cannot be read. Restore a valid backup; it was not changed.") from exc
        if not isinstance(loaded, dict) or type(loaded.get("schema_version")) is not int or loaded.get("schema_version") != SCHEMA_VERSION:
            raise RuntimeError("Unsupported or invalid DRAGON state schema. The state file was not changed.")
        expected_top_level = {"schema_version", "incidents", "resources", "tasks", "activity"}
        if set(loaded) != expected_top_level:
            raise RuntimeError("Invalid DRAGON state: unexpected top-level fields. The state file was not changed.")
        for key in ("incidents", "resources", "tasks", "activity"):
            if not isinstance(loaded.get(key), list):
                raise RuntimeError(f"Invalid DRAGON state: '{key}' must be a list. The state file was not changed.")
        self._validate_loaded_state(loaded)
        return loaded

    @staticmethod
    def _validate_loaded_state(state: dict[str, Any]) -> None:
        """Validate persisted records before any API or dashboard code can consume them."""
        schemas = {
            "incidents": {
                "fields": {"id", "title", "location", "category", "priority", "status", "summary", "created_at", "updated_at"},
                "text": {"title": (3, 120), "location": (2, 120), "summary": (0, 600)},
                "choices": {
                    "category": INCIDENT_CATEGORIES,
                    "priority": PRIORITIES,
                    "status": INCIDENT_STATUSES,
                },
            },
            "resources": {
                "fields": {"id", "name", "kind", "status", "location", "notes", "created_at", "updated_at"},
                "text": {"name": (2, 100), "location": (2, 120), "notes": (0, 300)},
                "choices": {
                    "kind": RESOURCE_KINDS,
                    "status": RESOURCE_STATUSES,
                },
            },
            "tasks": {
                "fields": {"id", "title", "incident_id", "assignee", "priority", "status", "due_date", "created_at", "updated_at"},
                "text": {"title": (3, 120), "assignee": (2, 80)},
                "choices": {
                    "priority": PRIORITIES,
                    "status": TASK_STATUSES,
                },
            },
            "activity": {
                "fields": {"id", "timestamp", "action", "detail", "entity_type", "entity_id"},
                "text": {"action": (1, 80), "detail": (1, 300)},
                "choices": {"entity_type": ("incident", "resource", "task")},
            },
        }
        identifiers: set[str] = set()
        incident_ids: set[str] = set()
        collection_ids: dict[str, set[str]] = {
            "incidents": set(),
            "resources": set(),
            "tasks": set(),
        }

        def invalid(collection: str) -> None:
            raise RuntimeError(
                f"Invalid DRAGON state: malformed '{collection}' records or relationships. "
                "The state file was not changed."
            )

        def validate_id(value: Any, collection: str) -> str:
            if not isinstance(value, str):
                invalid(collection)
            try:
                canonical = str(uuid.UUID(value))
            except (ValueError, AttributeError):
                invalid(collection)
            if canonical != value or value in identifiers:
                invalid(collection)
            identifiers.add(value)
            return value

        def validate_timestamp(value: Any, collection: str) -> None:
            if not isinstance(value, str):
                invalid(collection)
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                invalid(collection)
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                invalid(collection)

        for collection, schema in schemas.items():
            expected_fields = schema["fields"]
            for record in state[collection]:
                if not isinstance(record, dict) or set(record) != expected_fields:
                    invalid(collection)
                record_id = validate_id(record.get("id"), collection)
                if collection in collection_ids:
                    collection_ids[collection].add(record_id)
                for field, bounds in schema["text"].items():
                    value = record.get(field)
                    if not isinstance(value, str):
                        invalid(collection)
                    try:
                        cleaned = _text(value, field, bounds[0], bounds[1])
                    except ValidationError:
                        invalid(collection)
                    if cleaned != value:
                        invalid(collection)
                for field, choices in schema["choices"].items():
                    value = record.get(field)
                    if not isinstance(value, str) or value not in choices:
                        invalid(collection)
                if collection == "incidents":
                    incident_ids.add(record_id)
                if collection == "tasks":
                    incident_id = record.get("incident_id")
                    try:
                        canonical_incident_id = str(uuid.UUID(incident_id))
                    except (ValueError, TypeError, AttributeError):
                        invalid(collection)
                    if canonical_incident_id != incident_id:
                        invalid(collection)
                    due_date = record.get("due_date")
                    if not isinstance(due_date, str):
                        invalid(collection)
                    if due_date:
                        try:
                            parsed_due_date = date.fromisoformat(due_date)
                        except ValueError:
                            invalid(collection)
                        if parsed_due_date.isoformat() != due_date:
                            invalid(collection)
                timestamp_fields = ("timestamp",) if collection == "activity" else ("created_at", "updated_at")
                for field in timestamp_fields:
                    validate_timestamp(record.get(field), collection)

        for task in state["tasks"]:
            if task["incident_id"] not in incident_ids:
                invalid("tasks")
        entity_collections = {
            "incident": "incidents",
            "resource": "resources",
            "task": "tasks",
        }
        for activity in state["activity"]:
            entity_collection = entity_collections.get(activity["entity_type"])
            if entity_collection is None or activity["entity_id"] not in collection_ids[entity_collection]:
                invalid("activity")

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent,
                prefix=".dragon-state-", suffix=".tmp", delete=False
            ) as temporary:
                temporary_name = temporary.name
                json.dump(self._state, temporary, ensure_ascii=False, indent=2)
                temporary.write("\n")
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_name, self.path)
        except OSError:
            if temporary_name:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
            raise

    def _change(self, operation: Callable[[dict[str, Any]], Any]) -> Any:
        with self._lock:
            previous = copy.deepcopy(self._state)
            try:
                result = operation(self._state)
                self._persist()
            except Exception:
                self._state = previous
                raise
            return copy.deepcopy(result)

    @staticmethod
    def _activity(state: dict[str, Any], action: str, detail: str, entity_type: str, entity_id: str) -> None:
        state["activity"].insert(0, {
            "id": str(uuid.uuid4()),
            "timestamp": _timestamp(),
            "action": action,
            "detail": detail,
            "entity_type": entity_type,
            "entity_id": entity_id,
        })
        del state["activity"][100:]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._state)

    def list_records(self, collection: str) -> list[dict[str, Any]]:
        if collection not in ("incidents", "resources", "tasks", "activity"):
            raise KeyError(collection)
        with self._lock:
            return copy.deepcopy(self._state[collection])

    def dashboard(self) -> dict[str, Any]:
        with self._lock:
            incidents = self._state["incidents"]
            resources = self._state["resources"]
            tasks = self._state["tasks"]
            today = _timestamp()[:10]
            return {
                "open_incidents": sum(item["status"] != "Resolved" for item in incidents),
                "critical_incidents": sum(item["priority"] == "P1" and item["status"] != "Resolved" for item in incidents),
                "available_resources": sum(item["status"] == "Available" for item in resources),
                "active_tasks": sum(item["status"] in ("Active", "Blocked") for item in tasks),
                "resolved_today": sum(item["status"] == "Resolved" and item["updated_at"].startswith(today) for item in incidents),
                "incident_count": len(incidents),
                "resource_count": len(resources),
                "task_count": len(tasks),
                "recent_activity": copy.deepcopy(self._state["activity"][:8]),
                "incidents": copy.deepcopy(incidents),
                "resources": copy.deepcopy(resources),
                "tasks": copy.deepcopy(tasks),
            }

    def create_incident(self, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"title", "location", "category", "priority", "status", "summary"})
        now = _timestamp()
        record = {
            "id": str(uuid.uuid4()),
            "title": _text(payload.get("title"), "title", 3, 120),
            "location": _text(payload.get("location"), "location", 2, 120),
            "category": _choice(payload.get("category"), "category", INCIDENT_CATEGORIES, "Other"),
            "priority": _choice(payload.get("priority"), "priority", PRIORITIES, "P2"),
            "status": _choice(payload.get("status"), "status", INCIDENT_STATUSES, "Open"),
            "summary": _text(payload.get("summary", ""), "summary", 0, 600, optional=True),
            "created_at": now,
            "updated_at": now,
        }

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            state["incidents"].insert(0, record)
            self._activity(state, "Incident registered", record["title"], "incident", record["id"])
            return record

        return self._change(apply)

    def update_incident(self, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"status", "priority", "summary"})
        if not payload:
            raise ValidationError("Provide at least one field to update.")

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            record = next((item for item in state["incidents"] if item["id"] == record_id), None)
            if record is None:
                raise KeyError("Incident not found.")
            if "status" in payload:
                record["status"] = _choice(payload["status"], "status", INCIDENT_STATUSES, record["status"])
            if "priority" in payload:
                record["priority"] = _choice(payload["priority"], "priority", PRIORITIES, record["priority"])
            if "summary" in payload:
                record["summary"] = _text(payload["summary"], "summary", 0, 600, optional=True)
            record["updated_at"] = _timestamp()
            self._activity(state, "Incident updated", record["title"] + " · " + record["status"], "incident", record_id)
            return record

        return self._change(apply)

    def create_resource(self, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"name", "kind", "status", "location", "notes"})
        now = _timestamp()
        record = {
            "id": str(uuid.uuid4()),
            "name": _text(payload.get("name"), "name", 2, 100),
            "kind": _choice(payload.get("kind"), "kind", RESOURCE_KINDS, "Equipment"),
            "status": _choice(payload.get("status"), "status", RESOURCE_STATUSES, "Available"),
            "location": _text(payload.get("location"), "location", 2, 120),
            "notes": _text(payload.get("notes", ""), "notes", 0, 300, optional=True),
            "created_at": now,
            "updated_at": now,
        }

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            state["resources"].insert(0, record)
            self._activity(state, "Resource registered", record["name"] + " · " + record["status"], "resource", record["id"])
            return record

        return self._change(apply)

    def update_resource(self, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"status"})
        if not payload:
            raise ValidationError("Provide a status to update.")

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            record = next((item for item in state["resources"] if item["id"] == record_id), None)
            if record is None:
                raise KeyError("Resource not found.")
            record["status"] = _choice(payload.get("status"), "status", RESOURCE_STATUSES, record["status"])
            record["updated_at"] = _timestamp()
            self._activity(state, "Resource status changed", record["name"] + " · " + record["status"], "resource", record_id)
            return record

        return self._change(apply)

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"title", "incident_id", "assignee", "priority", "status", "due_date"})
        due_date = payload.get("due_date", "")
        if due_date is None:
            due_date = ""
        if not isinstance(due_date, str):
            raise ValidationError("due_date must use YYYY-MM-DD format.")
        if due_date:
            try:
                parsed_due_date = date.fromisoformat(due_date)
            except ValueError as exc:
                raise ValidationError("due_date must use YYYY-MM-DD format.") from exc
            if parsed_due_date.isoformat() != due_date:
                raise ValidationError("due_date must use YYYY-MM-DD format.")
        now = _timestamp()
        record = {
            "id": str(uuid.uuid4()),
            "title": _text(payload.get("title"), "title", 3, 120),
            "incident_id": _text(payload.get("incident_id"), "incident_id", 36, 36),
            "assignee": _text(payload.get("assignee"), "assignee", 2, 80),
            "priority": _choice(payload.get("priority"), "priority", PRIORITIES, "P2"),
            "status": _choice(payload.get("status"), "status", TASK_STATUSES, "Planned"),
            "due_date": due_date,
            "created_at": now,
            "updated_at": now,
        }

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            incident = next((item for item in state["incidents"] if item["id"] == record["incident_id"]), None)
            if incident is None:
                raise ValidationError("incident_id must reference an existing incident.")
            state["tasks"].insert(0, record)
            self._activity(state, "Task created", record["title"] + " · " + incident["title"], "task", record["id"])
            return record

        return self._change(apply)


    def update_task(self, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        _keys(payload, {"status"})
        if not payload:
            raise ValidationError("Provide a task status to update.")

        def apply(state: dict[str, Any]) -> dict[str, Any]:
            record = next((item for item in state["tasks"] if item["id"] == record_id), None)
            if record is None:
                raise KeyError("Task not found.")
            record["status"] = _choice(payload.get("status"), "status", TASK_STATUSES, record["status"])
            record["updated_at"] = _timestamp()
            self._activity(state, "Task status changed", record["title"] + " · " + record["status"], "task", record_id)
            return record

        return self._change(apply)
