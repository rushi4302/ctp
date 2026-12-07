# Project handover

This note is for a student continuing the project on branch `ai-completion`. The repository has existing uncommitted AI changes. Preserve them; do not reset/checkout over them or commit/push without explicit authorization.

## What is ready to demonstrate

- Flutter citizen/admin/public application is present; backend routes cover auth, reports, media, issue assignment/status history, and transparency.
- Backend unit/integration suite: 89 passed, 6 warnings against an in-memory SQLite test fixture (7 December 2026).
- Local TFLite model loads and performs real inference on bundled images. Present this as a functional smoke test only; labels do not provide ground truth.
- A one-class pothole-only YOLOv8n checkpoint was trained for 15 epochs and loaded through the actual `AIService`. It returns detections, including multiple boxes, but produced a false positive on a blank white image. Source-test metrics are exploratory because a previous smoke run viewed that split. This is not production-ready or four-class.
- Existing rule-based issue matching and the issue lifecycle are tested in backend fixtures.
- Four-class YOLO training, XLM-R classification, real semantic embedding matching, independent model evaluation, and live database verification remain incomplete.

## Setup and test commands

From repository root, use the existing local environment if it exists:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/python -m pytest -q
```

Create and activate a virtual environment only if the existing one is absent. Install `backend/requirements.txt` for ordinary backend tests. Do not install optional model packages or download weights unless the machine has disk/network capacity and the team has reviewed the license and dataset scope.

To run the API locally, configure a local `.env` from `backend/.env.example`; verify `DATABASE_URL` names `civic_db_test` before running the service. Do not paste credentials into documentation, logs, source control, or messages. The template uses `civic_user` and a placeholder password. The audit did not start the API or connect to PostgreSQL.

Flutter checks completed after allowing the SDK cache update:

```sh
cd frontend
flutter pub get
flutter analyze
flutter test
```

## AI component details

1. **TFLite:** backend `AIService.load_tflite_model()` loads `ai/model/civic_model.tflite`; labels are `pothole`, `Trash`, `Flood`, `Homeless_people`. It expects 224×224 RGB float input. Scores are not calibrated. Keep the citizen-selected category authoritative.
2. **YOLO:** `ai/yolov8n.pt` remains generic initialization. The local custom pothole-only checkpoint is `ai/models/civic_yolov8n_pothole/best.pt` and is ignored by Git. Configure `YOLO_MODEL_PATH=ai/models/civic_yolov8n_pothole/best.pt` and `YOLO_CLASS_NAMES=pothole` in the local backend environment. The four-class taxonomy in `ai/config/civic_yolo.yaml` does not describe this one-class checkpoint. Report analysis calls detection only for configured custom weights, returns boxes/confidence separately, and does not override the citizen category. Install optional dependencies from `ai/requirements-yolo-training.txt` for matching training/inference versions.
3. **NLP:** service expects a locally trained directory at `ai/model/civic_nlp_model/`; it is absent. Notebook text references do not substitute for training data/checkpoint.
4. **Semantic duplicates:** disabled by default. `SEMANTIC_DUPLICATE_ENABLED=true` requires a local snapshot of `intfloat/multilingual-e5-small`, `sentence-transformers`, and human-calibrated threshold. Default threshold 0.86 is explicitly provisional, not measured. No request-time model download occurs.
5. **Legacy duplicate rule:** checks active issue status, compatible category, ≤75 m location, then token-set Jaccard ≥0.20 or ultra-close distance ≤30 m. This is deterministic behavior, not a measured precision/recall guarantee.

## Reproduce the pothole-only model

The source export is included locally at `ai/datasets/civic_issues_v1.v1i.yolov8/` and the normalized copy is regenerable. It is pothole-only. Source groups are unavailable; the test split has already been viewed. Do not use generic checkpoint as an evaluation result or present source-test results as independent.

```sh
python3 -m pip install -r ai/requirements-yolo-training.txt
python3 ai/scripts/prepare_pothole_dataset.py
python3 ai/scripts/validate_civic_yolo_dataset.py \
  ai/datasets/civic_yolo_pothole/data.yaml --allow-subset \
  --allow-unverified-groups --report-out \
  ai/datasets/civic_yolo_pothole/validation_report.json
python3 ai/scripts/train_civic_yolo.py \
  --data ai/datasets/civic_yolo_pothole/data.yaml --weights ai/yolov8n.pt \
  --epochs 15 --imgsz 640 --batch 4 --device cpu \
  --runs-dir /tmp/ctp-yolo-runs --allow-subset --allow-unverified-groups
```

The trainer writes weights and metrics under `/tmp/ctp-yolo-runs` by default. `ai/reports/pothole_training_results.md` has actual measured values, commands and limitations. Ultralytics licensing must be reviewed before distributing/deploying a service using it.

## Data, database and integrity cautions

- Backend tests use SQLite only. To inspect actual development data, first verify the exact database target is `civic_db_test`; never use or modify `civic_db` for development/testing.
- Synthetic/demo records may appear in a configured test database. Keep their synthetic markers and state clearly that platform statistics are not official municipal results.
- The Roboflow export license metadata states CC BY 4.0; preserve attribution. Other-class candidates were not acquired; exact reasons and license checks are in `DATASET_AND_LICENSE_REPORT.md`.
- Model and image asset provenance is incomplete; do not redistribute artifacts until rights are established.
- Keep dataset/model files out of Git unless the team explicitly decides otherwise and checks repository size and licensing.

## Files to read next

- `ai/AI_IMPLEMENTATION.md`
- `ai/config/civic_yolo.yaml`
- `ai/scripts/validate_civic_yolo_dataset.py`
- `ai/scripts/train_civic_yolo.py`
- `backend/app/services/ai_service.py`
- `backend/app/services/civic_issue_service.py`
- `backend/app/services/semantic_duplicate_service.py`
- `backend/app/services/report_service.py`
- `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`
- `docs/black-book-ai/DATASET_AND_LICENSE_REPORT.md`
