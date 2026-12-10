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

The local model files are:

```text
ai/models/civic_yolov8n_pothole/best.pt
ai/models/civic_yolov8n_pothole/last.pt
```

`ai/models/` is generally ignored by Git; `best.pt` is tracked as an explicit
project artifact and `last.pt` remains local-only. Configure the backend
process or local-only `.env` with:

```dotenv
YOLO_MODEL_PATH=ai/models/civic_yolov8n_pothole/best.pt
YOLO_CLASS_NAMES=pothole
```

The existing AI service loads and caches the configured custom model and returns detections separately from advisory classifications. A citizen-selected category remains authoritative. This smoke imported the actual `AIService` with a minimal injected settings object because the project's `ctp_env` (Python 3.12) lacks Torch/Ultralytics, while system Python 3.13 lacks the backend's Pydantic settings package. Optional model wheels were isolated under `/tmp/ctp-yolo-pkgs`. This verifies the service class with real weights, not a FastAPI route or full report request. Install `ai/requirements-yolo-training.txt` into the same Python environment used to serve FastAPI and configure the two environment variables before a live route test.

## Limitation

The 15-epoch run is an initial training milestone on a small pothole-only dataset. Its score does not support multi-class claims or deployment decisions. For stronger academic evaluation, obtain source-group provenance, retrain only after license review, freeze thresholds and model selection using development data, and evaluate once on a fresh independent test cohort.

## Limited pothole + street-litter experiment (8 December 2026)

This is a separate, short two-class experiment. It adds one additional target
(`garbage`, using street-litter object boxes) to the existing pothole baseline;
it is not the planned four-class detector. The original 15-epoch checkpoint
and measurements above are unchanged.

### Dataset and split

The pothole portion reuses the existing Roboflow `civic_issues_v1` v1 export
under CC BY 4.0. The pLitterStreet portion uses selected images fetched by
HTTP byte ranges from its 13.7 GB image archive; only the 8.8 MB annotation
archive and selected subset were downloaded, not the entire archive. Its
Zenodo record states CC BY 4.0. Eight pLitterStreet box labels (`litter`,
`pile`, `plastic bag`, `bottle`, `cup`, `rope`, `sachet`, `straw`) were mapped
to broad `garbage`. `face mask` and `trash bin` boxes were excluded. This does
not cover all garbage types, and empty COCO annotation records are targeted
background checks rather than verified absence of every civic class.

| Split | Total images | Pothole boxes | Garbage boxes | Empty labels |
|---|---:|---:|---:|---:|
| Train | 753 | 1,170 | 816 | 78 |
| Validation | 196 | 360 | 159 | 13 |
| Test | 157 | 209 | 160 | 40 |

The pLitterStreet subset contributes 210/50/50 positive images and 78/13/40
empty-label images to train/validation/test. Two adjacent negative frames
(source image IDs 5977 and 6092) from one capture folder were excluded after
the perceptual-hash checker found near-identical images. The validation pass
then found no corrupt images, exact duplicates, or dHash pairs at distance
<=4. pLitterStreet was repartitioned by parent-folder proxy groups (91/31/30
groups in train/validation/test); those folders are not verified capture IDs.
The pothole dataset has no source-group metadata and its test split had been
seen in the earlier experiment. The combined test results are therefore
exploratory, not an independent estimate of real-world performance.

Full split counts and validation evidence are in
[`civic_yolov8n_two_class_dataset_manifest.json`](civic_yolov8n_two_class_dataset_manifest.json)
and [`civic_yolov8n_two_class_dataset_validation.json`](civic_yolov8n_two_class_dataset_validation.json).

### Training setup and losses

- Model: YOLOv8n initialized from generic COCO checkpoint `ai/yolov8n.pt`;
  custom output classes are ID 0 `pothole`, ID 1 `garbage`.
- Ultralytics 8.3.0, PyTorch 2.7.0, isolated Python 3.12.15 environment.
- Host: macOS 15.5, arm64 Apple M1, 8 GB RAM. PyTorch MPS was available but
  this experiment was explicitly run on CPU.
- Requested settings: 10 epochs, image size 640, batch 4, optimizer `auto`
  (log selected AdamW), seed 42, deterministic mode, configured workers 2.
  The training log also printed `Using 0 dataloader workers`; retain this
  runtime/config discrepancy when reproducing. Mixed precision was enabled by
  Ultralytics configuration.
- Training duration: 2,793.19 seconds (46 minutes 33.19 seconds); final test
  evaluation duration: 29.88 seconds.

