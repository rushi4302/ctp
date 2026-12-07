# AI model evaluation report

**Date:** 7 December 2026. TFLite results below are functional checks, not accuracy estimates. A custom one-class pothole detector was trained in this continuation; its source-test metrics are exploratory because a prior smoke run viewed the same test split, and source-group leakage is unverified.

## Evaluation summary

| System | Functional verification | Performance benchmark | Accuracy evaluation |
|---|---|---|---|
| TFLite classifier | **Passed**: local model loaded, six bundled JPEGs produced outputs; malformed bytes returned unavailable | Six-image smoke timing: mean 23.43 ms/call and median 9.69 ms, with the first call/model initialization included. Separate warm-call run: ten calls per image; per-image means 6.03–9.26 ms and medians 5.51–9.20 ms | **Not available**: no labeled/ground-truth test set; do not report accuracy, per-class precision/recall/F1 or confusion matrix |
| Custom YOLOv8 pothole-only | **Passed**: 15-epoch model loaded and returned one/multiple detections via real `AIService`; malformed image unavailable. Blank white image gave a false positive. | Five warmups + 30 `YOLO.predict` calls: median 72.62 ms, p95 74.96 ms on CPU; not API/end-to-end latency | **Exploratory source-test only**: 67 images / 209 boxes; P=0.6609, R=0.6062, mAP50=0.6644, mAP50-95=0.3747. Test split previously viewed; not independent. Only class `pothole`. |
| XLM-RoBERTa | **Unavailable**: expected local `ai/model/civic_nlp_model/` directory absent; missing-model response tested | Not measured | **Not available**: no trained civic checkpoint or labeled held-out text set |
| Semantic E5 duplicate matcher | **Unavailable for real inference**: local model and library absent. Optional feature is disabled by default. Unit tests use synthetic stub embeddings to verify policy only | Not measured | **Not available**: no independently labeled pair dataset; do not report stub-based metrics |
| Rule-based duplicate matcher | **Functionally tested** through backend fixture tests, including nearby duplicate and distant-location behavior | Not benchmarked | **Not available**: no separately labeled dataset to estimate quality |

## Custom pothole-only YOLOv8 result (exploratory)

The local model was initialized from generic `ai/yolov8n.pt` and trained for 15 epochs at image size 640, batch 4, seed 42, CPU with Ultralytics 8.3.0 / PyTorch 2.7.0 / Python 3.13.1. Training lasted 2,761.25 seconds on macOS 15.5 arm64 (8 GB host RAM; MPS unavailable). The source test split was already viewed in an earlier one-epoch pipeline smoke test; the 15-epoch run trained on train data and used validation data for training-time validation, but the final source-test metrics remain exploratory rather than an untouched independent estimate.

| Class | Test precision | Test recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6609 | 0.6062 | 0.6644 | 0.3747 |

The source test set contains 67 images and 209 pothole boxes. There are no classes or metrics for garbage, waterlogging or streetlight. The confusion matrix, annotated prediction errors, environment, latency samples and exact output fields are linked from `ai/reports/pothole_training_results.md`; raw JSON is `ai/reports/pothole_training_metrics.json`. The checkpoint is local and ignored by Git at `ai/models/civic_yolov8n_pothole/best.pt` (SHA-256 `d2f4d24448a0f283e6bb962a1e8be4ffe7caa3ddbf9a26e417f3cf4cea0e24be`).

The actual `AIService` loaded the checkpoint once and returned pothole detections for source test images, including multiple boxes on one image. A blank white image incorrectly yielded a pothole box at confidence 0.3245. The no-detection empty-list branch is verified with a mocked detector unit test only; do not treat the model as reliable on negatives. YOLO remains supplemental and does not override citizen-selected categories.

## TFLite functional sample outputs (not ground truth)

