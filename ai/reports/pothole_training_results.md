# Custom pothole YOLOv8n training and evaluation

**Run date:** 7 December 2026
**Status:** Training and scripted evaluation completed
**Dataset:** Roboflow `civic_issues_v1`, v1, CC BY 4.0, pothole only
**Important:** Results below are exploratory, not an untouched independent estimate.

## Integrity note

The 67-image source test split (209 boxes) was evaluated by an earlier one-epoch smoke run to check the trainer before this run. The 15-epoch model was trained using only the train split and the validation split for its normal training-time validation, but because the test split was already viewed, final test metrics on it are **not independent**. The dataset also contains no source/capture-group identifiers, so group-level leakage cannot be excluded. Do not present these metrics as generalization evidence or use them to claim readiness for civic operations. A new, untouched, provenance-controlled test set is needed.

## Dataset checks

| Split | Images | Boxes |
|---|---:|---:|
| Train | 465 | 1,170 |
| Validation | 133 | 360 |
| Source test | 67 | 209 |

All 665 images decoded, all YOLO boxes passed boundary/normalization validation, and the validator found no exact duplicates or pHash near-duplicate candidates at Hamming distance <=4. Capture-group leakage remains unverified. Full checks are in `pothole_dataset_validation.md`.

## Training configuration and runtime

- Model: YOLOv8n, initialized from the existing generic `ai/yolov8n.pt` checkpoint. That source checkpoint is not a custom civic model.
- Custom target: one class, class ID 0 = `pothole`.
- Ultralytics 8.3.0; PyTorch 2.7.0; Python 3.13.1.
- Host: macOS 15.5, arm64, 8 GB RAM. PyTorch MPS was unavailable; CPU was used.
- Requested config: 15 epochs, 640-pixel input, batch 4, deterministic seed 42, CPU.
- Wall time measured by `time.perf_counter()`: 2,761.25 seconds (46 minutes 1.25 seconds) for training. Test evaluation took 15.48 seconds.
- Exact run args: `pothole_training_config.yaml`; epoch history: `pothole_training_results.csv`; terminal output: `pothole_training.log`.
- Reproduce using the installed versions in `ai/requirements-yolo-training.txt` and the command under `ai/AI_IMPLEMENTATION.md`.

## Exploratory source-test metrics

Ultralytics validation on the supplied test split reported:

| Class | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6609 | 0.6062 | 0.6644 | 0.3747 |

The model contains one class only; there are no metrics for garbage, waterlogging or streetlight. The confusion matrix is [`pothole_test_confusion_matrix.png`](../../docs/research-paper/figures/pothole_test_confusion_matrix.png). Ultralytics generated it with its validation pipeline. Raw measurement fields, per-class output, speed, latency and errors are in `pothole_training_metrics.json`.

### Latency

Five warmups preceded 30 repeated single-image calls to `YOLO.predict` on the same local image. Median was 72.62 ms and the script's empirical p95 was 74.96 ms. This local CPU call includes image file handling, preprocessing, model inference and postprocessing. It is not FastAPI, upload, database, network or end-to-end application latency. Ultralytics' separate validation-batch internal timing reported 2.23 ms preprocessing, 205.11 ms inference and 0.97 ms postprocess per image; this is a different execution mode and must not be conflated with the single-image call timing.

## Error examples

The training script compared test predictions at the Ultralytics default inference confidence threshold against ground-truth boxes using greedy IoU matching at 0.5. It recorded the first 20 test images with at least one false positive or missed box; the full list is in `pothole_training_metrics.json`.

| Test image | False positives | Missed ground-truth boxes | Rendered prediction image |
|---|---:|---:|---|
| `potholes108_png.rf.6965acab7bb240c98c473295222e2f2f.jpg` | 9 | 1 | [`pothole_error_false_positives.jpg`](../../docs/research-paper/figures/pothole_error_false_positives.jpg) |
| `potholes121_png.rf.757850c87a1196ea3c149c496387b324.jpg` | 1 | 10 | [`pothole_error_missed_boxes.jpg`](../../docs/research-paper/figures/pothole_error_missed_boxes.jpg) |

Images and labels are derived from the CC BY 4.0 source export and remain identified as dataset examples, not real citizen submissions. The detector render displays model predictions; the false-positive/missed counts come from the explicit matching method above.

### Real backend AI-service smoke

The copied `best.pt` was loaded through the repository's actual `AIService.load_yolo_model()` and called through `AIService.detect_objects_yolo()` in Python 3.13 with the exact optional inference dependencies. It validated the model class map `{0: pothole}`, remained cached across repeated calls, returned detections for source-test images (including two boxes on one image), and returned `available: false` with no detections for malformed image bytes. A generated blank white image incorrectly produced a pothole box at confidence 0.3245; the solid-color input is a functional negative smoke, and this false positive confirms poor negative reliability. The service's no-detection empty-list branch passed a unit test with a controlled fake detector only; the real trained model did not abstain on the blank test input. Full raw values are in `pothole_service_inference_smoke.json`.

## Local checkpoint and backend configuration

The local ignored model files are:

```text
ai/models/civic_yolov8n_pothole/best.pt
ai/models/civic_yolov8n_pothole/last.pt
```

`ai/models/` is ignored by Git, so the checkpoint is not committed. Configure the backend process or local-only `.env` with:

```dotenv
YOLO_MODEL_PATH=ai/models/civic_yolov8n_pothole/best.pt
YOLO_CLASS_NAMES=pothole
```

The existing AI service loads and caches the configured custom model and returns detections separately from advisory classifications. A citizen-selected category remains authoritative. This smoke imported the actual `AIService` with a minimal injected settings object because the project's `ctp_env` (Python 3.12) lacks Torch/Ultralytics, while system Python 3.13 lacks the backend's Pydantic settings package. Optional model wheels were isolated under `/tmp/ctp-yolo-pkgs`. This verifies the service class with real weights, not a FastAPI route or full report request. Install `ai/requirements-yolo-training.txt` into the same Python environment used to serve FastAPI and configure the two environment variables before a live route test.

## Limitation

The 15-epoch run is an initial training milestone on a small pothole-only dataset. Its score does not support multi-class claims or deployment decisions. For stronger academic evaluation, obtain source-group provenance, retrain only after license review, freeze thresholds and model selection using development data, and evaluate once on a fresh independent test cohort.