| Epoch 10 loss | Value |
|---|---:|
| Train box | 1.5093 |
| Train class | 1.8199 |
| Train DFL | 1.4007 |
| Validation box | 1.6020 |
| Validation class | 1.7332 |
| Validation DFL | 1.3631 |

The complete epoch history, resolved training arguments and evaluated metrics
are retained in [`civic_yolov8n_two_class_results.csv`](civic_yolov8n_two_class_results.csv),
[`civic_yolov8n_two_class_training_config.yaml`](civic_yolov8n_two_class_training_config.yaml),
and [`civic_yolov8n_two_class_test_metrics.json`](civic_yolov8n_two_class_test_metrics.json).

The completed command was:

```sh
YOLO_CONFIG_DIR=/tmp/ctp-ultralytics-config \
AI_RUNS_DIR=/tmp/ctp-yolo-runs-multiclass \
/tmp/ctp-yolo312/bin/python ai/scripts/train_civic_yolo.py \
  --data /tmp/ctp-civic-multiclass/data.yaml \
  --weights ai/yolov8n.pt --epochs 10 --imgsz 640 --batch 4 \
  --device cpu --allow-subset --allow-unverified-groups
```

### Exploratory combined test results

Ultralytics evaluated the test split after training. These are detection
precision/recall and mAP metrics, not accuracy. The viewed pothole split and
unverified pLitterStreet folder proxy limit independence.

| Class | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6119 | 0.5694 | 0.5932 | 0.3346 |
| garbage | 0.4562 | 0.2063 | 0.2357 | 0.1056 |
| Combined | 0.5340 | 0.3878 | 0.4144 | 0.2201 |

The confusion matrix is [`civic_yolov8n_two_class_confusion_matrix.png`](../../docs/research-paper/figures/civic_yolov8n_two_class_confusion_matrix.png).
Example overlays show one matched garbage detection and observed failure
cases: [`correct garbage example`](../../docs/research-paper/figures/civic_yolov8n_two_class_correct_garbage_example.jpg),
[`missed garbage example`](../../docs/research-paper/figures/civic_yolov8n_two_class_missed_garbage_example.jpg),
and [`false pothole example`](../../docs/research-paper/figures/civic_yolov8n_two_class_false_pothole_example.jpg).
The 40 pLitterStreet empty-label test images yielded three pothole false
positives and zero garbage false positives. This is a targeted check, not
proof that the scenes contain no potholes.

### Latency and backend service check

Five warmups preceded 30 repeated single-image calls; median latency was
76.44 ms and the empirical p95 was 80.70 ms on CPU. This is a warm local
`YOLO.predict` call including image reading/preprocessing/model/postprocessing,
not FastAPI response time or the complete complaint-submission flow.

The new 5,618,742-byte checkpoint is stored locally at
`ai/models/civic_yolov8n_multiclass/best.pt` (the `ai/models/` directory is
Git-ignored; SHA-256 `aacfe7cf4fade4c7f4b54979a9bdb589cfc92ffccbbf940ffc0d4bd4b6522ec4`). Through the actual backend `AIService`, its class map loaded as
`{0: pothole, 1: garbage}` and returned two garbage detections on a held-out
sample. A FastAPI `TestClient` POST to `/api/v1/reports/analyze-ai` returned
HTTP 200 with TFLite and YOLO both `available`, two garbage detections, an
overall reported duration of 3,982.34 ms and YOLO duration of 3,829.59 ms.
Authentication was dependency-overridden for this local test; the route does
not write to the database. The first YOLO model load dominated this cold
request, so the figure is not steady-state HTTP or full complaint-submission
latency. A separate `GET /api/v1/ai/models` TestClient check reported the
configured TFLite and custom YOLO weights as available, XLM-RoBERTa as
unavailable because its model directory is absent, and semantic duplicate
detection as disabled. The model is not enabled by default; set
`YOLO_MODEL_PATH` to this checkpoint and
`YOLO_CLASS_NAMES=pothole,garbage` only in a local backend environment with
compatible Torch/Ultralytics dependencies. Do not configure it as a four-class
model and do not present its detections as authoritative category decisions.

The training run kept both 5,618,742-byte checkpoints at
`/tmp/ctp-yolo-runs-multiclass/civic-yolov8n/weights/best.pt` and
`/tmp/ctp-yolo-runs-multiclass/civic-yolov8n/weights/last.pt`; only `best.pt`
was copied to the ignored local model directory. The original pothole
checkpoint was not overwritten.

## Validation-selected fine-tune candidate (9 December 2026)

The prior two-class `best.pt` was fine-tuned for 10 epochs on the same
753/196/157-image dataset. Candidate selection used validation fitness only;
the training script never reads or scores test data. A separate post-freeze
evaluation used the project's previously exposed test split once. These
results are exploratory, not independent, because that split was evaluated
in an earlier experiment. pLitterStreet parent folders remain unverified
capture-group proxies; the pothole source has no capture IDs.

