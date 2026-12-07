# AI Civic Intelligence & Transparency Platform

## Project report / Black Book

**Institution:** [Institution name]
**Department:** [Department name]
**Programme / class:** [Programme or class]
**Academic year:** [Academic year]
**Student name(s):** [Name(s)]
**Roll / registration number(s):** [Number(s)]
**Project guide:** [Guide name and designation]
**Submission date:** [Submission date]
**Repository branch inspected:** `ai-completion`
**Technical inspection date:** 7 December 2026

> Replace bracketed institutional and student details before submission. The screenshot pages below are placeholders; insert genuine screenshots captured from the running project and label the build/date. No screenshots are fabricated or embedded in this report.

## Abstract

The AI Civic Intelligence & Transparency Platform is an existing Flutter and FastAPI application for citizen civic-issue reporting, administrative issue handling, and public transparency. It stores citizen reports and their media, associates reports with unique civic issues, tracks status history, and exposes aggregate statistics and a project-defined Civic Health Score. Its AI layer currently includes a runnable TensorFlow Lite image classifier, an existing deterministic duplicate/related-issue matcher, and optional scaffolding for YOLOv8 detection, XLM-RoBERTa text classification, and multilingual semantic duplicate matching.

This report distinguishes implemented application behavior from model evaluation. The bundled TFLite model produced outputs for six sample images, which have no ground-truth labels and support no accuracy estimate. A user-provided pothole-only Roboflow dataset was validated and used to train a custom YOLOv8n checkpoint for 15 epochs. Its source-test results are exploratory because that split was viewed during an earlier smoke run; the checkpoint also produced false positives on blank images. No four-class YOLO, trained XLM-RoBERTa model, or real multilingual embedding evaluation is available. Backend tests passed against isolated in-memory SQLite fixtures; no PostgreSQL records were read or changed. Metrics and limitations are based on recorded commands and measurements only.

## 1. Introduction

### 1.1 Problem statement

Citizens need a way to report visible civic problems and track their progress. Municipal administrators need a shared view of reports, evidence, issue assignment, and status changes. Public dashboards can make stored issue data easier to inspect, provided that synthetic or incomplete information is not represented as official municipal activity.

### 1.2 Project objectives

- Provide citizen authentication and report submission with description, category, location, and optional photo.
- Associate related citizen submissions with a civic issue and preserve status/audit history.
- Provide administrative review and issue status operations.
- Expose database-derived public transparency statistics and an explainable project-defined score.
- Use available AI as advisory support, with the citizen-selected category remaining authoritative when supplied.
- Report current AI capabilities and evaluation limits accurately.

### 1.3 Scope and evidence boundary

This is a local implementation and evaluation report, not a live deployment audit. Backend automated tests use in-memory SQLite. The configured FastAPI database guard pins connections to PostgreSQL `civic_db_test`; this continuation did not connect to PostgreSQL. No production or existing `civic_db` database was accessed. A user-provided pothole-only dataset was validated and used for a local YOLOv8 training run; the source test split was previously viewed in a smoke run, so reported test metrics are exploratory.

## 2. System architecture

### 2.1 Technologies and repository layout

| Layer | Technology / location | Verified role |
|---|---|---|
| Client | Flutter/Dart, `frontend/` | Citizen, administrative, and public-facing application screens and API client |
| API | FastAPI, `backend/app/` | Versioned REST routes under `/api/v1`, authentication, report and transparency operations |
| Persistence | SQLAlchemy models and PostgreSQL runtime configuration | Users, citizen reports, linked civic issues, media references, comments and status history |
| Automated tests | pytest, `backend/tests/` | Uses in-memory SQLite through `backend/tests/conftest.py`; no PostgreSQL required for suite |
| Image inference | LiteRT/TFLite, `ai/model/` | Existing four-output image classifier loaded by backend `AIService` |
| Optional AI | Ultralytics, Transformers, Sentence Transformers | A locally trained pothole-only YOLO checkpoint is ignored by Git; NLP and real semantic-embedding models remain unavailable |

### 2.2 Complaint submission and processing flow

