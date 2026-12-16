from ml.machine_baseline import assess_machine_baseline


def sample(machine_id="M-01", temperature=60.0, pressure=50.0, vibration=2.0):
    return {
        "machine_id": machine_id,
        "temperature_c": temperature,
        "pressure_bar": pressure,
        "vibration_mm_s": vibration,
    }


def test_machine_baseline_detects_deviation_from_own_history():
    history = [sample(temperature=60 + offset * 0.2) for offset in range(8)]
    result = assess_machine_baseline(history, sample(temperature=85.0))
    assert result["overall"] == "deviation_detected"
    assert result["sensors"]["temperature_c"]["status"] == "anomaly"
    assert result["human_decision_required"] is True


def test_machine_baseline_accepts_normal_reading():
    history = [sample(temperature=60 + offset * 0.2) for offset in range(8)]
    result = assess_machine_baseline(history, sample(temperature=60.5))
    assert result["overall"] == "within_baseline"


def test_machine_baseline_rejects_mixed_machine_history():
    history = [sample() for _ in range(5)] + [sample(machine_id="M-02")]
    try:
        assess_machine_baseline(history, sample())
    except ValueError as exc:
        assert "same machine" in str(exc)
    else:
        raise AssertionError("mixed-machine baseline must be rejected")


def test_machine_baseline_reports_insufficient_history():
    result = assess_machine_baseline([sample() for _ in range(3)], sample())
    assert result["sensors"]["temperature_c"]["status"] == "insufficient_data"
