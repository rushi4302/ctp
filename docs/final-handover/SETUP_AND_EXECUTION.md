# Setup and execution

## Backend

1. Use the existing `backend/.env.example` as a template for a local ignored `.env`; do not commit credentials.
2. Set the effective database URL to PostgreSQL database `civic_db_test` only. Never use `civic_db` for development or tests.
3. Install the ordinary backend requirements in an isolated environment, then from `backend/` run `PYTHONPATH=. ../ctp_env/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` (adjust the interpreter path to the local environment).
4. Optional AI packages are listed in `backend/requirements-ai-optional.txt`; YOLO inference also requires the checkpoint locally. The service does not download it at request time.

## Custom pothole YOLO inference

Copy/install the retained checkpoint at `ai/models/civic_yolov8n_pothole/best.pt`, then configure in the local backend environment:

```dotenv
YOLO_MODEL_PATH=ai/models/civic_yolov8n_pothole/best.pt
YOLO_CLASS_NAMES=pothole
```

The class-name setting must match the one-class checkpoint. The default multi-class names do not. Install optional dependencies in a compatible isolated environment and restart FastAPI. These settings enable advisory object detections; they do not make the model a four-class classifier or establish production accuracy.

## Flutter

From `frontend/`, run `flutter pub get`, configure the API URL using the project's supported `--dart-define=API_BASE_URL=...`, then run or build the desired platform. Verify the local backend URL is reachable from the chosen device/browser. This handover did not run Flutter checks.
