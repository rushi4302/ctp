# AI implementation and data readiness

## Current experiment status (7 December 2026)

This section supersedes earlier statements below that no dataset/checkpoint
exists. The original Roboflow export is preserved at
`ai/datasets/civic_issues_v1.v1i.yolov8/` and its locally normalized copy is
`ai/datasets/civic_yolo_pothole/`. It is a one-class pothole dataset, with
465/133/67 images and 1,170/360/209 boxes in train/validation/test. Validation
passed for image decoding, box bounds, image/label pairs, exact duplicates and
perceptual duplicates (threshold <=4); source/capture group leakage remains
unverified. A one-epoch smoke run already evaluated the source test split, so
later measurements are exploratory, not an untouched independent result.

Recreate and validate the normalized copy:

```sh
python3 ai/scripts/prepare_pothole_dataset.py
python3 ai/scripts/validate_civic_yolo_dataset.py \
  ai/datasets/civic_yolo_pothole/data.yaml --allow-subset \
  --allow-unverified-groups --report-out \
  ai/datasets/civic_yolo_pothole/validation_report.json
```

The custom detector run uses YOLOv8n initialized from generic
`ai/yolov8n.pt`, Ultralytics 8.3.0, PyTorch 2.7.0 and CPU, 640px, batch 4,
15 epochs. The run and actual results are recorded in
`ai/reports/pothole_training_results.md` after completion. No four-class
checkpoint is produced by this dataset.

The exact training package versions are listed in
`ai/requirements-yolo-training.txt` (Python 3.13.1, macOS arm64 was tested).

## Current runtime behavior

- The existing TFLite image classifier remains active.
- XLM-RoBERTa remains optional. It reports unavailable until a trained local
  model exists at `ai/model/civic_nlp_model`.
- YOLO results are not used as category predictions. Report analysis invokes
  YOLO only when `YOLO_MODEL_PATH` points at custom civic weights. The existing
  `ai/yolov8n.pt` is generic COCO initialization and is not a civic detector.
- Classifier scores are not calibrated. API responses retain the existing
  `suggested_confidence` field for compatibility and add
  `confidence_calibrated: false`; clients should not present these raw scores
  as calibrated probabilities.
- If enabled and a local model is installed, semantic duplicate matching gates
  candidates by the existing category compatibility and 75 m radius, then
  compares multilingual embeddings. A semantic score below the configured
  threshold does not link an issue. If the optional model cannot run, the
  existing rule-based matcher remains the fallback.

## Optional local dependencies

From the repository root, using the backend virtual environment:

```sh
python -m pip install -r backend/requirements-ai-optional.txt
```

The requirements file contains Sentence Transformers and Ultralytics, which
pull heavyweight PyTorch dependencies. Install them only in an environment
with compatible wheels and adequate disk space. Ordinary backend startup does
not require them.

Download the public `intfloat/multilingual-e5-small` model snapshot to
`ai/models/multilingual-e5-small`. Do not commit the model directory. Then
configure:

```dotenv
SEMANTIC_DUPLICATE_ENABLED=true
SEMANTIC_DUPLICATE_MODEL_PATH=ai/models/multilingual-e5-small
SEMANTIC_DUPLICATE_SIMILARITY_THRESHOLD=0.86
```

Run the command from the repository root to fetch the optional model locally:

```sh
hf download intfloat/multilingual-e5-small --local-dir ai/models/multilingual-e5-small
```

The model is MIT licensed and supports multilingual sentence embeddings; the
official model instructions use `query:` and `passage:` prefixes, which the
backend applies automatically.

The threshold above is only a provisional conservative starting point, not a
validated value. Before enabling automatic semantic links in a live dataset,
calibrate it on a human-labelled development pair set and evaluate once on an
independent held-out pair set. Restart FastAPI after changing model settings.

For YOLO inference, set `YOLO_MODEL_PATH` to a locally stored custom checkpoint.
The backend does not download model weights during complaint submission.

## YOLO dataset contract and training

No training dataset is included. The intended local dataset layout is:

```text
ai/datasets/civic_yolo/
  groups.csv                       # relative_image,source_group,split
  images/{train,val,test}/...
  labels/{train,val,test}/...      # YOLO txt; empty files for reviewed negatives
```

`source_group` must identify a shared capture sequence, original video, or
other correlated capture source. Every group must belong to exactly one split.
The configured class IDs are `0 pothole`, `1 garbage`, `2 waterlogging`, and
`3 streetlight` in `ai/config/civic_yolo.yaml`.

Before training, acquire and review eligible source material separately,
retain source/license metadata, convert annotations only when the original
annotation semantics support the target class, and create the group manifest.
Do not turn aerial water segmentation into street-level object boxes or bulb
boxes into full-fixture boxes without an explicitly justified task definition.

```sh
python ai/scripts/validate_civic_yolo_dataset.py ai/config/civic_yolo.yaml
python ai/scripts/train_civic_yolo.py --data ai/config/civic_yolo.yaml \
  --weights ai/yolov8n.pt --epochs 80 --imgsz 640 --batch 8
```

The trainer writes weights, plots, and test metrics under `/tmp/ctp-yolo-runs`
by default; override with `AI_RUNS_DIR`. It validates all three splits,
requires exact image-to-label files, checks exact duplicate images, checks
source groups do not cross splits, and requires each class in each split. The
last condition is intentional: without support for a class, four-class test
metrics would be misleading. It uses the test split only after training for
final reported metrics. The existing generic `ai/yolov8n.pt` is used only as
initialization, never reported as a custom model.

RDD2022 is a reasonable pothole source (official annotations are Pascal VOC;
the public challenge test images are unlabeled). TACO is a possible litter
source, but individual image reuse rights must be checked; its repository
license is for code and is not a blanket image license. FloodNet offers
post-flood aerial semantic masks, not street-level complaint boxes. The public
lamp-state dataset contains bulb-region boxes from Moscow road imagery, not
whole streetlights or Pune complaint photos. Any collected source and mapping
must be recorded before it enters the training set.

## NLP readiness

There is no vetted training corpus or trained model checked into the project.
The notebook under `ai/nlp/` references an absent CSV and is not evidence of a
trained classifier. Public municipal tables with structured problem/detail
fields are not interchangeable with citizen-written complaint narratives.
Do not fine-tune or report NLP metrics until a licensed, reviewed text corpus
has direct source-label mappings and an independent test split.

## Licensing and evaluation notes

The E5 model is MIT licensed. Ultralytics YOLOv8 is AGPL-3.0; use in a network
service or distributed application has source-sharing obligations under that
license unless another applicable license is obtained. This project does not
purchase or assume an enterprise license. Review the current upstream terms
before distributing the integrated application.

Semantic unit tests use controlled encoder stubs to verify matching policy,
not model quality. Real-world precision/recall/F1 require a separate manually
labelled pair dataset. A custom pothole-only YOLOv8n checkpoint has now been
trained and exercised through the existing AI service. Its source-test metrics
are exploratory due to prior test-split viewing and absent source groups; see
`ai/reports/pothole_training_results.md`. No four-class model, NLP metrics, or
real semantic duplicate metrics are available.
