# Test cases and results

Run date: 7 December 2026. Backend checks use only the in-memory SQLite fixtures defined in `backend/tests/conftest.py`. No PostgreSQL database is modified or queried. “Pass” means the specified software behavior was exercised; it does not establish model accuracy or production connectivity.

## AI and model cases

| ID | Feature | Input | Expected | Actual | Result / evidence |
|---|---|---|---|---|---|
| AI-01 | TFLite smoke | `ai/test_images/sample2.jpg` | Model loads and returns a category | `Pothole/Road Damage`, raw label `pothole`, score 1.0 | Pass; direct inference and `backend/tests/test_ai.py::test_ai_image_classification_real` |
| AI-02 | TFLite smoke set | Six bundled JPEGs | Each valid image yields output; outputs are recorded without asserting correctness | All six returned outputs; predictions listed in `AI_MODEL_EVALUATION_REPORT.md` | Pass: functional inference only, explicitly not accuracy evaluation |
| AI-03 | TFLite garbage-class example | `trash.jpg`, `trash2.jpg` | Category correctness would require labeled target images | Outputs were `Other` and `Drainage Problem` respectively | Not an accuracy pass; these filenames are not ground truth and show no validated garbage performance |
| AI-04 | TFLite unclear/unrelated | No curated labeled unclear image is supplied | Honest uncertainty/abstention should be checked against known unrelated input | No valid labeled negative sample available | Not testable as accuracy/unclear detection |
| AI-05 | TFLite invalid image | `b'not an image'` | Return unavailable/error without a prediction | `available=false`, null category/confidence | Pass; direct call |
| YOLO-01 | One supported object | Requires custom civic checkpoint and labeled test image | One supported detection with class and box | Not run: no custom checkpoint; `ultralytics` unavailable | Blocked |
| YOLO-02 | Multiple supported objects | Requires custom checkpoint and multi-object image | Each supported object returned | Not run | Blocked |
| YOLO-03 | No supported objects | Requires custom checkpoint and reviewed negative image | Empty detections | Not run | Blocked |
| YOLO-04 | Invalid image | Requires loadable detector | Unavailable/error, no detections | Detector not installed/configured; code path has general error response but no real run | Not verified |
| YOLO-05 | Checkpoint unavailable | No custom path configured | Report analysis should not claim civic detections | Custom detection is marked unavailable | Pass in model-status API test; real YOLO load/inference not tested |
| NLP-01 | Text category | English/Hindi/Hinglish civic narratives | Trained classifier emits category | Local synthetic-trained XLM-R checkpoint loaded; 21 functional prompts and authenticated API route passed | Pass for functional inference; does not measure real-world quality |
| NLP-02 | NLP quality | Held-out generated synthetic texts | Compute precision/recall/F1/confusion matrix | 252 synthetic test texts, 36 per class; each metric 1.0000 | Measured once; template-generated data is not an independent real-world evaluation set |
| DUP-01 | Rule duplicate | Same category, nearby location and similar description | Link to existing issue | Covered by civic issue duplicate scenario test | Pass; `test_scenario_1_and_2_duplicate_civic_issue_detection` |
| DUP-02 | Same category, distant location | Distant point | Create a new issue | Covered by `test_different_location_creates_new_civic_issue` | Pass |
| DUP-03 | Nearby, different category | Category incompatibility | Do not link incompatible category | Rule and semantic policy tests cover category gate | Pass for code behavior; semantic test uses a stub |
| DUP-04 | Multilingual semantic pair | Stubbed encoder scores a designed cross-language pair | Similarity policy can accept score above provisional threshold | Controlled stub returns acceptance | Pass policy-only; not a real multilingual model test |
| DUP-05 | Unrelated semantic text | Stub score below threshold | Do not link | Low score does not link, even when close | Pass policy-only |
| DUP-06 | Semantic model absent | Enabled option, no local model/dependency | Fall back to legacy rule matching without network download | Missing model path does not download; fallback behavior tested | Pass policy-only |
| DUP-07 | Duplicate quality metrics | Independently labeled pairs | Compute precision, recall, F1, FP/FN | No independent pair set | Not measurable |