1. An authenticated citizen submits a JSON report or multipart form with description, coordinates, optional citizen-selected category, and optionally an image.
2. `backend/app/api/v1/endpoints/reports.py` validates request fields. Multipart uploads pass the image to `ReportService`.
3. `backend/app/services/report_service.py` saves an optional upload, extracts available EXIF timestamp/GPS data, validates submitted location, and calls `AIService.analyze_report` with the title/description and stored image path.
4. AI category analysis is advisory. A supplied category is retained; if no category is supplied, the code may use an available AI category or fall back to `Other`.
5. The backend creates a `Report`, associated media metadata and initial status log, then `CivicIssueService` links it to a compatible nearby active issue or creates a new issue. It commits the transaction and returns the report.
6. Administrative status/assignment operations update issue/report records and status history. Public transparency endpoints derive results from database records.

### 2.3 Main implementation files

- `backend/app/api/v1/endpoints/reports.py`: report and AI-analysis API routes.
- `backend/app/services/report_service.py`: report creation, AI invocation, media metadata and issue linkage.
- `backend/app/services/ai_service.py`: TFLite, optional XLM-RoBERTa, optional YOLO and advisory fusion.
- `backend/app/services/civic_issue_service.py`: issue linkage, lifecycle operations and Civic Health Score.
- `backend/app/services/semantic_duplicate_service.py`: optional local multilingual embedding inference.
- `backend/app/models/report.py`: reports, civic issues, media and status logs.
- `backend/app/api/v1/endpoints/transparency.py`: transparency and score endpoints.
- `backend/app/core/config.py`: runtime configuration and database safety guard.

## 3. Implementation status

Definitions: **Implemented** means functionality exists in source; **Tested** means a test or direct check in this report exercised the behavior; **Partially implemented** means scaffolding or optional integration exists but a required model/data/verification is missing; **Planned** means prerequisite work has not been implemented/validated.

| Feature | Status | Evidence and boundary |
|---|---|---|
| Citizen report API and persistence flow | Implemented; tested | Report and upload tests pass against isolated SQLite. Not a live PostgreSQL test. |
| Admin assignment, status history and resolution evidence | Implemented; tested | Backend fixture integration tests cover assignment, resolution media/history, and citizen-visible update. |
| Transparency statistics and Civic Health Score | Implemented; tested on fixtures | Statistics and formula tests use database fixtures. Not official municipal data; no live database values reported. |
| TFLite image classification | Implemented; functional inference tested | Six bundled JPEGs yielded output; no labeled ground truth and no accuracy evaluation. |
| Rule-based duplicate/related matching | Implemented; behavior tested | Category/location/Jaccard policy tested in issue API fixtures; no independent quality evaluation. |
| YOLOv8 pothole detection | Partially implemented; real inference tested | A 15-epoch one-class model loaded through `AIService` and returned detections; source-test metrics are exploratory, and a blank image caused a false positive. Local ignored checkpoint: `ai/models/civic_yolov8n_pothole/best.pt`. |
| XLM-RoBERTa civic text classification | Partially implemented | Loader/inference code exists, but expected `ai/model/civic_nlp_model/` is absent. Missing-model fallback is tested; real inference is not. |
| Semantic multilingual duplicate matching | Partially implemented | Optional local Sentence Transformers integration exists and is disabled by default. No local E5 model/dependency; tests use stub embeddings only. |
| Pothole source-test evaluation | Partially evaluated; exploratory | Metrics measured on 67 images/209 boxes but the split was viewed by an earlier smoke run and source groups are unavailable; not an independent estimate. |
| YOLO four-class model | Planned | Only pothole labels exist locally. Garbage, waterlogging and streetlight data are not acquired/verified for this task. |
| Flutter analysis/tests | Tested | `flutter analyze`: no issues; `flutter test`: all 13 passed after allowing writes to Flutter's SDK cache. |

## 4. AI components

### 4.1 TFLite image classifier

Files: `ai/model/civic_model.tflite` (2.0 MB) and `ai/model/labels.txt`. Labels are `pothole`, `Trash`, `Flood`, and `Homeless_people`. `AIService` loads the model with LiteRT (`ai_edge_litert`) or TensorFlow Lite fallback, resizes images to 224×224 RGB, converts to float32 scaled to [0,1], invokes the interpreter, and maps some output labels to application categories. The model returns four float scores. They are uncalibrated outputs.

