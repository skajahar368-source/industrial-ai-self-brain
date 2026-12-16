from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MACHINE_REGISTRY_PATH = Path("data/machine_registry.csv")
COMPONENT_REGISTRY_PATH = Path("data/component_registry.csv")
SPARE_PARTS_PATH = Path("data/spare_parts.csv")

MACHINE_FIELDS = ["machine_id", "machine_name", "machine_type", "location", "status", "commissioned_date", "notes"]
COMPONENT_FIELDS = ["component_id", "machine_id", "spare_id", "component_name", "status", "installed_date", "notes"]
MACHINE_STATUSES = {"active", "inactive", "decommissioned", "maintenance"}
COMPONENT_STATUSES = {"active", "removed", "under_repair", "scrapped"}


def _read(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _append(path: Path, fields: list[str], record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if needs_header:
            writer.writeheader()
        writer.writerow({field: record.get(field, "") for field in fields})


def register_machine(payload: dict[str, Any]) -> dict[str, Any]:
    machine_id = str(payload.get("machine_id", "")).strip()
    machine_name = str(payload.get("machine_name", "")).strip()
    machine_type = str(payload.get("machine_type", "")).strip()
    status = str(payload.get("status", "active")).strip().lower()
    if not machine_id or not machine_name or not machine_type:
        raise ValueError("machine_id, machine_name and machine_type are required")
    if status not in MACHINE_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(MACHINE_STATUSES))}")
    machines = _read(MACHINE_REGISTRY_PATH)
    if any(row["machine_id"] == machine_id for row in machines):
        raise ValueError(f"machine_id already exists: {machine_id}")
    machine = {
        "machine_id": machine_id,
        "machine_name": machine_name,
        "machine_type": machine_type,
        "location": str(payload.get("location", "")).strip(),
        "status": status,
        "commissioned_date": str(payload.get("commissioned_date", "")).strip(),
        "notes": str(payload.get("notes", "")).strip(),
    }
    _append(MACHINE_REGISTRY_PATH, MACHINE_FIELDS, machine)
    return {"status": "registered", "machine": machine}


def list_machines(status: str | None = None) -> list[dict[str, str]]:
    rows = _read(MACHINE_REGISTRY_PATH)
    return [row for row in rows if not status or row["status"] == status]


def register_component(payload: dict[str, Any]) -> dict[str, Any]:
    component_id = str(payload.get("component_id", "")).strip()
    machine_id = str(payload.get("machine_id", "")).strip()
    component_name = str(payload.get("component_name", "")).strip()
    spare_id = str(payload.get("spare_id", "")).strip()
    status = str(payload.get("status", "active")).strip().lower()
    if not component_id or not machine_id or not component_name:
        raise ValueError("component_id, machine_id and component_name are required")
    if status not in COMPONENT_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(COMPONENT_STATUSES))}")
    if not any(row["machine_id"] == machine_id for row in _read(MACHINE_REGISTRY_PATH)):
        raise ValueError(f"machine_id is not registered: {machine_id}")
    if spare_id and not any(row.get("spare_id") == spare_id for row in _read(SPARE_PARTS_PATH)):
        raise ValueError(f"spare_id is not present in spare-parts inventory: {spare_id}")
    components = _read(COMPONENT_REGISTRY_PATH)
    if any(row["component_id"] == component_id for row in components):
        raise ValueError(f"component_id already exists: {component_id}")
    component = {
        "component_id": component_id,
        "machine_id": machine_id,
        "spare_id": spare_id,
        "component_name": component_name,
        "status": status,
        "installed_date": str(payload.get("installed_date", "")).strip(),
        "notes": str(payload.get("notes", "")).strip(),
    }
    _append(COMPONENT_REGISTRY_PATH, COMPONENT_FIELDS, component)
    return {"status": "registered", "component": component}


def list_components(machine_id: str | None = None, status: str | None = None) -> list[dict[str, str]]:
    rows = _read(COMPONENT_REGISTRY_PATH)
    if machine_id:
        rows = [row for row in rows if row["machine_id"] == machine_id]
    if status:
        rows = [row for row in rows if row["status"] == status]
    return rows


COMPONENT_LIFECYCLE_PATH = Path("data/component_lifecycle_events.csv")
LIFECYCLE_FIELDS = [
    "event_id", "component_id", "machine_id", "action", "timestamp",
    "from_status", "to_status", "replacement_component_id", "notes",
]
LIFECYCLE_TRANSITIONS = {
    "remove": {"active": "removed"},
    "send_to_repair": {"active": "under_repair"},
    "return_to_service": {"under_repair": "active"},
    "scrap": {"removed": "scrapped", "under_repair": "scrapped"},
    "replace": {"active": "removed"},
}