## Application workflow and civic features

| ID | Feature | Input | Expected | Actual | Result / evidence |
|---|---|---|---|---|---|
| APP-01 | Valid report submission | Authenticated citizen, valid JSON report | Persist report and create/link civic issue | Backend report/issue API tests pass with SQLite fixtures | Pass; `test_create_report_json`, `test_create_report_multipart_with_image` |
| APP-02 | Mandatory fields missing | Omit required description/location | Validation error; no report | Endpoint rejects missing description/coordinates with HTTP 422; report test suite passed | Pass; backend suite |
| APP-03 | Upload image failure | Oversized/invalid upload | Reject safely; do not claim successful stored evidence | Upload validation tests pass | Pass; `test_reject_oversized_image` and civic issue image rejection test |
| APP-04 | AI/citizen category disagreement | Citizen selects category while AI advises another | Citizen selection remains authoritative | `ReportService.create_report` uses submitted category when non-empty; backend report flow tests pass | Pass by code and tests; disagreement fusion separately tested with stubs |
| APP-05 | Successful issue creation | Valid citizen report | Report linked to existing/new issue and persisted | Report and civic issue integration tests pass on SQLite | Pass; backend suite |
| APP-06 | Status and resolution history | Admin assignment/resolution; citizen retrieval | Persist status, history, evidence and expose to citizen | Assignment, resolution evidence/history and citizen visibility tests pass on SQLite | Pass; `test_admin_can_assign_department_without_field_worker`, `test_admin_resolution_multipart_persists_evidence_and_history`, `test_citizen_sees_admin_assignment_and_persisted_resolution` |
| CIV-01 | Valid ward/locality data | Fixture records with stored location fields | Statistics filtered to stored values only | Database-derived transparency tests pass | Pass; `test_transparency_statistics_include_database_derived_locality_counts` |
| CIV-02 | Missing/invalid ward | Missing fields | Do not fabricate ward assignment | No live DB audit performed; schema fields may be nullable; no ward accuracy metrics established | Not demonstrated against live records |
| CIV-03 | Resolved/pending issue | Fixture statuses | Counts and score follow service rules | Civic health tests pass on fixture data | Pass as code-level/SQLite behavior; not live municipal data |
| CIV-04 | Numeric score threshold | Fewer than five issues | Return insufficient data, not fabricated numeric score | Implemented and covered by health-score tests | Pass in tests; score is a project index, not official measure |

## Automated suite and tool status

- Backend: `cd backend && PYTHONPATH=. ../ctp_env/bin/python -m pytest -q` → **86 passed, 6 warnings in 9.54s** (rerun during final documentation audit).
- AI test module is included in that full run. It contains actual TFLite smoke inference, missing XLM path response, API response checks, and YOLO response-shape tests with a controlled fake model. The fake YOLO response test is not detector performance evidence.
- Flutter commands were attempted: `flutter analyze` and `flutter test` in `frontend/`. Both stopped before executing because Flutter could not write `engine.stamp.tmp` / `engine.realm` under `/opt/homebrew/share/flutter/bin/cache` (`Operation not permitted`). Therefore this audit does not claim fresh Flutter results.
- YOLO dataset preflight was attempted, but exited before data validation because PyYAML is absent (`ModuleNotFoundError: yaml`). Separately, inspection confirmed `ai/datasets/civic_yolo` is absent, so training/test data are not present. No packages were installed to bypass this.
- The direct TFLite measurements are reproducible using the exact six-image and 10-repeat commands in `AI_MODEL_EVALUATION_REPORT.md`. The warm 6.03–9.26 ms range is per `AIService.classify_image` call on this machine, including decode/preprocessing and inference; it does not measure API/network/application response time.
- `git diff --check` passed.

## Evidence cautions

There is no persistent machine-generated test log artifact. Re-run the commands above to produce fresh terminal output. All report test evidence refers to the test function names and outputs of this inspection. Backend tests use isolated SQLite and do not establish `civic_db_test` connectivity or production behavior.

## Follow-up execution results (7 December 2026)

These results supersede the earlier blocked/missing-data status above where noted.

### Backend and Flutter

