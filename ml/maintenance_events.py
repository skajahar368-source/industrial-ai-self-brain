from __future__ import annotations

import csv
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAINTENANCE_EVENTS_PATH = Path("data/maintenance_events.csv")
EVENT_FIELDS = [
    "event_id", "timestamp", "machine_id", "event_type", "component_id",
    "component_name", "fault_code", "failure_cause", "corrective_action",
    "downtime_minutes", "evidence", "outcome_verified", "verification_notes",
]
EVENT_TYPES = {"breakdown", "preventive", "inspection", "repair"}

from ml.asset_registry import list_components, list_machines


def _parse_timestamp(value: Any) -> str:
    if not value:
        raise ValueError("timestamp is required")
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be a valid ISO-8601 datetime") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value in (1, "1", "true", "True", "yes", "YES"):
        return True
    if value in (0, "0", "false", "False", "no", "NO", None, ""):
        return False
    raise ValueError("outcome_verified must be a boolean")


def record_maintenance_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and persist one maintenance event; verification is explicit."""
    event_id = str(payload.get("event_id", "")).strip()
    machine_id = str(payload.get("machine_id", "")).strip()
    event_type = str(payload.get("event_type", "")).strip().lower()
    if not event_id:
        raise ValueError("event_id is required")
    if not machine_id:
        raise ValueError("machine_id is required")
    if event_type not in EVENT_TYPES:
        raise ValueError(f"event_type must be one of: {', '.join(sorted(EVENT_TYPES))}")
    if not any(row["machine_id"] == machine_id for row in list_machines()):
        raise ValueError(f"machine_id is not registered: {machine_id}")
    component_id = str(payload.get("component_id", "")).strip()
    if component_id:
        matches = [row for row in list_components() if row["component_id"] == component_id]
        if not matches:
            raise ValueError(f"component_id is not registered: {component_id}")
        if matches[0]["machine_id"] != machine_id:
            raise ValueError(f"component_id {component_id} does not belong to machine_id {machine_id}")

    try:
        downtime = float(payload.get("downtime_minutes", 0))
    except (TypeError, ValueError) as exc:
        raise ValueError("downtime_minutes must be a non-negative number") from exc
    if not math.isfinite(downtime) or downtime < 0:
        raise ValueError("downtime_minutes must be a non-negative finite number")

    event = {
        "event_id": event_id,
        "timestamp": _parse_timestamp(payload.get("timestamp")),
        "machine_id": machine_id,
        "event_type": event_type,
        "component_id": component_id,
        "component_name": str(payload.get("component_name", "")).strip(),
        "fault_code": str(payload.get("fault_code", "")).strip(),
        "failure_cause": str(payload.get("failure_cause", "")).strip(),
        "corrective_action": str(payload.get("corrective_action", "")).strip(),
        "downtime_minutes": round(downtime, 2),
        "evidence": str(payload.get("evidence", "")).strip(),
        "outcome_verified": _as_bool(payload.get("outcome_verified", False)),
        "verification_notes": str(payload.get("verification_notes", "")).strip(),
    }
    if event["outcome_verified"] and not event["verification_notes"]:
        raise ValueError("verification_notes are required when outcome_verified is true")

    MAINTENANCE_EVENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if MAINTENANCE_EVENTS_PATH.exists():
        with MAINTENANCE_EVENTS_PATH.open("r", newline="", encoding="utf-8") as handle:
            existing = list(csv.DictReader(handle))
    if any(row.get("event_id") == event_id for row in existing):
        raise ValueError(f"event_id already exists: {event_id}")
    with MAINTENANCE_EVENTS_PATH.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=EVENT_FIELDS)
        if handle.tell() == 0:
            writer.writeheader()
        writer.writerow(event)
    return {"status": "recorded", "event": event}


def list_maintenance_events(machine_id: str | None = None, limit: int = 100, component_id: str | None = None) -> list[dict[str, Any]]:
    if limit < 1 or limit > 1000:
        raise ValueError("limit must be between 1 and 1000")
    if not MAINTENANCE_EVENTS_PATH.exists():
        return []
    with MAINTENANCE_EVENTS_PATH.open("r", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if machine_id:
        rows = [row for row in rows if row.get("machine_id") == machine_id]
    if component_id:
        rows = [row for row in rows if row.get("component_id") == component_id]
    rows.sort(key=lambda row: row.get("timestamp", ""), reverse=True)
    return rows[:limit]
