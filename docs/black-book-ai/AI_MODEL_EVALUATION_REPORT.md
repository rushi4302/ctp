# AI model evaluation report

**Updated:** 10 December 2026. TFLite results below are functional checks, not accuracy estimates. The original one-class pothole and later two-class pothole + broad street-litter experiments have separate exploratory results; source-test independence is limited as described below. The XLM-RoBERTa result added today uses an entirely synthetic, template-generated corpus and does not estimate real-world accuracy.

## Evaluation summary

| System | Functional verification | Performance benchmark | Accuracy evaluation |
|---|---|---|---|
| TFLite classifier | **Passed**: local model loaded, six bundled JPEGs produced outputs; malformed bytes returned unavailable | Six-image smoke timing: mean 23.43 ms/call and median 9.69 ms, with the first call/model initialization included. Separate warm-call run: ten calls per image; per-image means 6.03–9.26 ms and medians 5.51–9.20 ms | **Not available**: no labeled/ground-truth test set; do not report accuracy, per-class precision/recall/F1 or confusion matrix |
| Custom YOLOv8 pothole-only | **Passed**: 15-epoch model loaded and returned one/multiple detections via real `AIService`; malformed image unavailable. Blank white image gave a false positive. | Five warmups + 30 `YOLO.predict` calls: median 72.62 ms, p95 74.96 ms on CPU; not API/end-to-end latency | **Exploratory source-test only**: 67 images / 209 boxes; P=0.6609, R=0.6062, mAP50=0.6644, mAP50-95=0.3747. Test split previously viewed; not independent. Only class `pothole`. |
| Custom YOLOv8 pothole + broad garbage/litter | **Passed**: 10-epoch two-class checkpoint loaded through `AIService`; `/api/v1/reports/analyze-ai` TestClient returned HTTP 200 and two garbage detections. | Five warmups + 30 local `YOLO.predict` calls: median 76.44 ms, empirical p95 80.70 ms on CPU. Not endpoint/application latency. | **Exploratory combined source-test**: 157 images / 369 boxes; combined P=0.5340, R=0.3878, mAP50=0.4144, mAP50-95=0.2201. Class-specific results and leakage caveats below. |
| XLM-RoBERTa 7-class synthetic civic classifier | **Passed**: local fine-tuned checkpoint loaded through `AIService.classify_text`; 21 English/Hindi/Hinglish functional prompts and authenticated `/api/v1/reports/analyze-ai` path passed | CPU warm model-call timing: median 79.19 ms, p95 80.34 ms after 3 warmups and 25 calls; not API/network latency | **Synthetic held-out test only**: 252 examples; accuracy, macro precision, macro recall, macro-F1, weighted-F1 all 1.000. Not a real-world estimate; templated labels and lexical/context overlap limit independence. |
| Semantic E5 duplicate matcher | **Real inference smoke passed**: local `intfloat/multilingual-e5-small` loaded with Sentence Transformers 5.7.0; actual multilingual embeddings returned. Feature remains disabled by default. Unit tests still use stubs for policy. | Three illustrative cosine comparisons: 0.841 English pothole paraphrase; 0.918 Hindi/English waterlogging pair; 0.725 unrelated pothole/streetlight pair | **Not available**: no independently labeled civic duplicate-pair set; these examples do not calibrate the 0.86 threshold or establish quality |
| Rule-based duplicate matcher | **Functionally tested** through backend fixture tests, including nearby duplicate and distant-location behavior | Not benchmarked | **Not available**: no separately labeled dataset to estimate quality |

## XLM-RoBERTa synthetic text-classification experiment (10 December 2026)

The local `FacebookAI/xlm-roberta-base` checkpoint was fine-tuned for seven
classes using `ai/nlp/dataset/civic_complaints_synthetic_v1.csv`, generated
solely for this experiment. The data contains 2,450 synthetic examples
(1,953 train, 245 validation, 252 test), 350 per class, in English, Hindi,
and Hinglish. Splits were made by label-language-template group, so a template
family is not split across partitions. There are no genuine citizen reports
or externally sourced labels in this corpus. The text-generation script,
dataset, manifest, and evaluation JSON are the reproducibility sources.

