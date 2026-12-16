import pytest

from ml import maintenance_events as store


def event(**overrides):
    payload = {
        "event_id": "EVT-001",
        "timestamp": "2026-12-16T08:30:00+05:30",
        "machine_id": "M-001",
        "event_type": "breakdown",
        "component_id": "",
        "component_name": "Cooling fan",
        "fault_code": "HIGH_TEMP",
        "failure_cause": "Airflow restriction",
        "corrective_action": "Cleaned filter and replaced fan",
        "downtime_minutes": 42,
        "evidence": "Inspection and temperature trend",
        "outcome_verified": True,
        "verification_notes": "Temperature stable during monitored test run",
    }
    payload.update(overrides)
    return payload


def test_records_event_and_normalizes_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    result = store.record_maintenance_event(event())
    assert result["status"] == "recorded"
    assert result["event"]["timestamp"] == "2026-12-16T03:00:00+00:00"
    assert store.list_maintenance_events()[0]["event_id"] == "EVT-001"


def test_rejects_duplicate_event_id(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    store.record_maintenance_event(event())
    try:
        store.record_maintenance_event(event())
        assert False, "duplicate event should be rejected"
    except ValueError as exc:
        assert "already exists" in str(exc)


def test_requires_verification_notes_for_verified_outcome(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    with pytest.raises(ValueError, match="verification_notes"):
        store.record_maintenance_event(event(verification_notes=""))


def test_rejects_negative_downtime(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    try:
        store.record_maintenance_event(event(downtime_minutes=-1))
        assert False, "negative downtime should be rejected"
    except ValueError as exc:
        assert "non-negative" in str(exc)


def test_filters_events_by_machine_and_validates_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    store.record_maintenance_event(event())
    store.record_maintenance_event(event(event_id="EVT-002", machine_id="M-002"))
    assert len(store.list_maintenance_events(machine_id="M-001")) == 1
    try:
        store.list_maintenance_events(limit=0)
        assert False, "zero limit should be rejected"
    except ValueError as exc:
        assert "between 1 and 1000" in str(exc)


def test_rejects_unregistered_machine(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    with pytest.raises(ValueError, match="machine_id is not registered"):
        store.record_maintenance_event(event(machine_id="M-UNKNOWN", component_id=""))


def test_rejects_component_from_different_machine(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MAINTENANCE_EVENTS_PATH", tmp_path / "events.csv")
    with pytest.raises(ValueError, match="does not belong"):
        store.record_maintenance_event(event(machine_id="M-002", component_id="CMP-M001-SP005"))