Model: `ai/model/civic_model.tflite` (2.0 MB), labels from `ai/model/labels.txt`. Input is resized to 224×224 RGB, converted to float32 and divided by 255. Output tensor is 4 float32 scores. Inference used LiteRT XNNPACK CPU delegate on macOS 15.5 arm64, Python 3.12.15. Latency includes Python/Pillow preprocessing and interpreter invocation; first call includes initialization in the six-image smoke run.

| Input file | Observed output label | Observed platform category | Raw score | Timing in six-image run |
|---|---|---|---:|---:|
| `sample.jpg` | Flood | Drainage Problem | 0.9811 | 91.34 ms (first call, includes setup) |
| `sample2.jpg` | pothole | Pothole/Road Damage | 1.0000 | 11.63 ms |
| `sample3.jpg` | pothole | Pothole/Road Damage | 1.0000 | 9.94 ms |
| `sample4.jpg` | Flood | Drainage Problem | 0.5207 | 9.31 ms |
| `trash.jpg` | Homeless_people | Other | 0.8314 | 9.44 ms |
| `trash2.jpg` | Flood | Drainage Problem | 0.5811 | 8.93 ms |

These six files are a functional inference smoke set only, **not an accuracy evaluation**. The scores are model outputs, **not calibrated probabilities**. Filenames do not establish ground truth. In particular, the `trash.jpg` output is not evidence of a correct garbage classification. The model labels `pothole`, `Trash`, `Flood`, `Homeless_people` do not correspond one-to-one with the planned four YOLO classes (`pothole`, `garbage`, `waterlogging`, `streetlight`).

Malformed byte input was passed to `AIService.classify_image`; observed response had `available: false`, null category/confidence, and Pillow's “cannot identify image file” error. This is functional error handling, not model evaluation.

## Reproduce the local TFLite timing

From repository root:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/python - <<'PY'
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from app.services.ai_service import AIService

AIService.load_tflite_model()
for image in sorted(Path('../ai/test_images').glob('*.jpg')):
    timings = []
    for _ in range(10):
        start = perf_counter()
        result = AIService.classify_image(str(image))
        timings.append((perf_counter() - start) * 1000)
    print(image.name, result.get('raw_label'), result.get('confidence'),
          'mean_ms', round(mean(timings), 2),
          'median_ms', round(median(timings), 2))
PY
```

Observed warm means by image: `sample.jpg` 8.97 ms; `sample2.jpg` 6.03 ms; `sample3.jpg` 8.08 ms; `sample4.jpg` 8.57 ms; `trash.jpg` 9.26 ms; `trash2.jpg` 8.53 ms. These are machine-specific **warm `classify_image` call timings**, including image decoding/preprocessing and interpreter invocation. They are not full API, backend, network, upload, or end-to-end application response times and are not a comparative benchmark.

To reproduce the six-image smoke output/timing (the first timed call includes lazy initialization), use this from the repository root:

```sh
cd backend
PYTHONPATH=. ../ctp_env/bin/python - <<'PY'
from pathlib import Path
from time import perf_counter
from app.services.ai_service import AIService

rows = []
for image in sorted(Path('../ai/test_images').glob('*.jpg')):
    start = perf_counter()
    result = AIService.classify_image(str(image))
    elapsed_ms = (perf_counter() - start) * 1000
    rows.append(elapsed_ms)
    print(image.name, result.get('raw_label'), result.get('category'),
          result.get('confidence'), round(elapsed_ms, 2))
print('count', len(rows), 'mean_ms', round(sum(rows) / len(rows), 2))
PY
```

To reproduce the invalid image case, in the same environment call `AIService.classify_image(b'not an image')`; it returns `available: false`. The automated AI tests also include a TFLite smoke assertion using `sample2.jpg`.

## What to report academically

Report model availability and functional smoke results above. Do not convert a model confidence score or a passing unit test into accuracy. The TFLite sample remains unlabeled, so its accuracy is unavailable. The one-class YOLO metrics are exploratory due to prior test-set viewing and unknown source groups; they are not an independent performance estimate. Four-class YOLO, NLP, and real semantic embedding evaluation remain incomplete. The rule matcher is a deterministic baseline with no real-world quality estimate.
