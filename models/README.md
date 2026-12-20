# Trained Models Directory

This directory stores reproducible Joblib-serialized model artifacts and metadata JSON files generated strictly from separated simulation runs (`run_id` train/validation/test split).

## Generating / Reproducing Models

```powershell
python -m src.detection.train_detector
python -m src.isolation.train_classifier
```

## Artifacts

| File | Description |
| --- | --- |
| `isolation_forest.joblib` | Primary unsupervised anomaly detector trained strictly on nominal telemetry |
| `one_class_svm.joblib` | Benchmark anomaly detector (RBF One-Class SVM) |
| `lof.joblib` | Benchmark anomaly detector (Local Outlier Factor, `novelty=True`) |
| `detector_metadata.json` | Calibrated threshold and unseen test metrics for Isolation Forest |
| `fault_classifier.joblib` | Random Forest fault isolation classifier (nominal + 8 fault classes) |
| `classifier_metadata.json` | Unseen test accuracy, Macro-F1, and subsystem isolation accuracy |

> **Important**: These models are trained on simulated laboratory telemetry only and are NOT validated on in-orbit spacecraft telemetry.