Training used CPU, four epochs, batch size 2, gradient accumulation 4
(effective batch 8), max length 112, AdamW (learning rate 1.5e-5, weight decay
0.01), seed 42017, and embeddings plus the lower eight encoder layers frozen.
Epoch train losses were 1.223805, 0.199862, 0.022292, and 0.005602; validation
losses were 0.400655, 0.194285, 0.075154, and 0.009501. Validation macro-F1
was 0.895360, 0.928852, 0.975289, and 1.000000; epoch 4 was selected.

| Held-out synthetic test metric | Result |
|---|---:|
| Examples | 252 (36 per class) |
| Accuracy | 1.0000 |
| Macro precision | 1.0000 |
| Macro recall | 1.0000 |
| Macro-F1 | 1.0000 |
| Weighted-F1 | 1.0000 |
| Test loss | 0.002180 |

Every class had precision/recall/F1 of 1.0000 on these generated examples.
This perfect result is a signal that the synthetic templates are readily
separable; it must not be presented as expected performance on genuine,
unseen complaints. A separately human-labeled, independently sourced dataset
is still required for meaningful quality evaluation. Softmax values are not
calibrated probabilities.

The selected local checkpoint is
`ai/models/civic_nlp_xlm_roberta_v1/` (1,134,379,100 bytes; SHA-256 for
`model.safetensors` is recorded in `ai/reports/civic_nlp_synthetic_v1_evaluation.json`).
It is ignored by Git. Warm single-text model-call timing on this CPU had median
79.19 ms and p95 80.34 ms (3 warmups, 25 calls); this is local model-call
timing, not FastAPI or network latency. The training/evaluation implementation
and measured JSON are at `ai/scripts/train_civic_nlp.py` and
`ai/reports/civic_nlp_synthetic_v1_evaluation.json`.

The local test command was:

```bash
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests/test_ai_fusion.py backend/tests/test_ai_nlp_inference.py backend/tests/test_semantic_duplicates.py backend/tests/test_ai.py backend/tests/test_reports.py::test_ai_recommendation_does_not_overwrite_citizen_selected_category -q
```

Historical focused run on 10 December: **41 passed**, one Starlette/httpx deprecation warning. A later test expansion is recorded in the dated update below. This verifies
the service and API path against a temporary SQLite fixture; it does not
connect to or modify PostgreSQL. Model accuracy claims above derive from the
training script's single held-out synthetic test evaluation, not from these
functional tests.

## Custom pothole-only YOLOv8 result (exploratory)

The local model was initialized from generic `ai/yolov8n.pt` and trained for 15 epochs at image size 640, batch 4, seed 42, CPU with Ultralytics 8.3.0 / PyTorch 2.7.0 / Python 3.13.1. Training lasted 2,761.25 seconds on macOS 15.5 arm64 (8 GB host RAM; MPS unavailable). The source test split was already viewed in an earlier one-epoch pipeline smoke test; the 15-epoch run trained on train data and used validation data for training-time validation, but the final source-test metrics remain exploratory rather than an untouched independent estimate.

| Class | Test precision | Test recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6609 | 0.6062 | 0.6644 | 0.3747 |

The source test set contains 67 images and 209 pothole boxes. There are no classes or metrics for garbage, waterlogging or streetlight. The confusion matrix, annotated prediction errors, environment, latency samples and exact output fields are linked from `ai/reports/pothole_training_results.md`; raw JSON is `ai/reports/pothole_training_metrics.json`. The checkpoint is local and ignored by Git at `ai/models/civic_yolov8n_pothole/best.pt` (SHA-256 `d2f4d24448a0f283e6bb962a1e8be4ffe7caa3ddbf9a26e417f3cf4cea0e24be`).

The actual `AIService` loaded the checkpoint once and returned pothole detections for source test images, including multiple boxes on one image. A blank white image incorrectly yielded a pothole box at confidence 0.3245. The no-detection empty-list branch is verified with a mocked detector unit test only; do not treat the model as reliable on negatives. YOLO remains supplemental and does not override citizen-selected categories.