| Command | Result | Scope |
|---|---|---|
| `cd backend && PYTHONPATH=. ../ctp_env/bin/python -m pytest -q` | **89 passed, 6 warnings in 9.69 s** | All tests use in-memory SQLite fixtures; no PostgreSQL connection. Warnings are upstream Starlette/httpx deprecations and one SQLAlchemy fixture rollback warning. |
| `cd frontend && flutter analyze` | **No issues found** | Completed after permitting Flutter to update its SDK cache under `/opt/homebrew/share/flutter`. |
| `cd frontend && flutter test` | **13 passed** | Flutter unit/widget test suite. |
| Dataset preparation + validator | **Passed: 665 images, 665 labels, 1,739 pothole boxes** | 465/133/67 train/validation/test; zero empty labels; zero exact or pHash <=4 near-duplicate candidates; source groups unavailable. |
| `git diff --check` | Passed on follow-up working tree | Whitespace check only; does not assess runtime correctness. |

### Real YOLO service smoke checks

The actual `backend/app/services/ai_service.py` loader/inference methods were run in Python 3.13 with the newly trained local `best.pt`, Ultralytics 8.3.0, and PyTorch 2.7.0. The model class map was checked as `{0: pothole}` and one cached instance was reused. It returned one box on one source-test image and two boxes on another. Malformed image bytes returned `available=false` with an empty detection list. A blank white 640x640 image incorrectly returned a pothole box at confidence 0.3245; black and gray synthetic negatives also produced detections. This is an observed false-positive failure, not a passing no-detection test. The explicit empty-list/no-detection branch passes only the existing controlled fake-model unit test (`test_yolo_no_detections_and_invalid_image_are_reported`). Raw service smoke output is `ai/reports/pothole_service_inference_smoke.json`.

The source-test performance metrics (precision 0.6609, recall 0.6062, mAP@0.5 0.6644, mAP@0.5:0.95 0.3747) are reproducibly generated by `ai/scripts/train_civic_yolo.py` and recorded in `ai/reports/pothole_training_metrics.json`. They are exploratory because a one-epoch smoke run had already viewed that test split. No independent estimate or four-class result is claimed. The source dataset has no capture-group metadata.

### End-to-end workflow boundary

Existing API tests cover citizen report submission, uploads, citizen-selected category precedence, duplicate issue linking, administrative assignment/status/resolution evidence, and persisted response behavior on SQLite fixtures. They do not run a complaint transaction against PostgreSQL with YOLO enabled. A read-only PostgreSQL check separately inspected both the configured test database and the legacy database; neither was modified. The AI model route smoke described below used TestClient without database writes.

## Follow-up verification and expanded model (8 December 2026)

These measured outcomes supersede older statements above when the date and
scope match. Database inspection remained read-only; there were no writes or
migrations.

