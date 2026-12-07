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
| NLP-01 | Text category | English civic narrative | Trained classifier emits label | Expected model directory absent; `available=false` | Pass for missing-model behavior; `test_ai_text_classifier_reports_missing_model_explicitly` |
| NLP-02 | NLP quality | Labeled held-out complaint text | Compute precision/recall/F1/confusion matrix | No checkpoint or labeled corpus | Not measurable |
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

Existing API tests cover citizen report submission, uploads, citizen-selected category precedence, duplicate issue linking, administrative assignment/status/resolution evidence, and persisted response behavior on SQLite fixtures. They do not run the FastAPI endpoint against PostgreSQL with the YOLO model enabled. The direct real-checkpoint test covers the actual AI service, not a live API + database transaction. No live database or `civic_db` was opened or modified.