## Limited two-class YOLOv8n experiment (8 December 2026)

This experiment adds one validated target, broad street-litter `garbage`, to
the existing pothole source. It is not a four-class model. The test set
combined the previously viewed pothole split (67 images / 209 boxes) and a
pLitterStreet subset (50 positive images / 160 boxes plus 40 background
images). pLitterStreet's eight included litter-object categories were mapped
to `garbage`; face-mask and trash-bin classes were excluded. Parent-folder
proxy groups were separated between splits, but those folders are not verified
capture identifiers. The combined test split is exploratory, not an
independent real-world estimate.

| Class | Test precision | Test recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6119 | 0.5694 | 0.5932 | 0.3346 |
| garbage/litter | 0.4562 | 0.2063 | 0.2357 | 0.1056 |
| Combined | 0.5340 | 0.3878 | 0.4144 | 0.2201 |

The 40 pLitterStreet empty-label test images yielded three pothole false
positives and zero garbage false positives. This is only a targeted negative
check; empty labels do not prove that every civic object is absent. Warm
single-image `YOLO.predict` timing used five warmups and 30 repeats (median
76.44 ms, p95 80.70 ms), not FastAPI or end-to-end application timing.

The checkpoint is stored locally at
`ai/models/civic_yolov8n_multiclass/best.pt` and ignored by Git. It was
initialized from generic `ai/yolov8n.pt`, trained for 10 epochs at 640px,
batch 4, optimizer auto (AdamW selected), seed 42, CPU, Ultralytics 8.3.0,
PyTorch 2.7.0, Python 3.12.15. MPS was available in this runtime but was not
used. Full loss, configuration, timing and evaluation evidence is in
`ai/reports/pothole_training_results.md` and linked machine-readable files.
Waterlogging and damaged streetlights have no trained class in this checkpoint.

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

Report model availability and functional smoke results above. Do not convert a model confidence score or a passing unit test into accuracy. The TFLite sample remains unlabeled, so its accuracy is unavailable. The one-class YOLO metrics are exploratory due to prior test-set viewing and unknown source groups; they are not an independent performance estimate. Four-class YOLO and real semantic embedding evaluation remain incomplete. NLP metrics exist only for generated synthetic texts; real-world NLP performance remains unevaluated. The rule matcher is a deterministic baseline with no real-world quality estimate.

## Dataset acquisition follow-up (9 December 2026)

No replacement TFLite model or XLM-RoBERTa checkpoint was trained in the
Phase 1 data audit. The QR4Change Mendeley record is a relevant Pune
pothole/garbage lead, but its 5.81 GiB file inventory includes five videos,
does not match the card's image totals exactly, and does not expose per-file
source/capture provenance needed to clear third-party rights or split leakage.
AlleyFloodNet is a ground-level flood classification candidate, but the
linked dataset's license and source-image rights could not be verified. The
existing `Homeless_people` output is not an appropriate infrastructure
category; do not collect or train person-status imagery. The original model
and labels remain unchanged pending a versioned taxonomy/model decision.

The CivicComp paper and author-linked Kaggle dataset are promising leads, but
the archive schema, license and split were not retrievable. A third-party
CivicAI text dump was temporarily screened and removed: 29,137 rows parsed,
but basic contact/identifier patterns matched 188 rows, duplicate and label
issues were found, and the repository's CC BY-SA/provenance statements are
not authoritative source proof. No text model was trained or evaluated.
Exact metadata, counts, access blockers and next steps are recorded in
[`ai/reports/model_expansion_dataset_audit.md`](../../ai/reports/model_expansion_dataset_audit.md).

## Pretrained XLM-RoBERTa base smoke (9 December 2026)