The real inference smoke test covered six repository JPEGs. No label manifest establishes their correct classes. Do not report the observed predictions as correct classifications, accuracy, or evidence of reliable garbage/waterlogging/streetlight recognition. Model training provenance and asset redistribution rights were not established by the inspected files.

### 4.2 YOLOv8 detection

The integration can load a checkpoint via `YOLO_MODEL_PATH`; configured custom weights are validated against the ordered names in `YOLO_CLASS_NAMES`, then return labels, scores, and bounding boxes. The current checkpoint's sole mapping is `0 pothole`; the four-class taxonomy remains a future target. Complaint analysis invokes detection only when a custom path is configured; detections remain separate from category suggestions. Missing custom weights are surfaced as unavailable.

The checked-in `ai/yolov8n.pt` is generic YOLOv8n initialization, not a civic-trained detector. It was fine-tuned on the separate one-class Roboflow pothole export. The resulting local ignored checkpoint is `ai/models/civic_yolov8n_pothole/best.pt`; the exact training config and raw result JSON/CSV are under `ai/reports/`. `YOLO_CLASS_NAMES=pothole` is required with this checkpoint. The actual AI service class loaded and invoked the model using a minimal injected settings object; the FastAPI route was not run with this model because the backend environment lacks optional Torch/Ultralytics dependencies. A blank white image returned a false-positive pothole box. The 15-epoch source-test metrics are exploratory because the split was already viewed during the smoke run. This is not a four-class detector or deployment-ready model. See `ai/reports/pothole_training_results.md`.

### 4.3 XLM-RoBERTa text classification

The backend loader expects a local model/tokenizer at `ai/model/civic_nlp_model/` and uses Transformers/PyTorch. The directory and dependencies are absent. The NLP training notebook refers to `dataset/complaints.csv`, which was not found. Runtime failure reports the classifier as unavailable instead of presenting a fabricated result. No real NLP inference or precision/recall/F1/confusion matrix is available.

### 4.4 Duplicate issue detection

The baseline rule matcher searches active issues, checks compatible stored categories and a default 75 m radius, and computes token-set Jaccard similarity (threshold 0.20 by default). The baseline can also link by category and very close proximity (≤30 m). This is an explainable implemented rule, but no independent labeled set measures its false positives or false negatives.

The optional semantic matcher uses local `intfloat/multilingual-e5-small` embeddings when explicitly enabled. It retains category and geographic gates and falls back to the baseline if semantic inference is unavailable. The local model snapshot and `sentence-transformers` package were absent. The configured threshold 0.86 is provisional, not measured. Semantic tests use controlled stubs and verify decision policy only; they do not validate the real embedding model.

## 5. Dataset readiness and licensing

One pothole-only dataset is present locally and structurally validated. The six bundled TFLite images remain unlabeled smoke inputs. The pothole source test has prior exposure, and capture groups are absent. Candidate sources and exact acquisition limitations for other classes are described in `DATASET_AND_LICENSE_REPORT.md`.

| Split | Images | Pothole boxes |
|---|---:|---:|
| Train | 465 | 1,170 |
| Validation | 133 | 360 |
| Source test | 67 | 209 |
| Total | 665 | 1,739 |

![Pothole box count by source split](../research-paper/figures/pothole_split_counts.svg)

*Measured dataset counts; this chart shows annotation volume, not model quality.*

