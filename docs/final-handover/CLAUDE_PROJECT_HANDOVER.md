# AI Civic Intelligence & Transparency Platform — Technical Handover

**Snapshot:** 11 December 2026
**Repository:** `rushi4302/ctp`
**Working branch at inspection:** `ai-completion`
**Audience:** incoming project partner / Claude development session

This document describes repository behavior and the limited live checks made on 11 December 2026. “Implemented” means source code exists; it does not by itself mean a provider deployment or workflow was verified. No secrets are included. Existing detailed reports are linked throughout; they remain the source for complete training logs, academic material, and earlier test history.

## 1. Project and users

The product is a Flutter mobile/web client with a FastAPI REST backend and PostgreSQL storage. Citizens register, submit an issue report with description, chosen category, location and optional photo, then track its status and evidence. Administrators and municipal users review reports, link reports into unique civic issues, assign departments/workers, update progress, and record resolution. Public users can inspect aggregate transparency statistics, locality information, the project-defined Civic Health Score and a public map. Contractors and field workers have role-specific API paths, but a separate contractor client workflow is not a required project deliverable.

Synthetic demonstrations are not citizen reports. Existing synthetic records must remain identifiable and excluded from public civic metrics. The score is a project index, not an official municipal measure.

## 2. Frontend architecture and navigation

Flutter source is in `frontend/lib/`. `frontend/lib/main.dart` starts the application; `frontend/lib/app/router/app_router.dart` defines GoRouter navigation. Feature areas include:

- `features/public/`: public landing page.
- `features/auth/`: registration, login, profile and password recovery; Riverpod auth provider is in `features/auth/providers/auth_provider.dart`.
- `features/feed/`: home, report lists, citizen reports and report detail.
- `features/post/`: complaint capture/submission, camera preview, photo, GPS and metadata review.
- `features/municipality/`: authorized municipal issue dashboard and detail views.
- `features/transparency/`: public locality filter, statistics, score cards and locality breakdown.
- `features/maps/`: FlutterMap/OpenStreetMap public reports and single-location maps.

`core/network/api_client.dart` configures Dio and attaches the stored bearer token. `core/constants/api_constants.dart` reads compile-time `API_BASE_URL`; it appends `/api/v1`. No production frontend origin is recorded in this repository. The public backend URL is confirmed below. The frontend page was reported by the user as deployed, but its exact Cloudflare Pages URL was not available for independent verification in this inspection.

### Complaint submission and AI feedback

`features/post/screens/create_report_screen.dart` keeps the selected image bytes and sends them as a multipart `image` field through `ReportService.analyzeAI` in `core/services/report_service.dart`. The category remains the citizen’s choice; an AI suggestion only updates it when the citizen taps **Use suggestion**. The API parses the same multipart key and passes those bytes to `AIService`.

This addendum updates feedback to show a successful prediction, partial analysis with unavailable checks listed, no supported model output/model unavailability, invalid image, or API/network failure. It only shows server-side timing when at least one model ran; that measurement excludes network delay. Invalid image bytes are rejected by the API before model inference. The deployed version has not been redeployed with these local changes.

## 3. Backend structure and API routes

FastAPI setup is `backend/app/main.py`; versioned routers are in `backend/app/api/v1/router.py`. SQLAlchemy models live in `backend/app/models/`, business logic in `backend/app/services/`, and request/response definitions in `backend/app/schemas/`.

Important route groups under `/api/v1`:

- Auth: `/register`, `/login`, `/me`, `/forgot-password`, `/reset-password`.
- Reports: `POST/GET /reports`, `GET/PATCH/DELETE /reports/{id}`, status, comments, upvotes, moderation, `/reports/analyze-ai`, `/reports/training-export`.
- Civic issues: list/detail, assignment, status, category/severity, resolve with evidence, reopen.
- Municipality: stats, report and issue review, status, ward stats.
- Transparency: `/transparency/stats`, `/health-score`, `/map`.
- AI: `/ai/models` reports actual model-loader availability.
- Additional route modules: users, posts, comments, likes, search, field worker and contractor.

The new invalid-image validation caps analysis payload at `MAX_UPLOAD_SIZE_BYTES` and returns 413 when exceeded or 422 for an unreadable image. This does not make an unavailable model available.

## 4. Authentication, roles and permissions

