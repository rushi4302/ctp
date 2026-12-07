# Architecture and request flow

## Application components

- Flutter source is under `frontend/lib/`. Complaint creation sends report text, a citizen-selected category, coordinates and optional image evidence to the API. The UI can request advisory analysis through the report AI endpoint.
- FastAPI application setup and router registration are in `backend/app/main.py` and `backend/app/api/v1/`. SQLAlchemy models and services implement users, reports, civic issues, status history, uploads and transparency data.
- PostgreSQL is the application database. Backend tests override database dependencies with an in-memory SQLite database (`backend/tests/conftest.py`); those tests do not prove PostgreSQL connectivity.
- Optional model weights are local assets; inference dependencies and model files are not fetched during ordinary report submission.

## AI complaint analysis

`POST /api/v1/reports/analyze-ai` is implemented in `backend/app/api/v1/endpoints/reports.py` and delegates to `AIService` (`backend/app/services/ai_service.py`). Text analysis attempts the optional local XLM-RoBERTa path; image classification uses the existing TFLite classifier. A custom YOLO model is invoked for an image only when `YOLO_MODEL_PATH` is configured. Its detections are returned separately and do not replace category classification. Text and image category suggestions are advisory; disagreement yields no forced category. The citizen-selected category remains the submitted report category.

The YOLO loader checks configured class names against checkpoint names. For the included pothole-only checkpoint, configure `YOLO_CLASS_NAMES=pothole`; the default four-class list intentionally will not match it. Optional semantic duplicate matching is in `backend/app/services/semantic_duplicate_service.py` and is gated by category compatibility and geographic radius in `CivicIssueService`. When the local embedding model is disabled or unavailable, the existing rule-based matcher remains the fallback.

## Core report workflow

The API report routes accept citizen submissions and image uploads, create or link civic issues using existing service logic, and expose status/history and administrative actions. Municipal routes support review, assignment and status changes. Exact route schemas and authorization are defined in `backend/app/api/v1/endpoints/` and `backend/app/schemas/`; consult the OpenAPI schema from a configured local service for the current route contract.
