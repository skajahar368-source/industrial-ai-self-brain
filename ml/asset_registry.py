from __future__ import annotations

import csv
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