`backend/app/core/roles.py` defines `citizen`, `municipality`, `contractor`, `field_worker`, and `admin`. Public registration creates a citizen role; administrator creation is a separate secure script, `backend/scripts/create_admin.py`. Bearer JWT auth and role dependencies are in `backend/app/dependencies/`. Admin/municipal APIs use explicit role checks. Citizens can delete their own report only while it remains `SUBMITTED`; admins can delete any report. Deletion removes the database report and its dependent records/media references, and cleans uploaded files after commit. Status changes and resolution operations are persisted with history.

## 5. Complaint lifecycle, issue matching, assignment and resolution

`ReportService` saves submitted report/media, stores the chosen category, creates initial status history, and links the report to a compatible `CivicIssue`. `CivicIssueService` preserves one civic issue with multiple citizen reports, using category compatibility, geographic proximity and the existing normalized text/Jaccard rules. Optional multilingual E5 matching is gated by configuration; the rule matcher is the fallback. E5 is not enabled by default and its similarity cutoff has not been calibrated on a labeled corpus.

Admin/municipality APIs support assignment, valid status transitions, progress, resolution notes and evidence, reopening, and status logs. Field-worker routes exist for assigned work/progress/resolution, but the current product scope does not require a separate contractor dashboard. Tests exercise the core workflow against isolated SQLite fixtures; the current addendum did not create a production complaint.

## 6. Database schema, configuration and migrations

PostgreSQL is used in deployment. Principal model tables include `users`, `reports`, `civic_issues`, `report_media`, `report_status_logs`, `civic_issue_status_logs`, `comments`, and `upvotes`. Reports link to reporter, optional contractor, civic issue, media, comments, votes and status history. Civic issues hold category/status/severity, location/locality/ward, report count, assignment, resolution notes/evidence and resolution location/time. Alembic scripts are in `backend/migrations/versions/`.

The inspected chain has eight linear revisions, with `20261210_consent` as repository head, parent `60c3a102958b`. Its only upgrade change adds `reports.training_data_consent BOOLEAN NOT NULL DEFAULT false`; downgrade drops that column. `alembic history --verbose` was run without applying migrations. The production health endpoint confirmed the connected database name is `civic_prod`; this addendum did not query its Alembic revision.

Development configuration in `backend/app/core/config.py` pins application connections to local `civic_db_test`. Production accepts a remote database only and rejects loopback and database names `civic_db` and `civic_db_test`. Production connections require PostgreSQL SSL. No database was modified in this addendum.

## 7. Location, geocoding, locality and ward

`LocationService` in Flutter uses device location where granted and reverse geocoding for an address/locality. GPS permission is optional to viewing maps. Reports preserve submitted coordinates and locality metadata. `CivicIssueService` copies locality from linked reports; locality is not an official ward. `WardService` supports point-in-polygon assignment only when an official boundary GeoJSON is provided. No verified ward-boundary asset was found, so missing wards must remain unknown rather than inferred. The frontend maps use OpenStreetMap via `flutter_map`, with `latlong2` coordinates and OSM attribution.

## 8. Transparency dashboard and Civic Health Score

Public statistics count unique tracked civic issues separately from citizen reports, grouped by recorded locality/ward and status. Resolution rate is resolved plus closed issues divided by included unique issues. The score in `CivicIssueService.calculate_civic_health_score` uses unchanged weights: resolution 30%, response/handling 20%, severity health 25%, pending-age health 15%, recurrence health 10%. It returns `INSUFFICIENT_DATA` below five active issues. This threshold/formula is intentionally unchanged.

The live public API on 11 December returned 2 reports and 2 issues: one `Wagholi`, one `Synthetic Test Location`; both pending, 0% resolved. Its score was unavailable at two issues. The map response also showed two points, but the synthetic flag was false because the synthetic locality record lacked the title marker recognized by the old source. Local source changes now recognize explicit `Synthetic ...` locality labels and exclude marked synthetic issues from public stats, scores and map points. After that exclusion, the known production sample has one real issue; it remains below the score threshold. These changes are not live until deployed.

A read-only local `civic_db_test` inspection found 41 reports, 40 issues, with localities Dhanori 7, Kharadi 7, Lohegaon 7, Pune 4, Viman Nagar 7 and Wagholi 8; 36 issues have the existing synthetic-title marker. These local values are not production results. `civic_db` was also inspected in a read-only transaction: it contains `users` (1), `posts` (2), `comments` (0), and `alembic_version` (1), with no `reports` or `civic_issues` tables. No local records were copied to production.

