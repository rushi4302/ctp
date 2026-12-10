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

A separate two-class experimental checkpoint is also stored locally at
`ai/models/civic_yolov8n_multiclass/best.pt`. To test that checkpoint instead,
set `YOLO_MODEL_PATH=ai/models/civic_yolov8n_multiclass/best.pt` and
`YOLO_CLASS_NAMES=pothole,garbage`. Its two-class test metrics are exploratory;
the held-out split has provenance limitations. The file is Git-ignored, so it
must be transferred separately to another checkout if needed.

## Flutter

From `frontend/`, run `flutter pub get`, configure the API URL using the project's supported `--dart-define=API_BASE_URL=...`, then run or build the desired platform. Verify the local backend URL is reachable from the chosen device/browser. On 9 December 2026, `flutter analyze` completed with no issues, `flutter test` passed all 13 tests, `flutter build apk --release` passed (58.6 MB), and `flutter build web --release` passed. No physical-device test was performed. The web release emitted a WebAssembly dry-run compatibility warning from `flutter_secure_storage_web`; the non-WASM build succeeded.

## Optional multilingual E5 duplicate embeddings

The application does not download model files during request handling. Install
`backend/requirements-ai-optional.txt` in the backend environment, download
`intfloat/multilingual-e5-small` to
`ai/models/multilingual-e5-small/` with the following command from the
repository root. It fetches only the required safetensors/tokenizer files
(about 470 MB), not alternate model formats:

```sh
python - <<'PY'
from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="intfloat/multilingual-e5-small",
    local_dir="ai/models/multilingual-e5-small",
    allow_patterns=[
        "config.json", "model.safetensors", "modules.json",
        "sentence_bert_config.json", "tokenizer.json",
        "tokenizer_config.json", "special_tokens_map.json",
        "sentencepiece.bpe.model", "vocab.txt", "1_Pooling/config.json",
    ],
)
PY
```

Then configure `SEMANTIC_DUPLICATE_ENABLED=true` plus
`SEMANTIC_DUPLICATE_MODEL_PATH=ai/models/multilingual-e5-small` only for
evaluation. The feature is disabled by default because its 0.86 threshold is
not calibrated against labeled civic duplicate pairs. Keep the model folder
local/ignored; do not commit the model weights.
