# Test results and measurement evidence

This file records the latest executed checks and distinguishes fixture tests,
read-only database inspection, model evaluation, and endpoint smoke calls.

## Recorded checks (9 December 2026)

| Check | Command / method | Result | Scope and limits |
|---|---|---|---|
| Backend suite | `cd backend && PYTHONPATH=. ../ctp_env/bin/pytest -q` | **96 passed, 6 warnings, 9.66 s** | Tests use in-memory SQLite fixtures; not PostgreSQL integration coverage. Warnings include upstream Starlette/httpx deprecations and a fixture transaction warning. |
| Flutter analyze | `cd frontend && flutter analyze` | **No issues found** | Static analysis only. |
| Flutter tests | `cd frontend && flutter test` | **13 passed** | Existing unit/widget tests. |
| Android release build | `cd frontend && flutter build apk --release` | **Passed**; `frontend/build/app/outputs/flutter-apk/app-release.apk` (58.6 MB) | Gradle completed in 224.6 s. Compiler emitted Java 8 source/target and plugin Kotlin migration warnings; no build error. |
| Flutter web release build | `cd frontend && flutter build web --release` | **Passed**; `frontend/build/web` | 47.7 s. WebAssembly dry-run warns that `flutter_secure_storage_web` uses unsupported legacy `dart:html`/`dart:js_util`; standard web output still completed. |
| Dataset validation | `ai/scripts/validate_civic_yolo_dataset.py /tmp/ctp-civic-multiclass/data.yaml --allow-subset --allow-unverified-groups` via isolated Python 3.12 environment | **1,106 images validated** | 753 train, 196 validation, 157 test; 0 corrupt, exact duplicates, or dHash <=4 near-duplicate pairs after excluding two reviewed background frames. Source capture groups are not fully verified. |
| YOLO training and test evaluation | `ai/scripts/train_civic_yolo.py ... --epochs 10 --imgsz 640 --batch 4 --device cpu --allow-subset --allow-unverified-groups` | **10/10 epochs completed; test evaluation completed** | Limited pothole + broad street-litter model. Test split is exploratory because the pothole test split had previously been viewed and the litter source uses parent-folder proxy grouping. Results are in `ai/reports/pothole_training_results.md`. |
| Actual YOLO checkpoint inference | `AIService.detect_objects_yolo` using `ai/models/civic_yolov8n_multiclass/best.pt` with `YOLO_CLASS_NAMES=pothole,garbage` | **Loaded; class map `{0:pothole, 1:garbage}`; returned detections on held-out samples** | Functional check, not a quality estimate. The checkpoint is local and Git-ignored. |
| AI analysis endpoint | FastAPI `TestClient` POST `/api/v1/reports/analyze-ai` with auth dependency overridden | **HTTP 200; TFLite and custom YOLO available; two garbage detections** | Did not write to PostgreSQL or create a report. First-call timings include model loading and are not end-to-end production latency. |
| Model status endpoint | FastAPI `TestClient` GET `/api/v1/ai/models` | TFLite and configured custom YOLO available; XLM-R unavailable; semantic duplicate detector disabled | Local configured checkpoint only; no database call. |
| PostgreSQL target check | SQLAlchemy `SELECT current_database(), current_user, inet_server_port()` before the rollback-only transaction | **`civic_db_test`, `civic_user`, port 5432** | Read-only identity check. Backend configuration pins connections to the test database. Prior schema inspection found application tables/columns and repository Alembic head `60c3a102958b`; no migrations were run in this pass. |
| PostgreSQL rollback-only E2E | FastAPI `TestClient` with SQLAlchemy outer transaction and savepoint-bound session; synthetic auth users, complaint+image, comment, assignment/status and retrieval; outer transaction rolled back | **Passed against `civic_db_test`**; TFLite and custom YOLO available; citizen-selected category preserved; media linked; status/history persisted inside transaction; post-rollback queries found zero test reports and users | No migration/schema changes. The synthetic upload was stored in `/tmp` and removed. PostgreSQL sequences can advance despite transaction rollback. `civic_db` was not used. |
| E5 local model smoke | `SemanticDuplicateService.model_status()` and `similarities()` with local multilingual E5 weights | **Loaded; illustrative cosine outputs 0.841, 0.918, 0.725** | Three synthetic examples only, not a duplicate-quality evaluation. Feature remains disabled by default; threshold 0.86 is uncalibrated. Weights are Git-ignored. |
| E5 complaint matching | Two nearby generated Drainage complaints (English query, Hindi passage) through the real complaint API and E5 matcher at configured threshold 0.86 | **Passed**; both reports linked to the same civic issue and related report count became 2 | Only one labeled-by-construction illustrative pair, not a precision/recall/F1 evaluation. Outer transaction rolled back and zero test users/reports remained. |
| YOLO response smoke | Real `AIService.detect_objects_yolo` using local two-class checkpoint on generated geometric and blank images | **Passed response contract**: class 0 `pothole`, confidence 0.6847, XYXY box; blank image returned no detections | Generated inputs only; no accuracy claim. |
| Script syntax | `python3 -m py_compile ai/scripts/prepare_plitterstreet_subset.py ai/scripts/train_civic_yolo.py` | Passed | Syntax check only. |
| Diff whitespace | `git diff --check` | Passed | No commits or pushes. |