## 9. AI models, artifacts, training and actual limits

Model loading and inference are in `backend/app/services/ai_service.py`; categorical advisory combination is in `multimodal_fusion_service.py`. Model status is separately queryable at `/api/v1/ai/models`.

| Component | Local status and evidence | Production status / limitation |
|---|---|---|
| TFLite image classifier | `ai/model/civic_model.tflite` plus `labels.txt`; six bundled-image functional smoke only, no accuracy labels. Suppresses `Homeless_people` from civic category suggestions. | Live status unavailable: image model/label files are absent from the container. |
| XLM-RoBERTa | Fine-tuned 7-class local checkpoint under ignored `ai/models/civic_nlp_xlm_roberta_v1/`; trained on 2,450 generated synthetic English/Hindi/Hinglish examples. Held-out synthetic metrics are 1.0000 and do not estimate real-world performance. | Live status unavailable: checkpoint directory absent. The roughly 1.1 GB weights are not in Docker; 512 MiB Render free instance is not a suitable runtime. |
| YOLOv8n pothole | Custom local 15-epoch pothole-only checkpoint; exploratory source-test P 0.6609, R 0.6062, mAP@0.5 0.6644, mAP@0.5:0.95 0.3747. Test split was previously viewed. | Live status unavailable: weights/dependencies absent. |
| YOLOv8n pothole + broad litter | Separate 10-epoch two-class candidate; exploratory combined P 0.5340, R 0.3878, mAP@0.5 0.4144, mAP@0.5:0.95 0.2201; garbage recall 0.2063. | Not included in container. No waterlogging/streetlight classes. |
| Multilingual E5 | Local inference verified; threshold 0.86 is provisional and no independent labeled duplicate-pair set exists. | Disabled in production and locally by default. |
| Rule duplicate matcher | Implemented, fixture-tested fallback; no independent benchmark. | Available when complaint linking runs, but no quality metrics. |
| Multimodal fusion | Text-only, image-only, pair agreement, disagreement, missing models and all-model behavior covered with functional tests. Does not average uncalibrated confidence. Citizen category remains authoritative. | No hosted model evidence; production analysis returns unavailable model states. No paired dataset to compare fusion combinations. |

The Render image in `Dockerfile.deploy` copies only `backend/app` and migrations. It excludes the root `ai/` asset directory. `backend/requirements.txt` contains LiteRT but does not include Transformers/PyTorch/Ultralytics runtime for XLM/YOLO. Live `/api/v1/ai/models` errors were: TFLite model or labels not found; XLM-R civic checkpoint directory not found; YOLO weights not found. The observed ~0.7 ms is the local server’s quick missing-asset check, not model inference or total user-visible latency. No model error was hidden by the API, but the old UI rendered all failed checks as a generic “No AI prediction”.

The displayed workflows now explain prediction, partial result, all-model unavailable, invalid image and network/API failure. They hide the misleading timing when no model ran. Do not claim hosted AI works until a compatible model package/runtime has been reviewed, deployed and verified. TFLite may be technically smaller but its provenance/license is undocumented; do not package it into a public image without rights review and a deployed inference test. XLM-R size and YOLO dependency/memory constraints make them unsuitable for this free backend as currently configured.

Detailed datasets, metrics, loss curves, false positives/negatives, model hashes and commands are in `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`, `ai/reports/pothole_training_results.md`, and `ai/reports/model_expansion_dataset_audit.md`.

## 10. Image storage

`StorageService` validates type/size, sends images to Cloudinary when all Cloudinary credentials are present, and fails closed in production if remote storage is not configured; local disk uploads are allowed only outside production. The user previously configured Cloudinary secrets for the deployment, but no end-to-end persistent upload/retrieval/restart test was performed in this addendum. Never log or copy secret values.

## 11. Live deployment architecture and verified state

- FastAPI: `https://civic-intelligence-api-x99i.onrender.com`. `/health` returned HTTP 200 and `{"status":"ok","database":"civic_prod"}` on 11 December 2026.
- PostgreSQL: Neon database identity `civic_prod` confirmed through that health route. Connection credentials are not included here.
- Frontend: user reports that the Flutter web app is deployed through Cloudflare Pages and showed the observed AI/dashboard issues. The exact Pages URL was not available in repository/provider tools during this inspection; ask the owner for it before issuing a public test link.
- Media: Cloudinary integration exists; current secret values and persistent retrieval are not verified here.
- No deployment was triggered from this addendum. Local fixes require an approved deployment before they appear on the public service.

