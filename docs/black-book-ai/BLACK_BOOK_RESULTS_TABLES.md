# Black Book results tables

Use these tables as concise results, and cite the more detailed methodology in `AI_MODEL_EVALUATION_REPORT.md`. Results are from the local environment on 7 December 2026. They are not official municipal statistics or independent model evaluations.

## 1. TFLite image classifier

| Test | N | Output | Functional result | Accuracy metric |
|---|---:|---|---|---|
| Bundled JPEG smoke inputs | 6 | Flood: 3; pothole: 2; Homeless_people: 1 | 6/6 returned an inference response | Not available: no ground truth |
| Malformed bytes | 1 | unavailable/error, null prediction | Correct error-path response | Not applicable |
| One-call-per-image smoke timing (first call included) | 6 | 23.43 ms/call mean; 9.69 ms median | `AI_MODEL_EVALUATION_REPORT.md`, six-image timing command; macOS 15.5 arm64 CPU, Python 3.12.15, LiteRT/XNNPACK | Not an accuracy measure; first call includes lazy load |
| Warm `classify_image` call timing | 60 calls (10 per image) | Per-image mean range 6.03–9.26 ms; median range 5.51–9.20 ms | Repeated-call command in `AI_MODEL_EVALUATION_REPORT.md`; includes image decode/preprocessing and model invocation | Not overall API or application response time; not an accuracy measure |
| Accuracy, precision, recall, F1, confusion matrix | — | — | Cannot evaluate without verified test labels | Not reported |

## 2. YOLOv8 object detection

| Measure | Result |
|---|---|
| Custom civic checkpoint | None found |
| Local train/validation/test data | None found |
| Inference / test images | Not run; optional Ultralytics dependency absent |
| Precision / recall / mAP@50 / mAP@50–95 / per-class | Not available; do not report |
| Reason | No suitable validated, licensed, split dataset or trained civic checkpoint. Generic COCO weights are not civic-object evaluation. |

## 3. NLP classification

| Measure | Result |
|---|---|
| Civic XLM-R checkpoint | Missing (`ai/model/civic_nlp_model/`) |
| Labeled held-out dataset | None found |
| Real inference / precision / recall / F1 / confusion matrix | Not available |
| Verified behavior | Missing-model path returns unavailable rather than a fabricated prediction |

## 4. Duplicate detection

| Method | Verified behavior | Quality metric |
|---|---|---|
| Rule-based Jaccard + category/location gate | Backend fixture tests pass for duplicate and distant issue workflows | Precision/recall/F1, false-positive/false-negative rates unavailable; no independent labeled pair set |
| Optional E5 semantic matcher | Selection/fallback/threshold policy tests pass using controlled embedding stubs | Real embedding model absent; no real semantic quality metric |
| Default semantic threshold | 0.86 | Provisional only; not empirically calibrated |

## 5. Functional application tests

| Suite | Environment | Result |
|---|---|---|
| Backend pytest | Python 3.12.15; isolated in-memory SQLite | **86 passed, 6 warnings, 9.54 s** |
| `git diff --check` | Repository working tree | Passed |
| Flutter analyze | Could not execute | Flutter SDK cache write denied under `/opt/homebrew/share/flutter/bin/cache` |
| Flutter tests | Could not execute | Same SDK cache write failure before tests started |
| YOLO dataset preflight | `python ai/scripts/validate_civic_yolo_dataset.py ai/config/civic_yolo.yaml` | Could not complete: PyYAML missing; dataset directory also absent |
| PostgreSQL connectivity | Not attempted | No live DB verified; no records changed |

## Civic Health Score (code behavior, not a measured AI metric)

The API score is the existing project formula: 30% resolution, 20% handling, 25% severity health, 15% pending-age health, 10% recurrence health. It is withheld below five scoped issues. Formula tests use fixtures; it is not an official municipal index. No current live civic_db_test value was accessed as part of this audit.

## 6. Custom YOLOv8n pothole-only experiment (7 December 2026)

This follow-up supersedes the earlier initial “no custom checkpoint” status. The source test split was viewed by an earlier one-epoch smoke run, so these metrics are exploratory, not an untouched independent estimate. Dataset capture groups are absent.

| Measure | Result |
|---|---|
| Dataset | Roboflow `civic_issues_v1`, version 1, bundled CC BY 4.0; pothole only |
| Train / validation / source test | 465 / 133 / 67 images; 1,170 / 360 / 209 boxes |
| Model and configuration | YOLOv8n generic initialization; Ultralytics 8.3.0; PyTorch 2.7.0; Python 3.13.1; CPU; 15 epochs; 640px; batch 4; seed 42 |
| Training time | 2,761.25 seconds; test evaluation 15.48 seconds |
| Precision / recall | 0.6609 / 0.6062 |
| mAP@0.5 / mAP@0.5:0.95 | 0.6644 / 0.3747 |
| Per-class result | pothole only; same metrics as above |
| Warm single-image `predict` latency | 5 warmups, 30 calls; median 72.62 ms; empirical p95 74.96 ms. Local Python model call, not API/app latency. |
| Confusion matrix | `../research-paper/figures/pothole_test_confusion_matrix.png` |
| Actual error examples | 9 FP / 1 missed box and 1 FP / 10 missed boxes; see `../research-paper/figures/pothole_error_false_positives.jpg` and `pothole_error_missed_boxes.jpg` |
| Local checkpoint | `ai/models/civic_yolov8n_pothole/best.pt`, ignored by Git; SHA-256 `d2f4d24448a0f283e6bb962a1e8be4ffe7caa3ddbf9a26e417f3cf4cea0e24be` |
| Negative inference smoke | Blank white image produced a false-positive pothole detection (confidence 0.3245); the model is not reliable for negatives. |
| Garbage, waterlogging, faulty streetlight | No data/model results; not supported by this one-class checkpoint. |

Raw results, training config, CSV, log, service smoke JSON, and reproduction commands are in `ai/reports/pothole_training_results.md` and sibling artifacts.

## 7. Follow-up automated checks

| Suite | Result | Boundary |
|---|---|---|
| Backend | 89 passed, 6 warnings, 9.69 s | In-memory SQLite fixtures; no PostgreSQL connection |
| Flutter analyze | No issues found | Flutter SDK cache access permitted for this command |
| Flutter tests | 13 passed | Existing Flutter test suite |
| Dataset validator | 665 images and annotations passed structural checks | Source groups unverified; test split previously viewed during smoke run |
