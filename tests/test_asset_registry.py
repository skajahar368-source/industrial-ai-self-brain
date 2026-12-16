import pytest

from ml import asset_registry as registry


def setup_registry(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "MACHINE_REGISTRY_PATH", tmp_path / "machines.csv")
    monkeypatch.setattr(registry, "COMPONENT_REGISTRY_PATH", tmp_path / "components.csv")
    monkeypatch.setattr(registry, "SPARE_PARTS_PATH", tmp_path / "spares.csv")
    monkeypatch.setattr(registry, "COMPONENT_LIFECYCLE_PATH", tmp_path / "lifecycle.csv")
    registry.SPARE_PARTS_PATH.write_text(
        "spare_id,part_name\nSP-001,Bearing 6204\nSP-005,Cooling Fan CF-24\n",
        encoding="utf-8",
    )


def machine(**overrides):
    data = {
        "machine_id": "M-TEST",
        "machine_name": "Test Motor",
        "machine_type": "Motor",
        "location": "Line 1",
        "status": "active",
    }
    data.update(overrides)
    return data


def component(**overrides):
    data = {
        "component_id": "CMP-TEST-001",
        "machine_id": "M-TEST",
        "spare_id": "SP-001",
        "component_name": "Bearing 6204",
        "status": "active",
    }
    data.update(overrides)
    return data


def test_registers_machine_and_lists_by_status(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    result = registry.register_machine(machine())
    assert result["status"] == "registered"
    assert registry.list_machines(status="active")[0]["machine_id"] == "M-TEST"


def test_rejects_duplicate_machine_id(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    with pytest.raises(ValueError, match="already exists"):
        registry.register_machine(machine(machine_name="Duplicate"))


def test_rejects_machine_without_required_identity(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="machine_id, machine_name and machine_type"):
        registry.register_machine(machine(machine_id=""))


def test_component_requires_registered_machine(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="not registered"):
        registry.register_component(component())


def test_component_requires_valid_spare_id(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    with pytest.raises(ValueError, match="not present in spare-parts inventory"):
        registry.register_component(component(spare_id="SP-UNKNOWN"))


def test_registers_component_and_filters_by_machine(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    result = registry.register_component(component())
    assert result["status"] == "registered"
    assert len(registry.list_components(machine_id="M-TEST", status="active")) == 1


def test_rejects_duplicate_component_id(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    registry.register_component(component())
    with pytest.raises(ValueError, match="already exists"):
        registry.register_component(component())



def test_component_replacement_closes_old_instance_and_registers_new_one(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    registry.register_component(component())
    result = registry.transition_component({
        "component_id": "CMP-TEST-001",
        "action": "replace",
        "timestamp": "2026-12-16T10:00:00+05:30",
        "event_id": "LIFE-001",
        "notes": "Bearing replaced after inspection",
        "replacement_component": {
            "component_id": "CMP-TEST-002",
            "spare_id": "SP-001",
            "component_name": "Bearing 6204 replacement",
        },
    })
    assert result["status"] == "transitioned"
    statuses = {row["component_id"]: row["status"] for row in registry.list_components()}
    assert statuses == {"CMP-TEST-001": "removed", "CMP-TEST-002": "active"}
    history = registry.list_component_lifecycle_events("CMP-TEST-001")
    assert len(history) == 1
    assert history[0]["replacement_component_id"] == "CMP-TEST-002"


def test_component_repair_lifecycle_requires_valid_transition(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    registry.register_component(component())
    registry.transition_component({
        "component_id": "CMP-TEST-001",
        "action": "send_to_repair",
        "timestamp": "2026-12-16T10:00:00Z",
    })
    result = registry.transition_component({
        "component_id": "CMP-TEST-001",
        "action": "return_to_service",
        "timestamp": "2026-12-17T10:00:00Z",
    })
    assert result["component"]["status"] == "active"
    with pytest.raises(ValueError, match="not allowed from status"):
        registry.transition_component({
            "component_id": "CMP-TEST-001",
            "action": "return_to_service",
            "timestamp": "2026-12-18T10:00:00Z",
        })


def test_duplicate_lifecycle_event_does_not_change_component_status(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    registry.register_machine(machine())
    registry.register_component(component())
    payload = {
        "component_id": "CMP-TEST-001",
        "action": "remove",
        "timestamp": "2026-12-16T10:00:00Z",
        "event_id": "LIFE-DUP",
    }
    registry.transition_component(payload)
    with pytest.raises(ValueError, match="lifecycle event_id already exists"):
        registry.transition_component(payload)
    assert registry.list_components()[0]["status"] == "removed"