The optional local environment loaded the MIT-licensed
`FacebookAI/xlm-roberta-base` tokenizer and encoder from the Git-ignored
`ai/models/xlm-roberta-base/` directory. CPU forward passes for illustrative
English, Hindi, and Hinglish strings produced hidden-state shapes `(1, 14,
768)`, `(1, 10, 768)`, and `(1, 13, 768)`. Tokenization-plus-forward timing
was 1,024.6 ms for the first English call, then 70.7 ms and 52.5 ms for the
Hindi and Hinglish calls. These three calls are a functional smoke only; no
classification head, categories, confidence values, accuracy, or language
quality claim is established. The trained civic classifier remains
unavailable. Reproducible optional setup is documented in
`ai/AI_IMPLEMENTATION.md`.


## Current implementation and dataset update (10 December 2026)

The current backend extracts conservative categorical combination into
`backend/app/services/multimodal_fusion_service.py`, called by
`AIService.analyze_report`. It preserves each model's individual output, reports
availability and disagreement, supports text-only and image-only input, and
returns an advisory recommendation without averaging uncalibrated scores. YOLO
can provide a category vote only through an explicitly configured civic
checkpoint. The citizen-selected category remains authoritative in report
submission. Tests cover text-only, image-only, all supported model pairs,
YOLO-only evidence, mixed detections, disagreement, unavailable models, and
empty input. They test behavior, not predictive quality.

Focused AI/NLP/duplicate tests after extracting the dedicated fusion service:
**44 passed, 1 warning in 8.75 seconds**. Command:

```bash
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests/test_ai_fusion.py backend/tests/test_ai_nlp_inference.py backend/tests/test_semantic_duplicates.py backend/tests/test_ai.py backend/tests/test_reports.py::test_ai_recommendation_does_not_overwrite_citizen_selected_category -q
```

Latest complete automated test command:

```bash
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests -q
```

Result: **117 passed, 6 warnings in 21.41 seconds**. All tests used isolated
in-memory SQLite fixtures; this test run did not connect to PostgreSQL. Warnings
were Starlette/httpx deprecations and one existing SQLAlchemy rollback-fixture
warning.

A fresh source review did not yield an appropriate rights-cleared independent
training/evaluation corpus for all requested model tasks. The IEEE CivicComp
paper describes a 48,000-row Hindi/English/Hinglish corpus, but its author-linked
[Kaggle package](https://www.kaggle.com/datasets/shyamtripathi373/civiccomp-hien-hindienglish-civic-complaints)
was unavailable (404) and the data license/schema/splits could not be checked;
the citation is a lead, not acquired training data
([paper](https://doi.org/10.1109/WiSPNET69615.2026.11489415)). Boston's official
311 data exposes structured fields rather than complaint narratives
([metadata](https://learn.microsoft.com/en-us/azure/open-datasets/dataset-boston-safety));
the inspected Chicago 311 schema likewise has no narrative description field
([catalog](https://catalog.data.gov/dataset/311-service-requests)). Neither was
used for NLP.

RDD2022 provides a pothole source lead, but the official Figshare record
indicates approximately 12.36 GB and its per-country archive was inaccessible
for safe selective retrieval here; it was not downloaded
([official record](https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547),
[project repository](https://github.com/sekilab/RoadDamageDetector)). TACO's
aggregate terms do not resolve mixed or missing image-level licenses, so it was
not bulk acquired or trained on
([Zenodo record](https://zenodo.org/records/3354286),
[official repository](https://github.com/pedropro/TACO)). RoLID-11K exposes
repository code licensing but no clear dataset license in the inspected
materials, so it was not used
([repository](https://github.com/xq141839/RoLID-11K)). There remains no verified
new dataset for streetlight faults or street-level waterlogging boxes.

No external training dataset was downloaded in this continuation. No new model
was trained because the available new sources did not satisfy license, access,
annotation, or independent-split requirements. The current synthetic NLP model
remains a functional prototype only. Detailed findings are in
`ai/reports/model_expansion_dataset_audit.md`.

Older paragraphs in this report describing the civic XLM-R checkpoint as absent
refer to the 9 December state and are superseded by the 10 December synthetic
training update above. No real-world NLP evaluation is claimed.