| Candidate source | Possible use | Limitation for this project |
|---|---|---|
| [RDD2022](https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547), [project](https://github.com/sekilab/RoadDamageDetector) | Road damage bounding boxes including pothole class D40 | Does not cover garbage, waterlogging or streetlights; split by source/capture groups; verify edition terms and annotations. |
| [TACO](https://github.com/pedropro/TACO) | Litter segmentation/annotations potentially mappable to garbage | Image licenses vary per source; review each image license and class mapping; long-tail support. |
| [FloodNet](https://github.com/BinaLab/FloodNet-Supervised_v1.0) | Aerial flood/water semantic labels | Aerial segmentation does not equal street-level waterlogging object boxes. |
| [Lamp State Detection](https://huggingface.co/datasets/ngocleltt/lamp-state-detection) | Lamp/bulb-region boxes | Bulb localization does not establish whole streetlight fixture or fault labels. |

RDD2022 is often described as about 47,000 images; FloodNet's project card reports 2,343 images. Those are source-reported candidate-dataset descriptions, not locally downloaded or audited counts. TACO is not assigned an image count here because the report does not rely on a locally verified snapshot. Do not merge these data until license/provenance review, class definitions, annotations, and group-safe splits are established. Ultralytics licensing is AGPL-3.0 per the [official license page](https://www.ultralytics.com/license); review obligations before distributing/deploying the integration. No paid account was used or required for this inspection.

## 6. Evaluation methodology

### 6.1 Functional verification vs performance vs accuracy

- **Functional verification** checks that a code path loads, accepts expected input, returns an output, or handles unavailable/invalid inputs.
- **Performance timing** measures a specified function under a specified environment. It does not imply model correctness.
- **Accuracy evaluation** requires trusted labels independent of training and development data. A labeled pothole source test split exists, but it was viewed during the smoke run and is not an untouched independent estimate. No independent text or duplicate-pair set is available.

### 6.2 TFLite measurement

The six-image command and repeated-call command in `AI_MODEL_EVALUATION_REPORT.md` identify the measurement method. One call per JPEG from a fresh interpreter process has a measured six-call mean of 23.43 ms and median 9.69 ms; the first timed call includes lazy model initialization. A separate warm run preloads the model and calls each image ten times. Its per-image means span 6.03–9.26 ms and medians span 5.51–9.20 ms. Warm values are **`AIService.classify_image` call latency on the test Mac**, including image decoding/preprocessing and interpreter invocation. They are **not full application response time**: they exclude API routing, database work, upload/storage, network transfer, client rendering, and other system overhead. No accuracy metric is inferred.

Environment: macOS 15.5, arm64, Python 3.12.15, LiteRT XNNPACK CPU delegate. Timing is machine-specific and not a comparative benchmark.

### 6.3 YOLO, NLP, duplicate evaluation

Exploratory pothole YOLO precision, recall, mAP@50, mAP@50–95 and a confusion matrix were measured on the supplied 67-image source test split; the earlier smoke evaluation viewed that split, so it is not an independent estimate. No metrics exist for the other three planned classes. NLP precision/recall/F1/confusion matrix require a trained model and held-out labeled texts. Duplicate precision/recall/F1, false-positive rate and false-negative examples require labeled pairs independent of examples used to tune thresholds. No such text or pair evaluation is reported.

## 7. Results

### 7.1 TFLite functional inference (not accuracy)

| Input | Observed output | Output score | One-call timing |
|---|---|---:|---:|
| `sample.jpg` | Flood → Drainage Problem | 0.9811 | 91.34 ms (first call, includes setup) |
| `sample2.jpg` | pothole → Pothole/Road Damage | 1.0000 | 11.63 ms |
| `sample3.jpg` | pothole → Pothole/Road Damage | 1.0000 | 9.94 ms |
| `sample4.jpg` | Flood → Drainage Problem | 0.5207 | 9.31 ms |
| `trash.jpg` | Homeless_people → Other | 0.8314 | 9.44 ms |
| `trash2.jpg` | Flood → Drainage Problem | 0.5811 | 8.93 ms |

All six valid files returned an inference response. One malformed-byte input returned unavailable with no category/confidence. These are functional outcomes only; filenames are not labels and these outputs are not a confusion matrix or measured correct/incorrect count.

### 7.2 Other model results

| Component | Result |
|---|---|
| YOLOv8 pothole-only | Trained 15 epochs and real AIService inference passed. Source-test P=0.6609, R=0.6062, mAP50=0.6644, mAP50-95=0.3747 on 67 images/209 boxes; exploratory only due prior test-split viewing. Five warmups + 30 repeated local `YOLO.predict` calls: median 72.62 ms, p95 74.96 ms (not API/app latency). Blank white input produced a false positive. No multi-class claims. |
| XLM-RoBERTa | Local model absent; only unavailable path verified. No NLP evaluation. |
| Semantic duplicate model | E5 files/dependency absent; stubs verify policy only. No semantic model evaluation. |
| Rule duplicate baseline | Backend fixture behavior tests pass; no real-world quality metrics. |

### Actual model evaluation artifacts

![Pothole-only YOLOv8n source-test confusion matrix](../research-paper/figures/pothole_test_confusion_matrix.png)

*Figure. Exploratory test-split confusion matrix; prior smoke evaluation and missing capture groups limit interpretation.*

![Pothole detector example with duplicate false-positive boxes](../research-paper/figures/pothole_error_false_positives.jpg)

*Figure. Actual model render from a CC BY 4.0 dataset image; the test matcher recorded 9 false positives and 1 missed ground-truth box for this image.*

![Pothole detector example with missed ground-truth boxes](../research-paper/figures/pothole_error_missed_boxes.jpg)

*Figure. Actual model render from another CC BY 4.0 dataset image; matching recorded 1 false positive and 10 missed ground-truth boxes. The renders show predictions, not ground-truth boxes.*

### 7.3 Application test results

| Test/check | Result | Scope |
|---|---|---|
| Backend `pytest -q` | 89 passed, 6 warnings (9.69 s, 7 December 2026) | In-memory SQLite; no PostgreSQL connectivity claim. |
| `git diff --check` | Passed | Whitespace/conflict-marker check at report generation time. |
| Flutter `analyze` and `test` | Passed | `flutter analyze`: no issues; `flutter test`: 13 passed. SDK cache access was permitted for these checks. |
| YOLO data preflight | Passed | 665 images/labels, 1,739 pothole boxes; no exact or pHash candidates <=4; source groups unverified. |

Named test cases and outcomes are in `TEST_CASES_AND_RESULTS.md`. The exact backend suite command is below.

## 8. Civic issue lifecycle and transparency score

Reports are grouped into a `CivicIssue` when compatible category, location and text/distance rules support linkage. An issue stores a report count so multiple citizen submissions can refer to one issue. Assignment and status changes have persisted history; tests cover administrator assignment, resolution evidence/history, and citizen-visible updates on fixture data.

The Civic Health Score in `CivicIssueService.calculate_civic_health_score` is a project-defined 0–100 formula:

| Component | Weight | Service definition |
|---|---:|---|
| Resolution | 30% | Resolved or closed issue share |
| Response/handling | 20% | Assigned, in-progress, resolved or closed issue share |
| Severity health | 25% | Starts at 100, penalizes unresolved critical/high issues (25/10 points per issue normalized by total) |
| Pending-age health | 15% | Penalizes pending issues older than seven days as a share of all scoped issues |
| Recurrence health | 10% | Based on share of issues with multiple linked citizen reports, with service-defined floor |

Fewer than five scoped issues yields insufficient data rather than a numeric score. The score is not an official municipal index. Tests demonstrate formula behavior on controlled records only; no live score is claimed.

## 9. Reproducibility and setup

### 9.1 Backend tests

From the repository root, using the existing environment:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/python -m pytest -q
```

The test database is in-memory SQLite, isolated by fixtures. To run the application locally, install `backend/requirements.txt` in an appropriate virtual environment, copy `backend/.env.example` to the local `backend/.env`, and replace placeholders locally only. Do not commit credentials or put them in this report. The actual `backend/app/core/config.py` guard forces host `127.0.0.1`, port `5432`, user `civic_user`, and database `civic_db_test` while requiring a local password.

After setting valid local-only environment values and ensuring `civic_db_test` is available, run from `backend/`:

```sh
PYTHONPATH=. ../ctp_env/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
curl http://127.0.0.1:8000/health
```

The health endpoint queries the database and returns its current database name, requiring `civic_db_test`. This report did not execute it. The `.env.example` contains placeholders, not working credentials. The pothole checkpoint is a local ignored file and is not included in source control; use `YOLO_MODEL_PATH=ai/models/civic_yolov8n_pothole/best.pt` and `YOLO_CLASS_NAMES=pothole` in the backend process environment to load it. XLM-R and E5 model assets remain unavailable.

### 9.2 Flutter checks

From `frontend/` in an environment with a writable Flutter SDK cache:

```sh
flutter pub get
flutter analyze
flutter test
```

On 7 December 2026, `flutter analyze` completed with no issues and `flutter test` passed all 13 tests after Flutter was allowed to update its SDK cache. These are static and test-suite checks, not a physical-device run.

### 9.3 Optional AI preparation

The pothole-only path has been prepared and trained. To repeat it, use the exact dependency versions in `ai/requirements-yolo-training.txt`, regenerate the ignored working copy, and run:

```sh
python3 -m pip install -r ai/requirements-yolo-training.txt
python3 ai/scripts/prepare_pothole_dataset.py
python3 ai/scripts/train_civic_yolo.py \
  --data ai/datasets/civic_yolo_pothole/data.yaml \
  --weights ai/yolov8n.pt --epochs 15 --imgsz 640 --batch 4 --device cpu \
  --runs-dir /tmp/ctp-yolo-runs --allow-subset --allow-unverified-groups
```

No paid subscription was used or required. Public source links, licensing limitations and non-acquisition reasons appear in `DATASET_AND_LICENSE_REPORT.md`. Do not treat generic `ai/yolov8n.pt` as civic weights. The test-split reuse caveat applies to this run; use a new held-out set for final independent evaluation.

## 10. Limitations and future work

1. Locate and document the TFLite model's training source, class definitions, licenses and preprocessing provenance.
2. Assemble licensed garbage, waterlogging and streetlight-fault image data. Resolve class-definition gaps; audit per-image TACO rights. Build source-group-safe splits and keep a fresh independent test set untouched.
3. Improve the pothole detector using reviewed development data; only report independent estimates after evaluating once on a new held-out test cohort. Build a multi-class model only after all class annotations and licenses are verified.
4. Obtain a licensed, relevant multilingual complaint text corpus before fine-tuning XLM-R. Evaluate with a separate holdout and confusion matrix.
5. Download E5 weights locally only if desired. Create human-labeled duplicate/nonduplicate pairs, calibrate on development data, freeze threshold, then evaluate once on held-out pairs. Continue the rule-based fallback until results justify enabling semantic matching.
6. Run integrated API+database and physical-device/browser tests after configuring local `civic_db_test` credentials and the optional model environment.
7. If reporting live data, verify that the API health endpoint names `civic_db_test`; label synthetic content and nonofficial scores clearly.

## 11. Screenshot placeholders

Insert genuine, unaltered project screenshots before submission. Caption each with the actual test/build environment and capture date. Do not present synthetic demo complaints as real municipal activity.

### Figure 1. Citizen complaint creation and image selection

`[PLACEHOLDER: Insert actual screenshot from a verified build. No screenshot was captured for this report.]`

### Figure 2. Complaint detail, status history and evidence

`[PLACEHOLDER: Insert actual screenshot from a verified build. Confirm evidence belongs to the shown complaint.]`

### Figure 3. Administrative issue review and assignment

`[PLACEHOLDER: Insert actual screenshot from a verified build.]`

### Figure 4. Public transparency dashboard

`[PLACEHOLDER: Insert actual screenshot from a verified build. Label demo data if present.]`

## 12. References

1. RDD2022 dataset record, Figshare: https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547
2. Road Damage Detector project: https://github.com/sekilab/RoadDamageDetector
3. TACO dataset repository: https://github.com/pedropro/TACO
4. FloodNet Supervised v1.0: https://github.com/BinaLab/FloodNet-Supervised_v1.0
5. Lamp State Detection dataset card: https://huggingface.co/datasets/ngocleltt/lamp-state-detection
6. `intfloat/multilingual-e5-small` model card: https://huggingface.co/intfloat/multilingual-e5-small
7. Ultralytics licensing information: https://www.ultralytics.com/license
8. Primary implementation and evidence: source paths in Section 2.3; test case and AI evaluation reports in this directory.

## Supporting reports

The companion reports in `docs/black-book-ai/` contain the full AI evaluation details, test-case evidence, dataset/license assessment, project inspection, friend handover, and standalone results tables. Retain them with this master report for the project handover.
