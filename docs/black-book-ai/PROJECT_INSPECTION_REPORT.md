# Project inspection report

**Inspection date:** 7 December 2026
**Repository:** `ai-completion` branch; existing working-tree changes preserved.
**Scope:** read-only inspection and local verification; no database connection, migration, dataset download, model training, or production-data change was performed.

## System overview

The application is a Flutter client (`frontend/`) and a FastAPI service (`backend/`) backed by PostgreSQL in normal development. The backend exposes versioned REST routes below `/api/v1`; tests replace the database dependency with an in-memory SQLite database (`backend/tests/conftest.py`). Do not confuse these tests with a live `civic_db_test` verification. Runtime settings and the development example are intended to use `civic_db_test`; the live database was not contacted in this audit.

The report lifecycle is: authenticated citizen submits description, selected category, coordinates and optionally a photo → backend stores media and extracts EXIF/location metadata → AI analysis supplies advisory category signals → citizen-selected category is retained when present → report is committed and linked to an existing compatible nearby civic issue or a new issue → status changes and audit history are persisted. Linked reports represent citizen reports of a unique issue, rather than necessarily separate issues.

## Current implementation status

| Component | Status | Available artifact | In the complaint workflow? | Verified here |
|---|---|---|---|---|
| TFLite image classifier | Implemented, operational for inference; accuracy unverified | `ai/model/civic_model.tflite`, `ai/model/labels.txt` | Yes, through `AIService.analyze_report` during report creation and AI-analysis endpoint | Real inference on six bundled images; invalid bytes handled as unavailable. No ground-truth evaluation. |
| YOLOv8 | Loader/inference scaffolding only for this civic task | `ai/yolov8n.pt` is generic pretrained weights; no civic checkpoint | Only if a custom checkpoint path is configured; otherwise report analysis returns unavailable | Not run: `ultralytics` absent and no custom checkpoint/dataset. Generic weights are not civic performance evidence. |
| XLM-RoBERTa text classifier | Loader/inference scaffolding; trained civic model unavailable | Expected `ai/model/civic_nlp_model/` is absent | Yes, it is attempted when report text is supplied; failure returns unavailable and image classification may still contribute | Missing-model behavior tested. No real text inference or NLP metrics. |
| Semantic multilingual duplicate matching | Optional implementation, disabled by default | Expected local E5 model absent | Yes, only when explicitly enabled; otherwise legacy rule matcher runs | Policy tests use stub embeddings only. Real Sentence Transformers model is absent; not validated. |
| Rule-based duplicate/related matching | Implemented | No learned model needed | Yes, during report-to-issue linkage | Backend issue/report tests pass using SQLite fixtures. |
| Complaint/API workflow | Implemented | FastAPI, SQLAlchemy and existing media storage | Yes | Full backend suite passes on isolated SQLite fixtures; no live PostgreSQL verification. |

## AI request flow and code map

- `backend/app/api/v1/endpoints/reports.py`: authenticated report submission and `/reports/analyze-ai` endpoint.
- `backend/app/services/report_service.py`: saves optional upload, obtains image bytes/path, extracts EXIF and location validation, calls AI analysis, preserves a supplied citizen category, creates `Report`, media and initial history, then links to a `CivicIssue` and commits.
- `backend/app/services/ai_service.py`: lazy local TFLite and XLM-R loaders; optional YOLO loader and detection; multimodal advisory fusion. Current text/image class disagreement yields no suggested category. Agreement does not boost raw scores. Returned confidence is explicitly uncalibrated.
- `backend/app/services/civic_issue_service.py`: category-compatible geographic candidate selection, legacy Jaccard text score and close-distance rule; optional semantic match first when enabled and inferable.
- `backend/app/services/semantic_duplicate_service.py`: local-only E5 loader/inference; does not download at runtime.
- `backend/app/models/report.py`: report, civic issue, media, and status/audit records.
- `backend/app/services/ward_service.py` and `backend/app/api/v1/endpoints/transparency.py`: ward lookup/boundary and public aggregate endpoints.
- `backend/app/services/civic_issue_service.py::calculate_civic_health_score`: Civic Health Score computation.

