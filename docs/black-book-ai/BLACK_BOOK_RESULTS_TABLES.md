# Black Book results tables

Use these tables as concise results, and cite the detailed methods in `AI_MODEL_EVALUATION_REPORT.md` and `ai/reports/pothole_training_results.md`. Results are from the local environment, updated 8 December 2026. They are not official municipal statistics or independent model evaluations.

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
| Current custom checkpoint | Two-class pothole + broad street-litter model at Git-ignored `ai/models/civic_yolov8n_multiclass/best.pt`; original pothole-only checkpoint preserved |
| Two-class source-test metrics | Exploratory only: combined P=0.5340, R=0.3878, mAP@0.5=0.4144, mAP@0.5:0.95=0.2201 |
| Additional trained categories | Broad `garbage` only. No waterlogging or damaged-streetlight class. |
| Evaluation caveat | Pothole test split previously viewed; pLitterStreet uses parent-folder proxy groups rather than verified capture IDs. Not an independent real-world estimate. |

## 3. NLP classification

| Measure | Result |
|---|---|
| Civic XLM-R checkpoint | Local `ai/models/civic_nlp_xlm_roberta_v1/`; ignored by Git |
| Evaluation dataset | 2,450 generated synthetic texts; 1,953 train / 245 validation / 252 held-out test; 36 test texts per class |
| Held-out synthetic metrics | Accuracy / macro precision / macro recall / macro-F1 / weighted-F1 = 1.0000; test loss 0.002180 |
| Real-world evaluation | Not available; synthetic template separability makes these results unsuitable as an estimate of genuine complaint quality |
| Verified behavior | Local inference and authenticated AI-analysis route tests passed; raw confidence remains uncalibrated |

## 4. Duplicate detection

| Method | Verified behavior | Quality metric |
|---|---|---|
| Rule-based Jaccard + category/location gate | Backend fixture tests pass for duplicate and distant issue workflows | Precision/recall/F1, false-positive/false-negative rates unavailable; no independent labeled pair set |
| Optional E5 semantic matcher | Local multilingual E5 loaded and returned actual normalized embeddings; selection/fallback policy tests pass using controlled stubs | Three illustrative pair scores only; no labeled civic pair evaluation or validated threshold. Disabled by default. |
| Default semantic threshold | 0.86 | Provisional only; not empirically calibrated |

## 5. Functional application tests

| Suite | Environment | Result |
|---|---|---|
| Backend pytest | Python 3.12.15; isolated in-memory SQLite | **96 passed, 6 warnings, 10.97 s** (8 Dec) |
| `git diff --check` | Repository working tree | Passed |
| Flutter analyze | Flutter SDK | **No issues found** (8 Dec) |
| Flutter tests | Existing unit/widget suite | **13 passed** (8 Dec) |
| YOLO subset preflight | `ai/scripts/validate_civic_yolo_dataset.py /tmp/ctp-civic-multiclass/data.yaml --allow-subset --allow-unverified-groups` | **1,106 images; 0 corrupt/exact duplicates/dHash <=4 near duplicates**; source groups not fully verified |
| PostgreSQL read-only connection | SQLAlchemy transaction set read-only; queried current database/user/port | **`civic_db_test`, `civic_user`, 5432**; schema matches ORM models and current Alembic head; no migration or data write |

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
| Backend | 96 passed, 6 warnings, 10.97 s on 8 December | In-memory SQLite fixtures; separate read-only PostgreSQL connection check is recorded above |
| Flutter analyze | No issues found | Flutter SDK cache access permitted for this command |
| Flutter tests | 13 passed | Existing Flutter test suite |
| Dataset validator | 665 images and annotations passed structural checks | Source groups unverified; test split previously viewed during smoke run |

## 8. Limited two-class YOLOv8n experiment (8 December 2026)

The expanded experiment trained exactly 10 epochs using the existing pothole
split plus a selectively downloaded pLitterStreet subset. `garbage` represents
eight annotated litter-object labels; it is not every kind of civic waste.
The 157-image/369-box test result is exploratory because of test reuse and
unverified source-group metadata. Do not call mAP accuracy.

| Class | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6119 | 0.5694 | 0.5932 | 0.3346 |
| garbage/litter | 0.4562 | 0.2063 | 0.2357 | 0.1056 |
| Combined | 0.5340 | 0.3878 | 0.4144 | 0.2201 |

Training configuration, epoch losses, background false positives, confusion
matrix, example images and exact evaluation artifacts are documented in
`ai/reports/pothole_training_results.md` and its linked `civic_yolov8n_two_class_*`
files. The checkpoint is local and Git-ignored. No 4-class result is claimed.