## 12. Environment variable names (never values)

Application: `APP_NAME`, `APP_VERSION`, `APP_ENV`, `DEBUG`; database/auth: `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`; web: `CORS_ORIGINS`, Flutter build `API_BASE_URL`; uploads: `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_BYTES`; media: `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`; AI: `AI_MODEL_PATH`, `YOLO_MODEL_PATH`, `YOLO_CLASS_NAMES`, `SEMANTIC_DUPLICATE_ENABLED`, `SEMANTIC_DUPLICATE_MODEL_PATH`, `SEMANTIC_DUPLICATE_SIMILARITY_THRESHOLD`; geofence: `CIVIC_TARGET_CITY`, `CIVIC_LAT_MIN`, `CIVIC_LAT_MAX`, `CIVIC_LON_MIN`, `CIVIC_LON_MAX`, `LOCATION_DISCREPANCY_THRESHOLD_METERS`; mail: `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`, `MAIL_PORT`, `MAIL_SERVER`, `MAIL_FROM_NAME`. Use `.env.example` for descriptions/defaults. Do not commit `.env` or print values.

## 13. Tests and reproducible commands

From repository root:

```sh
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests -q
cd frontend && flutter analyze && flutter test
```

On 11 December: full backend suite **121 passed, 6 warnings in 20.93s**; focused backend AI and transparency tests **25 passed, 1 warning in 6.95s**; `flutter analyze` had no issues; Flutter tests **13 passed**. Warnings were Starlette/httpx deprecations and an existing SQLAlchemy fixture rollback warning. Tests use in-memory SQLite, not either PostgreSQL database. `alembic history --verbose` passed and showed head `20261210_consent`; no migration ran.

## 14. Current issue findings and fix status

1. **AI photo analysis:** Flutter sends bytes as multipart key `image`; the backend reads the same key. Locally tested multipart forwarding and invalid-image 422 behavior. Live model endpoint confirms all three models unavailable because model assets are missing from the Docker image. The UI’s generic state and misleading 0.7 ms label are fixed in source; not yet deployed.
2. **Public dashboard:** live data contains two issues; one has a synthetic test locality and was not flagged by old metadata. Score correctly withheld below five. New source recognizes the locality sentinel and filters synthetic rows from public stats/map/score while retaining records and formula. Tests pass; not yet deployed. No production data was altered.
3. **Demo-data seeding:** no production seeding performed or approved. Existing `backend/scripts/seed_demo_data.py` is for a controlled development/test database and uses clearly marked demonstration records. Review its current protections and image generation before running it; do not target production. There are not enough production non-synthetic records to display a numeric score.

## 15. Local-only artifacts and repository contents

Model weights and external snapshots under `ai/models/` are ignored by Git and total about 2.6 GB: fine-tuned XLM-R (~1.11 GB), XLM-R base (~1.12 GB), E5 (~471 MB), and three YOLO `best.pt` files plus the pothole `last.pt` (~5.6 MB each). Local `ai/datasets/` occupies about 100 MB; the generated NLP dataset is 568 KB. These are not all tracked on GitHub. Preserve local source test sets, dataset manifests, models and reports; do not add weights or raw datasets without a size/license audit.

Key local checkpoint SHA-256 values:
- `ai/models/civic_nlp_xlm_roberta_v1/model.safetensors`: `5b8fbcfd05b8fa798e6a18af8c95a9b120692743c4e6988a766e43338b95e9d7`
- `ai/models/civic_yolov8n_pothole/best.pt`: `d2f4d24448a0f283e6bb962a1e8be4ffe7caa3ddbf9a26e417f3cf4cea0e24be`
- `ai/models/civic_yolov8n_multiclass/best.pt`: `aacfe7cf4fade4c7f4b54979a9bdb589cfc92ffccbbf940ffc0d4bd4b6522ec4`
- `ai/models/civic_yolov8n_multiclass_finetuned/best.pt`: `2055159f02fee6f8289f6f89582cb079c77214f6c1c702b0aadfc86be6eb033f`
- `ai/models/multilingual-e5-small/model.safetensors`: `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`