## Prior results and model-quality limits

- The 96-pass run above was the latest at the time this 9 December section was recorded. A later full run is recorded below. See `docs/black-book-ai/TEST_CASES_AND_RESULTS.md` for historical scenarios.
- TFLite's six local samples are functional calls only, not labeled evaluation. Two visually inspected garbage images produced unrelated labels; no TFLite accuracy metrics are available.
- The 10-epoch YOLO detector has only pothole and broad garbage classes. Its metrics are exploratory and should not be presented as real-world accuracy. It does not include waterlogging or damaged streetlight.
- XLM-RoBERTa now has a local checkpoint trained on generated synthetic texts; its 1.0000 test metrics are not estimates of real-world performance. CivicDex has duplicate/split leakage and broad category mappings, so it was not used for training or evaluation.
- E5 multilingual weights are locally present and real inference is verified, but no labeled civic duplicate-pair set exists for threshold calibration or precision/recall/F1. Semantic quality metrics remain unavailable.
- PostgreSQL E2E writes were made only within a rollback-only outer transaction on `civic_db_test`; the API unit suite still uses in-memory SQLite and is reported separately.

## Latest AI implementation verification (10 December 2026)

| Check | Command / method | Result | Scope and limits |
|---|---|---|---|
| Full backend suite | `PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests -q` | **114 passed, 6 warnings, 19.87 s** | Fixtures use in-memory SQLite. No PostgreSQL connection or write. Warnings are Starlette/httpx deprecations and an existing rollback fixture warning. |
| Focused AI / NLP / duplicate suite | Command recorded in `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md` | **41 passed, 1 warning, 6.73 s** | Includes actual local XLM-R inference across 21 functional English/Hindi/Hinglish prompts and authenticated `/api/v1/reports/analyze-ai`; synthetic prompts verify execution, not independent quality. |
| NLP held-out evaluation | `ai/scripts/train_civic_nlp.py` final report `ai/reports/civic_nlp_synthetic_v1_evaluation.json` | **252 synthetic test texts; accuracy, macro precision/recall/F1, weighted-F1 all 1.0000** | Generated/template data only; not a real-world estimate. Test split evaluated once after validation-based checkpoint selection. |
| NLP local timing | Same evaluation report | **Warm local CPU model call median 79.19 ms, p95 80.34 ms** | 3 warmups, 25 calls. Excludes API, preprocessing outside the model call, and network latency. |

The 10 December checks do not supersede the earlier Flutter build results;
Flutter analysis/tests/build were not rerun during this AI-only pass.

## Legacy database safety note

The backend continues to force application and migration configuration to
`civic_db_test`. An earlier requested inspection queried legacy `civic_db` in
a read-only transaction: it contains `users`, `posts`, `comments`, and
`alembic_version`, with a revision not present in the repository graph. Its
`comments.post_id` schema does not match current report comments. Neither
database was modified. Do not point the application at `civic_db` or migrate
that legacy schema in place; use an approved disposable clone and a reviewed
bridge plan first.

## Reproducible commands

From repository root:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/pytest -q
cd ../frontend
flutter analyze
flutter test
```

Training and dataset commands, configuration, metrics and limitations are
recorded in `ai/reports/pothole_training_results.md` and
`ai/reports/model_expansion_dataset_audit.md`.


## Latest full suite (10 December 2026)

Command: `PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests -q`

Result: **117 passed, 6 warnings in 21.41 s**. The run used in-memory SQLite
fixtures; it did not connect to or modify `civic_db`, `civic_db_test`, or the
production database. Warnings were Starlette/httpx deprecations and an existing
SQLAlchemy transaction rollback fixture warning.

Focused AI/NLP/duplicate suite after the fusion extraction: **44 passed, 1
warning in 8.75 s**, using the command in
`docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`. This focused run and the
full suite both use test fixtures, not a live database.


## Latest addendum verification (11 December 2026)

- Backend full suite: **121 passed, 6 warnings in 20.93 s**.
- Focused AI/transparency suite: **25 passed, 1 warning in 6.95 s**.
- Flutter analysis: no issues; Flutter tests: **13 passed**.
- The production health endpoint returned `civic_prod`; public stats returned 2 reports/2 issues. These were read-only observations.
- Local `civic_db_test` aggregate inspection used `SET TRANSACTION READ ONLY`. `civic_db` was also inspected read-only for legacy table counts; neither database was changed.
- No deploy, migration, seed or production complaint submission was run.