**Configuration:** YOLOv8n initialized from
`ai/models/civic_yolov8n_multiclass/best.pt`; Ultralytics 8.3.0, PyTorch
2.7.0, Python 3.12.15, macOS 15.5 arm64 Apple M1, CPU, image size 640,
batch 4, AdamW, `lr0=0.001`, `lrf=0.1`, 10 epochs, seed 42, deterministic,
2 workers configured (runtime used 0), mosaic closed for final five epochs.
Training took 2,581.90 seconds. The original checkpoints remain unchanged.

The new candidate is
`ai/models/civic_yolov8n_multiclass_finetuned/best.pt` (5,618,806 bytes,
Git-ignored, about 5.4 MiB; SHA-256
`2055159f02fee6f8289f6f89582cb079c77214f6c1c702b0aadfc86be6eb033f`).
The reproducible training/validation script is
`ai/scripts/finetune_civic_yolo_val_only.py`. Configuration, epoch log,
validation metrics, and post-freeze test metrics are under
`ai/reports/civic_yolov8n_finetune_20261209/`. The test confusion matrix is
`docs/research-paper/figures/civic_yolov8n_finetune_seen_test_confusion_matrix.png`.

The exact local training command was:

```sh
YOLO_CONFIG_DIR=/tmp/ctp-phase4-ultralytics-config \
/private/tmp/ctp-yolo312/bin/python ai/scripts/finetune_civic_yolo_val_only.py \
  --data /private/tmp/ctp-civic-multiclass/data.yaml \
  --weights ai/models/civic_yolov8n_multiclass/best.pt \
  --runs-dir /tmp/ctp-phase4-yolo-finetune-20261209 \
  --epochs 10 --imgsz 640 --batch 4 --workers 2 --device cpu --lr0 0.001
```

The dataset is local under `/private/tmp` and is not checked into Git. Its
source, mapping, subset method, and validation checks are documented in
`ai/reports/model_expansion_dataset_audit.md` and the two-class manifest.

Validation precision/recall/derived F1/mAP@0.5/mAP@0.5:0.95:

| Class | Precision | Recall | F1* | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|---:|
| pothole | 0.7631 | 0.7028 | 0.7317 | 0.7703 | 0.4722 |
| broad street litter | 0.4227 | 0.2327 | 0.3002 | 0.2290 | 0.1125 |
| Combined | 0.5929 | 0.4677 | 0.5229 | 0.4996 | 0.2924 |

The frozen candidate's previously exposed test split measured:

| Class | Precision | Recall | F1* | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|---:|
| pothole | 0.5543 | 0.7273 | 0.6291 | 0.6977 | 0.3850 |
| broad street litter | 0.4221 | 0.3250 | 0.3672 | 0.2895 | 0.1317 |
| Combined | 0.4882 | 0.5261 | 0.5065 | 0.4936 | 0.2583 |

Compared with the earlier run on the same exposed split, combined mAP@0.5
changed from 0.4144 to 0.4936, mAP@0.5:0.95 from 0.2201 to 0.2583, and
recall from 0.3878 to 0.5261. Litter recall rose from 0.2063 to 0.3250 and
mAP@0.5 from 0.2357 to 0.2895, while litter precision fell from 0.4562 to
0.4221. Pothole precision also fell (0.6119 to 0.5543). This tradeoff and
test exposure prevent a deployment-quality claim. F1 is derived as the
harmonic mean of precision and recall, not measured at a separate threshold.

Thirty warm local single-image calls after five warmups measured mean 61.22
ms, median 56.97 ms, and p95 62.66 ms. This includes local image
loading/preprocessing/model/postprocessing; it is not HTTP or end-to-end
complaint latency. Batched validation inference was 149.06 ms/image and is a
different mode.

The real multipart `POST /api/v1/reports/analyze-ai` route was verified with
the candidate configured as `YOLO_MODEL_PATH` and
`YOLO_CLASS_NAMES=pothole,garbage`, using the isolated training environment
with Torch 2.7.0/TorchVision 0.22.0. It returned HTTP 200, TFLite and custom
YOLO available, and a pothole detection for `ai/test_images/sample2.jpg`;
XLM-R was unavailable. Auth was overridden for this no-database-write API
smoke. Cold in-process analysis took 3,429.894 ms while models loaded; this
is not steady-state latency. The default `ctp_env` still lacks Ultralytics.

*F1 values are derived from the recorded precision/recall at the reported
operating point and rounded to four decimals.*
