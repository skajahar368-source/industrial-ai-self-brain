"""Machine-specific operating baselines using robust historical statistics."""
from __future__ import annotations

from typing import Any

import numpy as np

SENSORS = ("temperature_c", "pressure_bar", "vibration_mm_s")


def assess_machine_baseline(
    baseline_readings: list[dict[str, Any]],
    current_reading: dict[str, Any],
    *,
    minimum_samples: int = 5,
    deviation_threshold: float = 3.5,
) -> dict[str, Any]:
    """Compare one reading with that machine's own historical sensor baseline.

    Uses median and scaled median absolute deviation (MAD), making the baseline
    less sensitive to occasional outliers than mean/std. This is decision
    support, not a safety limit or an automatic machine-control signal.
    """
    if minimum_samples < 3:
        raise ValueError("minimum_samples must be at least 3")
    if deviation_threshold <= 0:
        raise ValueError("deviation_threshold must be positive")
    if not isinstance(baseline_readings, list) or not baseline_readings:
        return {"status": "insufficient_data", "machine_id": current_reading.get("machine_id"), "sensors": {}}

    machine_id = current_reading.get("machine_id")
    if not machine_id:
        raise ValueError("current_reading must include machine_id")
    if any(row.get("machine_id") != machine_id for row in baseline_readings):
        raise ValueError("baseline readings must belong to the same machine")

    results: dict[str, Any] = {}
    for sensor in SENSORS:
        values = []
        for row in baseline_readings:
            try:
                value = float(row[sensor])
            except (KeyError, TypeError, ValueError):
                continue
            if np.isfinite(value):
                values.append(value)
        try:
            current = float(current_reading[sensor])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"current_reading requires numeric {sensor}") from None
        if not np.isfinite(current):
            raise ValueError(f"current_reading requires finite {sensor}")

        if len(values) < minimum_samples:
            results[sensor] = {
                "status": "insufficient_data",
                "sample_count": len(values),
                "required_samples": minimum_samples,
            }
            continue

        median = float(np.median(values))
        mad = float(np.median(np.abs(np.asarray(values) - median)))
        robust_scale = 1.4826 * mad
        if robust_scale <= 1e-12:
            spread = float(np.std(values))
            robust_scale = spread if spread > 1e-12 else 0.0

        deviation = abs(current - median)
        score = deviation / robust_scale if robust_scale > 0 else (0.0 if deviation <= 1e-12 else float("inf"))
        anomalous = score > deviation_threshold
        results[sensor] = {
            "status": "anomaly" if anomalous else "within_baseline",
            "baseline_median": round(median, 4),
            "current_value": round(current, 4),
            "deviation": round(deviation, 4),
            "robust_z_score": round(score, 4) if np.isfinite(score) else None,
            "sample_count": len(values),
        }

    evaluated = [item for item in results.values() if item["status"] != "insufficient_data"]
    if not evaluated:
        overall = "insufficient_data"
    elif any(item["status"] == "anomaly" for item in evaluated):
        overall = "deviation_detected"
    else:
        overall = "within_baseline"
    return {
        "status": "ok",
        "machine_id": machine_id,
        "baseline_type": "machine_specific_median_mad",
        "overall": overall,
        "threshold": deviation_threshold,
        "sensors": results,
        "human_decision_required": True,
    }