| Case | Method | Result | Evidence boundary |
|---|---|---|---|
| Backend suite | `cd backend && ../ctp_env/bin/python -m pytest -q` | **96 passed, 6 warnings, 10.97 s** | In-memory SQLite fixtures only. |
| Flutter analyze / tests | `cd frontend && flutter analyze && flutter test` | **No issues; 13 tests passed** | Static/unit/widget checks; no physical-device or Flutter web release build in this run. |
| Two-class dataset preflight | `ai/scripts/validate_civic_yolo_dataset.py /tmp/ctp-civic-multiclass/data.yaml --allow-subset --allow-unverified-groups` in the isolated YOLO environment | **1,106 images validated**; 753/196/157 train/validation/test; no corrupt files, exact duplicates, or dHash <=4 near-duplicate pairs | Source-group verification remains partial; pothole source groups are absent, pLitterStreet grouping uses parent-folder proxies. Two pLitterStreet near-duplicate background frames were excluded from the temporary subset. |
| Two-class YOLO training/test | `ai/scripts/train_civic_yolo.py`, 10 epochs, 640px, batch 4, CPU, seed 42; exact command in `ai/reports/pothole_training_results.md` | Completed 10/10 epochs and evaluated test split. Combined P=0.5340, R=0.3878, mAP50=0.4144, mAP50-95=0.2201 | Exploratory, not an independent real-world estimate. Per-class garbage recall 0.2063. |
| Custom YOLO AIService inference | Configured `YOLO_MODEL_PATH=ai/models/civic_yolov8n_multiclass/best.pt`, `YOLO_CLASS_NAMES=pothole,garbage`; called actual loader and inference | Model class map `{0:pothole, 1:garbage}`; returned garbage/pothole boxes on test samples | Functional smoke. No full complaint submission. Model is ignored by Git and not enabled by default. |
| `/api/v1/reports/analyze-ai` | FastAPI `TestClient` multipart POST with local auth dependency override | HTTP 200; image and object analysis reported `available`; returned two class-1 garbage detections with timing metadata | No database connection/write in endpoint call. Cold YOLO load dominated request duration; not a live-network benchmark. |
| `/api/v1/ai/models` | FastAPI `TestClient` GET with the local custom-model environment | TFLite and custom YOLO available; XLM-R unavailable due to absent model directory; semantic E5 disabled | Availability reflects loadable local weights for this configured TestClient process. |
| PostgreSQL read-only query | SQLAlchemy read-only transaction querying `current_database()`, `current_user`, `inet_server_port()` | `civic_db_test`, `civic_user`, 5432 | No records, schema, or database configuration changed. Existing ORM schema/readiness was inspected read-only. |
| Script and working tree | `python3 -m py_compile ai/scripts/prepare_plitterstreet_subset.py ai/scripts/train_civic_yolo.py`; `git diff --check` | Passed | Syntax/whitespace checks only. No commit or push. |

### Model limitations confirmed

- TFLite: the six-image set remains functional inference only. Visual review
  found apparent garbage disagreements for `trash.jpg` and `trash2.jpg`, but
  no labels or accuracy evaluation exist.
- YOLOv8: only pothole and broad street litter/garbage have weights. The 10-
  epoch run is short, data are limited, and the test split is not independent.
  No damaged-streetlight or waterlogging class is trained.
- XLM-RoBERTa: a local checkpoint trained on 2,450 generated synthetic
  examples now exists. Its held-out synthetic metrics are all 1.0000, but no
  independently sourced human-labeled corpus exists to estimate real-world
  quality. The checkpoint remains local and Git-ignored.
- Semantic duplicate detection: local multilingual E5 weights are now present
  and actual inference has been verified. Existing tests verify
  fallback/threshold policy using controlled encoders, not embedding quality;
  the option remains disabled by default until labeled-pair evaluation.
- PostgreSQL: the backend remains pinned to `civic_db_test`. Backend tests do
  not use PostgreSQL; read-only connectivity does not establish full
  complaint-to-database integration with the custom YOLO model enabled.

## Follow-up integration check (9 December 2026)

| Check | Method | Result | Limitations |
|---|---|---|---|
| PostgreSQL-backed API workflow | Authenticated FastAPI `TestClient`; synthetic report with generated image; TFLite + local two-class YOLO; comment; admin status updates; report retrieval; SQLAlchemy savepoint session inside an outer transaction | Passed on `civic_db_test`; report category stayed citizen-selected; image media linked to report; status history and comment visible; statuses reached `IN_PROGRESS` and `RESOLVED` | Outer transaction rolled back; follow-up queries found zero test report/user rows. No schema changes. The API test suite itself still uses in-memory SQLite. |
| E5 inference | Actual `SemanticDuplicateService.model_status()` and `.similarities()` with local `intfloat/multilingual-e5-small` | Model loaded; example cosine values 0.841, 0.918, 0.725 | Three illustrative synthetic examples only. No precision/recall/F1 or threshold validation. |
| E5 API matching | Real model enabled at threshold 0.86; two nearby generated Drainage complaints with English/Hindi descriptions posted through FastAPI | Both reports linked to the same civic issue; related report count was 2 | Single constructed duplicate pair only. Outer `civic_db_test` transaction rolled back and no records remained; not a quality evaluation. |
| Flutter regression checks | `flutter analyze`; `flutter test` | No analysis issues; 13 tests passed | No physical-device run in this check. Android release build is recorded in `docs/final-handover/TEST_RESULTS.md`. |