## 16. Documentation and research materials

Keep `docs/black-book-ai/BLACK_BOOK_MASTER.md`, `AI_MODEL_EVALUATION_REPORT.md`, `BLACK_BOOK_RESULTS_TABLES.md`, `DATASET_AND_LICENSE_REPORT.md`, `PROJECT_INSPECTION_REPORT.md`, and `TEST_CASES_AND_RESULTS.md` with the academic package. Research paper material is under `docs/research-paper/`; existing Black Book PDFs are historical rendered versions and should be regenerated only when the owner requests a submission-ready update. Deployment documentation is under `docs/deployment/`.

## 17. Git handover state

The local handover branch is `claude-handover-20261211`, based on fetched `ai-completion` head `e3f9812`. Source checkpoint commit: `8bed43e78e679afc4adb2c59390322691ce7352d`. A separate documentation commit follows this source checkpoint. The branch did not exist on `origin` at the final read-only remote check; `origin/ai-completion` remained at `e3f981268e8c13a82ee831500f17687940464b61`. The branch has not been pushed. Push is held because a new branch may trigger a Cloudflare Pages preview deployment, and deployment was explicitly not authorized; no provider dashboard connection was available to verify preview behavior. Exclude `.env`, credentials, model weights, virtual environments, downloaded raw datasets and ignored artifacts from Git. No force-push or history rewrite was performed.

## 18. Recovery archives

Recovery snapshot 1: `~/Desktop/ctp-final-recovery-20261211.tar.gz` (1,880,832,092 bytes), SHA-256 `0906f3eb2513bbbdb3726f7f5ff01c4338a7f6d38712c223705fbac5f0fc0f3d`. Final snapshot 2: `~/Desktop/ctp-final-recovery-20261211-final.tar.gz` (1,893,880,139 bytes), SHA-256 `27b3d24cf45c053ebcd946b8f86ce39800244d142613de448710704cfb0b0c8d`; sidecar `~/Desktop/ctp-final-recovery-20261211-final.tar.gz.sha256`. Both archives and sidecars have mode 0600. The final archive contains the working tree, local datasets and model checkpoints; excludes `.git`, actual `.env` files, virtual environments, build/cache directories, transient uploads and SQLite files. It includes all 3,316 archived files, including the tested client compatibility fix; ignored model weights and datasets remain preserved locally. The source and final documentation checkpoints are recoverable from local Git history.

## 19. Prioritized remaining work

1. Confirm Cloudflare Pages preview behavior, then push the already reviewed handover branch only if it will not deploy without approval.
2. Owner supplies the exact Cloudflare Pages origin; verify CORS and deployed frontend/backend communication after explicit deployment approval.
3. Deploy reviewed UI/API changes only after approval, then verify model-status feedback and real count filtering on the live site.
4. Decide whether TFLite weights may be redistributed, and choose a compatible hosting target; do not claim model availability before actual inference.
5. Keep XLM-R/YOLO off the small free Render process unless a compatible hosting/memory plan and reviewed weights are approved.
6. Obtain licensed, independently labeled complaint text, image and duplicate-pair datasets. Preserve untouched group-based test sets; do not fill missing metric cells with synthetic results.
7. Add production-safe synthetic exclusion metadata in a future migration only if needed; current detection uses explicit title/locality markers and makes no data write.
8. Recheck Cloudinary image persistence and the production Alembic revision under an authorized, non-destructive verification plan.

## 20. Explicit unverified items

The Pages URL, production CORS allowlist, Cloudinary secret state and persistence after restart, exact production migration revision, exact production marker provenance beyond the visible locality label, model inference on Render, public account-registration/complaint submission end-to-end, and current admin authorization against live accounts were not verified in this addendum. Do not claim those checks passed.

## Supporting references

- [Architecture](ARCHITECTURE.md) · [Implementation status](IMPLEMENTATION_STATUS.md) · [Setup](SETUP_AND_EXECUTION.md)
- [Model evaluation](MODEL_EVALUATION_REPORT.md) · [Test results](TEST_RESULTS.md) · [Remaining tasks](REMAINING_TASKS.md)
- [Black Book master](../black-book-ai/BLACK_BOOK_MASTER.md) · [Project inspection](../black-book-ai/PROJECT_INSPECTION_REPORT.md) · [Research paper](../research-paper/RESEARCH_PAPER.md)