## Ward assignment and civic score

The model carries optional ward/locality fields; location enrichment/ward boundary support is not proof every complaint has a verified ward. Missing locality/ward must remain unassigned rather than guessed. The public transparency API filters from stored civic issue fields.

The existing score only returns a numeric result when at least five issues are in scope. It combines resolution score (30%), handling score (20%), severity health (25%), pending-age health (15%), and recurrence health (10%). Resolution uses resolved or closed issues; handled uses assigned, in-progress, resolved or closed. Severity health penalizes unresolved critical/high issues; pending-age health penalizes pending issues older than seven days; recurrence health reflects issues with multiple linked reports. Ratings are thresholds in the service. This is a project-defined index, not an official municipal score. Formulas and labels are in `backend/app/services/civic_issue_service.py::calculate_civic_health_score`.

## Environment and reproducibility

The local Python environment used for checks is `ctp_env` (Python 3.12.15, macOS 15.5 arm64). Installed: pytest, Pillow and `ai_edge_litert`; absent: `ultralytics`, `torch`, `transformers`, `sentence_transformers`, TensorFlow, and PyYAML. Optional AI dependencies are listed in `backend/requirements-ai-optional.txt`, but were not installed for this inspection. No database was contacted.

From repository root, the backend suite was run with:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/python -m pytest -q
```

Initial audit result: **86 passed, 6 warnings**. The follow-up execution rerun passed 89 tests. All backend suite runs use the in-memory SQLite fixture and drop only fixture-owned tables. Flutter was initially blocked by the SDK cache, then passed after allowing its cache update; follow-up results are recorded below.

## Known limitations

There is no independent held-out labeled text/pair set, civic XLM-R checkpoint, or four-class YOLO dataset in this repository. Sample images and test stubs cannot substantiate TFLite accuracy, semantic-match quality, or NLP F1. The downloaded pothole dataset and exploratory metrics are documented in the follow-up section below. No live production or development PostgreSQL contents were read. See the companion reports for evaluation boundaries, dataset/licensing notes, and handover steps.

## Follow-up implementation update (7 December 2026)

This audit began as read-only. The separately authorized implementation phase that followed prepared the user-provided dataset and trained a local pothole-only model. Existing application changes and documents were preserved.

| Component | Current status | Verified evidence / limit |
|---|---|---|
| TFLite | Implemented; functional inference tested | Six bundled images returned outputs; no ground-truth labels, so no accuracy claim. |
| YOLO pothole | Partially implemented; real checkpoint inference tested | 15 CPU epochs; model loads via `AIService`, returns single/multiple boxes, and reports malformed images unavailable. Blank white input produced a false positive. Source-test metrics are exploratory after earlier test-split viewing. |
| YOLO four-class | Planned / incomplete | Export has only class ID 0 `pothole`; no usable garbage, waterlogging or faulty-streetlight box labels were acquired. |
| XLM-RoBERTa | Partially implemented, model unavailable | Loader/fallback exists; no local civic model or suitable labeled corpus. |
| Semantic duplicate embeddings | Partially implemented, real inference unavailable | Optional E5 implementation and policy tests exist; tests use fake embeddings; no local encoder or independent labeled-pair evaluation. |
| Rule-based issue linking | Implemented; fixture-tested | Category/location/text rules remain active; no quality estimate without labeled pairs. |
| Backend suite | Tested | 89 passed, 6 warnings against in-memory SQLite. No live PostgreSQL connection. |
| Flutter checks | Tested | `flutter analyze` reports no issues; all 13 Flutter tests pass. |

Current dataset counts, run environment, metrics, confusion matrix, prediction errors and checkpoint hash are in `ai/reports/pothole_dataset_validation.md`, `ai/reports/pothole_training_results.md`, and `docs/research-paper/RESEARCH_PAPER.md`. No database connection or migration was made; application tests use SQLite fixtures. This update does not change the Civic Health Score formula or claim real municipal deployment.