def _write_registry(rows: list[dict[str, str]]) -> None:
    COMPONENT_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = COMPONENT_REGISTRY_PATH.with_suffix(".csv.tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COMPONENT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(COMPONENT_REGISTRY_PATH)


def transition_component(payload: dict[str, Any]) -> dict[str, Any]:
    """Apply an auditable component lifecycle transition; replacement creates a new instance."""
    component_id = str(payload.get("component_id", "")).strip()
    action = str(payload.get("action", "")).strip().lower()
    timestamp_value = str(payload.get("timestamp", "")).strip()
    notes = str(payload.get("notes", "")).strip()
    if not component_id:
        raise ValueError("component_id is required")
    if action not in LIFECYCLE_TRANSITIONS:
        raise ValueError(f"action must be one of: {', '.join(sorted(LIFECYCLE_TRANSITIONS))}")
    if not timestamp_value:
        raise ValueError("timestamp is required")
    try:
        timestamp = datetime.fromisoformat(timestamp_value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be a valid ISO-8601 datetime") from exc
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    timestamp = timestamp.astimezone(timezone.utc).isoformat()

    rows = _read(COMPONENT_REGISTRY_PATH)
    matches = [row for row in rows if row["component_id"] == component_id]
    if not matches:
        raise ValueError(f"component_id is not registered: {component_id}")
    current = matches[0]
    from_status = current["status"]
    to_status = LIFECYCLE_TRANSITIONS[action].get(from_status)
    if not to_status:
        raise ValueError(f"action {action} is not allowed from status {from_status}")

    replacement_id = ""
    replacement_payload = payload.get("replacement_component")
    if action == "replace":
        if not isinstance(replacement_payload, dict):
            raise ValueError("replacement_component object is required for replace action")
        replacement_payload = dict(replacement_payload)
        replacement_payload["machine_id"] = current["machine_id"]
        replacement_payload.setdefault("installed_date", timestamp[:10])
        replacement_payload["status"] = "active"
        replacement_id = str(replacement_payload.get("component_id", "")).strip()
        if not replacement_id:
            raise ValueError("replacement_component.component_id is required")
        if any(row["component_id"] == replacement_id for row in rows):
            raise ValueError(f"component_id already exists: {replacement_id}")
        spare_id = str(replacement_payload.get("spare_id", "")).strip()
        if spare_id and not any(row.get("spare_id") == spare_id for row in _read(SPARE_PARTS_PATH)):
            raise ValueError(f"spare_id is not present in spare-parts inventory: {spare_id}")
        replacement_name = str(replacement_payload.get("component_name", "")).strip()
        if not replacement_name:
            raise ValueError("replacement_component.component_name is required")
        new_component = {
            "component_id": replacement_id,
            "machine_id": current["machine_id"],
            "spare_id": spare_id,
            "component_name": replacement_name,
            "status": "active",
            "installed_date": str(replacement_payload.get("installed_date", timestamp[:10])).strip(),
            "notes": str(replacement_payload.get("notes", "")).strip(),
        }
        rows.append(new_component)

    lifecycle_path = COMPONENT_LIFECYCLE_PATH
    lifecycle_path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "event_id": str(payload.get("event_id", "")).strip() or f"{component_id}-{action}-{timestamp}",
        "component_id": component_id,
        "machine_id": current["machine_id"],
        "action": action,
        "timestamp": timestamp,
        "from_status": from_status,
        "to_status": to_status,
        "replacement_component_id": replacement_id,
        "notes": notes,
    }
    existing = _read(lifecycle_path)
    if any(row["event_id"] == event["event_id"] for row in existing):
        raise ValueError(f"lifecycle event_id already exists: {event['event_id']}")
    current["status"] = to_status
    _write_registry(rows)
    _append(lifecycle_path, LIFECYCLE_FIELDS, event)
    return {
        "status": "transitioned",
        "component": current,
        "replacement_component": next((row for row in rows if row["component_id"] == replacement_id), None) if replacement_id else None,
        "lifecycle_event": event,
    }


def list_component_lifecycle_events(component_id: str | None = None) -> list[dict[str, str]]:
    rows = _read(COMPONENT_LIFECYCLE_PATH)
    if component_id:
        rows = [row for row in rows if row["component_id"] == component_id or row["replacement_component_id"] == component_id]
    rows.sort(key=lambda row: row.get("timestamp", ""), reverse=True)
    return rows
