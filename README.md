# Industrial AI — Self-Brain

An industrial AI prototype for machine-health monitoring, anomaly detection, predictive maintenance, degradation analysis, failure prediction, root-cause assistance, failure-pattern learning, part lifecycle intelligence, and spare-parts management.

## Vision

```
Machine / Telemetry
        ↓
   Self-Brain AI/ML
        ↓
Health → Anomaly → Risk → Trend → RCA → Failure Prediction
        ↓
Maintenance Recommendation
        ↓
Human Maintenance Decision
        ↓
Learning / History
```

The system is intentionally **decision-support software**. Human maintenance personnel remain responsible for operational decisions.

## Current implementation

### Real-time telemetry boundary
- Single-reading ingestion at `POST /api/telemetry/ingest`
- Batch ingestion at `POST /api/telemetry/ingest-batch`
- Validation, normalization, UTC timestamps, and duplicate protection
- Deterministic machine telemetry simulation for controlled testing
- Telemetry quality analysis at `POST /api/telemetry/quality` for stale readings, stuck sensors, missing sensor fields, and sudden sensor spikes

### Machine intelligence
- Rule-based machine health evaluation
- Explainable maintenance-risk scoring
- Isolation Forest anomaly detection
- Time-series trend analysis
- Degradation timeline and direction analysis
- Explainable root-cause analysis
- Historical failure diagnosis
- Failure-pattern learning and outcome recording

### Predictive maintenance
- Supervised failure-prediction dataset construction
- Time-based train/test split
- Random Forest failure classifier
- Accuracy, precision, recall, and ROC-AUC metrics when calculable
- Failure-risk prediction with an explicit human-decision requirement
- Model warning that representative labeled machine history is required before operational use

### Machine and component registry
- Machine registry seeded from the machine IDs already present in telemetry and maintenance records
- Component registry seeded from known replacement-history records
- Machine registration and filtering at `POST/GET /api/machines`
- Component registration and filtering at `POST/GET /api/components`
- Component registration validates the parent machine and, when supplied, the spare-part ID against inventory
- Maintenance events validate registered machine IDs and component-to-machine ownership; event lists can be filtered by machine or component
- `GET /api/components/{component_id}/history` combines linked maintenance events, lifecycle audit events, and legacy replacement records (SKU/machine match; exact physical-instance linkage is not guaranteed for legacy rows)
- `POST /api/components/{component_id}/lifecycle` records removal, send-to-repair, return-to-service, scrap, and replacement transitions; replacement closes the old instance and registers a new active component instance
- Lifecycle transitions are validated and written to an append-only CSV audit history; invalid state changes are rejected

### Machine maintenance intelligence
- Persistent maintenance-event history with machine/component references, fault and cause details, corrective actions, downtime, evidence, and explicitly verified outcomes (`POST/GET /api/maintenance/events`)
- Duplicate event protection, ISO-8601 timestamp normalization, non-negative downtime validation, and verification notes required for verified outcomes
- Part lifecycle tracking
- Part replacement workflow validation
- Spare inventory and reorder alerts
- Grounded industrial assistant combining current telemetry and maintenance evidence

### Dashboard
A read-only industrial control-room dashboard is available from the FastAPI application. It displays current health, maintenance risk, anomaly status, recent telemetry, trend/degradation information, spare alerts, and the industrial assistant.

### Self-Brain ML layer
- Machine-focused synthetic run-to-failure training data using the existing telemetry schema
- Windowed telemetry features for temperature, pressure, vibration, downtime, and cycle behavior
- Isolation Forest anomaly detection, Random Forest machine-fault classification, and prototype RUL estimation
- Explicit synthetic-data provenance; evaluation metrics are not real-machine accuracy
- Machine-specific robust baselines using median/MAD, exposed at `POST /api/self-brain/baseline`
- API endpoints: `POST /api/self-brain/train`, `GET /api/self-brain/status`, and `POST /api/self-brain/diagnose`
- Human maintenance decision remains mandatory

### Validation Center
The read-only endpoint `GET /api/validation/run` runs deterministic software checks without storing telemetry. The current suite covers:
- normal baseline;
- high temperature;
- high pressure;
- high vibration;
- combined failure;
- negative physical values;
- invalid timestamps;
- missing required telemetry;
- telemetry-quality validation for sudden spikes and stuck sensors;
- multi-step deterioration with trend, degradation, and root-cause checks.

Telemetry quality checks are intentionally separated from machine-health scoring so poor sensor data can be identified before it is treated as a machine condition.

The validation contract distinguishes an expected rejection from an unexpected `ValueError`, so invalid-input tests cannot pass merely because an exception occurred.

## Validation status

The project has an automated end-to-end validation path covering:

1. Simulated normal telemetry
2. Simulated warning telemetry
3. Simulated failure telemetry
4. Telemetry ingestion
5. Dashboard overview
6. Health evaluation
7. Maintenance-risk analysis
8. Trend deterioration
9. Degradation timeline
10. Failure-model training
11. Failure-probability prediction
12. Human-decision requirement

The CI workflow runs the complete pytest suite on Python 3.11.

**Current claim:** the software prototype and simulated end-to-end workflow are working and tested.

**Not yet proven:** production failure-prediction accuracy, real PLC/SCADA/OPC-UA/MQTT integration, representative real-machine failure data, sensor quality, machine-specific baselines, and production safety.

## Validation-first roadmap

- **Validation Center:** deliberately test normal, warning, failure, missing, duplicate, invalid, stale, and contradictory telemetry.
- **Implemented:** machine-specific baseline deviation checks, validated maintenance-event history, machine/component registries, and auditable component lifecycle transitions.
- **Next:** use verified outcomes for model evaluation and controlled retraining.
- **Future:** production-style deployment and real industrial data integration.
- **Future:** PLC/SCADA/OPC-UA/MQTT/IIoT integrations, multi-machine intelligence, stronger RUL models, MLOps, explainability, and digital-twin workflows.

## Testing

Run locally:

```bash
pip install -r requirements.txt
PYTHONPATH=. pytest -q
```

GitHub Actions runs the same test suite on pushes to `main` and pull requests.

## Safety

This is a portfolio and engineering prototype. It must not directly control production equipment without appropriate industrial validation, cybersecurity controls, safety systems, and qualified engineering review.
