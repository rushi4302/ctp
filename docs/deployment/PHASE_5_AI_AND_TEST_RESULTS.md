# Phase 5 AI and verification status

Date: 10 December 2026. This report records repository evidence and tests run in the current workspace. No model was retrained in Phase 5 and no database was contacted.

## Model results and limits

| Model | Task | Accuracy | Precision | Recall | F1 | mAP@0.5 | Latency evidence | Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| Existing TFLite | Four-output image classification | Not measured | Not measured | Not measured | Not measured | N/A | Six functional calls took 8.909–57.974 ms locally; this is a small smoke sample, not a latency benchmark | Loads/inference smoke-tested; no ground-truth held-out test; legacy label includes `Homeless_people` mapped to `Other` |
| YOLOv8n two-class fine-tuned candidate | Pothole + broad street litter detection | N/A | 0.4882* | 0.5261* | 0.5065* | 0.4936* | Warm single-image p50 56.97 ms, p95 62.66 ms; 5 warmups + 30 calls, local macOS CPU | Existing checkpoint; metrics are from an already exposed test split and are exploratory only |
| XLM-RoBERTa base | Multilingual civic complaint classification | Not measured | Not measured | Not measured | Not measured | N/A | Not measured | Base model exists; trained civic classification head is absent |

`*` The YOLO numbers are from `ai/reports/civic_yolov8n_finetune_20261209/seen_test_metrics.json`, which explicitly says the test split had already been exposed. The fine-tuning selection used validation metrics instead (`validation_metrics.json`): P/R/F1 0.5929/0.4677/0.5229, mAP@0.5 0.4996, mAP@0.5:0.95 0.2924. Garbage validation recall was 0.2327. The original two-class run's exposed test results and source limitations are in `ai/reports/civic_yolov8n_two_class_test_metrics.json` and `ai/reports/model_expansion_dataset_audit.md`.

The YOLO timings above are measured warm local model-call timings. They are not HTTP, startup, upload, database, Android, or end-to-end request latency. The TFLite timing range comes from six functional smoke calls, not a controlled performance benchmark. The smoke test is not classification accuracy evaluation.

## Data and training decision

- The available two-class detector data is not suitable for claiming a new untouched benchmark: the pothole test split had already been viewed and pLitterStreet source-folder grouping was only a proxy for capture groups.
- No verified streetlight-fault or waterlogging bounding-box dataset was added.
- The public classification leads previously audited have unresolved provenance, permission, label, privacy, or size limitations. No new classification training set was acquired.
- XLM-R civic complaint data with suitable licensing and a clean independent multilingual test set was not established. No classification head was trained.
- Do not train/evaluate a classifier for whether a person is homeless from appearance. The old TFLite checkpoint is preserved but its output is mapped to `Other`; it is not packaged in the free-hosting container.

## Automated verification

New targeted backend tests cover: explicit remote production database acceptance, rejection of both protected civic databases, default opt-out, admin-only export, synthetic exclusion, contact-pattern redaction, and omission of direct coordinates. The targeted command is:

```sh
cd backend
../ctp_env/bin/python -m pytest -q tests/test_configuration.py tests/test_reports.py tests/test_upload.py
```

Result: **28 passed**, with three Starlette/httpx deprecation warnings. The complete backend suite also passed **100 tests** (six warnings). These tests use the repository's in-memory SQLite fixture. The workflow `.github/workflows/quality.yml` now defines future backend and Flutter checks, but has not run on GitHub.

No actual model-backed FastAPI production inference, public network request, cloud media persistence, managed database persistence, or public health check was verified in Phase 5.
