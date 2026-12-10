# AI implementation and data readiness

## NLP synthetic training update (10 December 2026)

A local XLM-RoBERTa civic text classifier has now been fine-tuned from the
existing local `ai/models/xlm-roberta-base/` checkpoint. The experiment used
2,450 generated synthetic English, Hindi, and Hinglish examples across seven
classes (1,953 train / 245 validation / 252 held-out test), grouped by
template-language family before splitting. It ran for four epochs on CPU,
freezing embeddings and the lower eight encoder layers. The validation-selected
checkpoint is `ai/models/civic_nlp_xlm_roberta_v1/` (about 1.13 GB, local and
Git-ignored). The generated dataset is in `ai/nlp/dataset/` and explicitly
marked synthetic.

The synthetic held-out test scored accuracy, macro precision, macro recall,
macro-F1, and weighted-F1 of 1.000. These results are **not estimates of
real-world performance**: labels and language patterns were generated from
templates, and lexical/context values can recur across partitions even though
template groups do not. No human-labeled or independently sourced civic
complaint evaluation set was available. Confidence scores remain uncalibrated.
The checkpoint is loaded locally by `AIService.classify_text`; `/api/v1/ai/models`
and `/api/v1/reports/analyze-ai` were tested. The citizen-selected complaint
category remains authoritative during report creation.

Reproduce with:

```bash
./ctp_env/bin/python ai/scripts/generate_synthetic_nlp_dataset.py
./ctp_env/bin/python ai/scripts/train_civic_nlp.py --device cpu --freeze-layers 8 --epochs 4 --batch-size 2 --gradient-accumulation 4 --max-length 112 --learning-rate 1.5e-5 --patience 2
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests/test_ai_nlp_inference.py -q
```

The script refuses to overwrite an existing output checkpoint. Full measured
metrics and runtime caveats are recorded in
`docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md` and
`docs/final-handover/MODEL_EVALUATION_REPORT.md`.

## Final integration verification (9 December 2026)

### Phase 4 completion boundary (9 December 2026)

The requested three-model training/evaluation milestone is **not complete**.
No new TFLite or XLM-R classifier was trained in this pass because verified
data does not support a responsible held-out evaluation for the existing
four-label image task or multilingual civic text task. No alternate labels
were silently substituted. The existing YOLOv8n pothole + broad-litter
checkpoint is a completed 10-epoch experiment, but its known split limitations
and low litter recall (0.2063) make it exploratory, not production-ready.

Current runtime checks on 9 December used the real multipart
`POST /api/v1/reports/analyze-ai` route and the bundled TFLite interpreter:
HTTP 200, TFLite available, suggested category `Pothole/Road Damage`, and
in-process analysis time 72.519 ms for that single call. This was a functional
route check, not a standardized latency measurement or accuracy result. In
the same Python environment, XLM-R was unavailable because the trained civic
checkpoint is missing. The first API attempt from the application `ctp_env`
could not load custom YOLO because that environment lacks Ultralytics and a
compatible TorchVision NMS runtime. A follow-up real multipart route test
used the isolated training environment with its matching Torch/TorchVision
pair and the validation-selected candidate; YOLO was available and returned
a pothole detection. The focused AI test file passed 17 tests. See
`docs/final-handover/MODEL_EVALUATION_REPORT.md` for the consolidated table
and exact interpretation.

- **TFLite:** the bundled model and labels are present and both copies are
  byte-identical. Runtime tensor inspection confirms float32 input shape
  `(1, 224, 224, 3)` and float32 output shape `(1, 4)`. There is still no
  training source or verified labeled test split. Six bundled image calls are
  functional smoke tests only; accuracy, class metrics, and confusion matrix
  remain unavailable. Two visually inspected litter examples disagreed with
  the model outputs, but those observations are not a measured evaluation.
- **NLP:** `/api/v1/ai/models` reports XLM-R unavailable because
  `ai/model/civic_nlp_model` is absent. The existing notebook refers to a
  missing `dataset/complaints.csv`. CivicDex is a small seed set with duplicated
  requests/split leakage and broad labels that do not map cleanly to the app;
  no checkpoint was trained or evaluated. Do not report NLP as available.
- **E5 semantic matching:** `intfloat/multilingual-e5-small` is downloaded
  locally at the Git-ignored `ai/models/multilingual-e5-small/` path, and the
  real service loaded it with Sentence Transformers 5.7.0 and produced
  normalized multilingual embeddings. A smoke check produced cosine scores
  0.841 for an English pothole paraphrase, 0.918 for a Hindi/English
  waterlogging pair, and 0.725 for an unrelated pothole/streetlight pair.
  These three illustrative pairs are not an evaluation set; notably the
  paraphrase falls below the current provisional 0.86 threshold. The feature
  remains disabled by default until a labeled development/held-out pair set
  supports calibration. A separate rollback-only PostgreSQL test enabled the
  real E5 matcher at the configured threshold and linked two nearby generated
  Drainage reports (English and Hindi paraphrases) to the same civic issue;
  the transaction was rolled back and both reports/users were absent afterward.
- **YOLO/API/PostgreSQL:** a rollback-only FastAPI workflow used the real
  two-class local checkpoint and TFLite model against `civic_db_test`. It
  analyzed generated image bytes, saved a synthetic complaint and linked
  media, preserved the citizen-selected category despite a different AI
  suggestion, added a comment, and persisted `IN_PROGRESS` then `RESOLVED`
  status/history inside the transaction. The outer PostgreSQL transaction was
  rolled back and follow-up queries found no test report or test users. A
  generated geometric scene returned a structurally valid pothole detection
  (class 0, confidence 0.6847, XYXY box); a blank image returned no detections.
  These are response/integration checks, not detector accuracy evidence.
- **Regression checks:** the focused backend AI/duplicate/report tests passed
  44 tests; Flutter analysis reported no issues and 13 Flutter tests passed.
  The Android release build result is recorded in the handover test report.

Model download provenance: the official Hugging Face model card identifies
`intfloat/multilingual-e5-small` as MIT-licensed and specifies the `query:` /
`passage:` prefixes and normalized embeddings used by the service. The local
weights are ignored by Git and are not included in the handover source.

## Expansion audit update (8 December 2026)

The original pothole export and checkpoint remain preserved. A separate,
limited two-class pothole + broad street-litter experiment completed 10 epochs
on 8 December. Its checkpoint is at the Git-ignored local path
`ai/models/civic_yolov8n_multiclass/best.pt`; it is not the planned four-class
model. The pLitterStreet image archive was accessed selectively with HTTP byte
ranges; the full 13.7 GB archive was not downloaded. Test metrics are
exploratory because the pothole test split had previously been viewed and
pLitterStreet parent folders are only a proxy for capture groups. See
`ai/reports/pothole_training_results.md` for measured results and
`ai/reports/model_expansion_dataset_audit.md` for sources and remaining data
gaps.

The AI analysis API now adds per-model `model_name`, nullable `model_version`,
availability `status`, measured `processing_time_ms`, and class-wise scores
where the classifier exposes them. YOLO detections include `class_id` and
bounding boxes. Existing response keys remain. Version is null where the
artifact does not provide an identifiable version; it is not guessed.
The reported duration is the in-process `AIService.analyze_report` duration;
it excludes HTTP transfer, upload handling, database work, and the full
Flutter request lifecycle.

The bundled TFLite model was functionally smoke-tested on six local samples on
8 December 2026. Tensor shape and preprocessing were checked. This was not an
accuracy evaluation: sample filenames were not treated as labels. See
`ai/reports/tflite_functional_smoke_2026-12-08.md`.

## Earlier pothole-only experiment (7 December 2026)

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
`ai/reports/pothole_training_results.md`. This dataset produces only a
pothole-only checkpoint; it is separate from the later limited experiment.

The exact training package versions are listed in
`ai/requirements-yolo-training.txt`. The 15-epoch pothole experiment used
Python 3.13.1; the 10-epoch two-class experiment used isolated Python 3.12.15.

## Limited two-class detector experiment (8 December 2026)

The combined dataset contained 753/196/157 images in train/validation/test,
with pothole and garbage box totals of 1,170/816, 360/159 and 209/160 by
split. The pLitterStreet subset uses eight litter-object categories as broad
garbage; it does not represent every kind of civic waste. YOLOv8n was
initialized from generic `ai/yolov8n.pt`, trained for exactly 10 epochs at
640px and batch 4 with AdamW selected by optimizer auto. CPU was explicitly
selected (MPS was available in this environment but not used). Full metrics,
losses, test error examples and the confusion matrix are in
`ai/reports/pothole_training_results.md` and its linked artifact files.

On the combined, previously seen/proxy-group test split, per-class
precision/recall/mAP@0.5/mAP@0.5:0.95 were pothole
0.6119/0.5694/0.5932/0.3346 and garbage 0.4562/0.2063/0.2357/0.1056.
These are exploratory detection metrics, not generalization or accuracy
claims. The backend service loaded the local checkpoint through
`AIService` with the matching class-name configuration and returned detection
boxes on sample images. It is not enabled in the normal backend configuration
by default. The four-class config still lists waterlogging and streetlight,
but this checkpoint has only pothole and garbage; configure the names to match
the checkpoint if enabling it locally.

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

Run this from the repository root to fetch only the model files required by
Sentence Transformers (about 470 MB), rather than alternate format variants:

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

No complete four-class dataset is available. The preserved training source is
pothole-only, and the limited pLitterStreet subset remains in `/tmp` rather
than being checked in. A local two-class checkpoint is ignored by Git. The
intended future four-class dataset layout is:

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

**Current status update (10 December 2026):** a local classifier has since
been trained on the generated synthetic corpus described at the top of this
document and is now loaded by `AIService.classify_text`. It is functionally
available for local inference, but the synthetic corpus is not suitable for
claiming real-world quality; no independent human-labeled evaluation corpus
exists. The historical readiness findings below describe the 9 December
audit and are retained for provenance.

At the 9 December audit, no trained model was available in the project. The notebook under
`ai/nlp/` references the absent `dataset/complaints.csv`; it is not evidence
of a trained classifier. The public [MIT CivicDex seed corpus](https://huggingface.co/datasets/JadeSamLee/civicdex) was inspected
outside the repository: 1,260 rows across `civicdex_main.csv` and
`civicdex_adapted.csv`, but only 660 unique request IDs; the two files share
600 requests, and seven exact normalized-text groups cross the published
splits. The adapted file's advertised internal split is 540/60/60; its test
rows contain 50 Tamil and 10 Tanglish examples, with no English or code-mixed
test cases. Overall it is mostly Tamil, with fewer Tanglish, English and
code-mixed rows;
the sample categories also do not map one-to-one to the app's complaint
taxonomy (`roads` is broader than pothole, and `water_supply` is broader than
leakage). Its `source_type` includes a `real` value even though the dataset
card describes no real citizen data, so provenance needs clarification before
those rows are treated as real submissions. This is a useful prototype seed,
not yet a sufficiently clean, independent evaluation corpus. No NLP model
had been trained at that audit date. The current synthetic checkpoint is
stored locally at `ai/models/civic_nlp_xlm_roberta_v1/` and is not checked into
Git; the independent human-labeled evaluation corpus remains missing.

## Licensing and evaluation notes

The [E5 model card](https://huggingface.co/intfloat/multilingual-e5-small) lists MIT licensing. [Ultralytics' model licensing guidance](https://docs.ultralytics.com/models) lists YOLOv8 under AGPL-3.0; use in a network
service or distributed application has source-sharing obligations under that
license unless another applicable license is obtained. This project does not
purchase or assume an enterprise license. Review the current upstream terms
before distributing the integrated application.

Semantic unit tests use controlled encoder stubs to verify matching policy,
not model quality. The multilingual E5 weights are now present locally and
real model inference has been smoke-tested; matching is still disabled by
default and the rule-based fallback remains. Real-world
precision/recall/F1 require a separate manually labelled pair dataset. The
custom pothole-only YOLOv8n checkpoint and limited two-class YOLOv8n checkpoint
are real local models. Both test results are exploratory due to prior pothole
test-split viewing and absent verified source groups; see
`ai/reports/pothole_training_results.md`. No damaged-streetlight or
waterlogging detector class has been trained.

## PostgreSQL readiness (read-only verification, 8 December 2026)

The application settings continue to force FastAPI and Alembic to
`civic_db_test`. No backend setting, `.env`, or database contents were
changed. A transient SQLAlchemy connection using the existing local settings
connected to `civic_db` in a read-only transaction because this audit
specifically requested its schema check. It showed only the legacy `users`,
`posts`, and `comments` tables plus `alembic_version`; the stored revision
`4dbd84e49af0` is not present in the repository's migration graph. Its
`comments` table uses `post_id`, which does not match the current report
comment model. This is not the civic-platform schema and no migration was
attempted.

The existing `civic_db_test` database was found, and read-only SQLAlchemy
inspection verified every application model table and column against its
schema with no missing or extra application columns. Its revision is
`60c3a102958b`, the repository's Alembic head. Backend tests use in-memory
SQLite; no database-writing integration tests were run. A production migration
plan requires an approved isolated clone and a designed bridge from the
untracked legacy revision; no in-place migration is proposed or performed.
The read-only SQLAlchemy query run during the 8 December verification returned
database `civic_db_test`, user `civic_user`, port 5432. Backend configuration
remains pinned to this database; the separate legacy `civic_db` inspection
above was read-only and did not change the configuration.

## Phase 1 image/text dataset acquisition (9 December 2026)

No model or application code changed in this phase. The original TFLite model
is preserved and remains functionally loadable, but its training source and
an independent labeled test set are still unknown. Six local images remain a
functional smoke only. Its `Homeless_people` output is inappropriate for
civic issue classification because housing status cannot be inferred safely
from appearance; do not collect or train for this label. Any future model
taxonomy change must be versioned and must not silently relabel the existing
checkpoint.

The QR4Change Mendeley Data v2 record is a promising Pune-ground-level source
for pothole and garbage classification, but its public inventory (~5.81 GiB,
4,938 files including five MP4s) does not reconcile with the displayed image
counts. The CC BY 4.0 record also warns that third-party content may need
additional permission; visible file metadata does not identify each image's
source/capture group. No archive was downloaded. AlleyFloodNet reports
1,110 ground-level flood/non-flood photos and a published split, but the
article license does not establish rights to the Google/YouTube images; its
linked Kaggle data card/license could not be inspected. The streetlight
monitoring archive is CC BY 4.0 but consists of fixed pole-mounted lamp-state
images and is not evidence for citizen-view damaged-streetlight recognition.
No candidate supplies the verified, rights-cleared four-class data needed
for a defensible TFLite replacement or full evaluation.

The CivicComp paper reports a 48k English/Hindi/Hinglish corpus across seven
categories, and the author links a Kaggle record, but the dataset schema,
license, files, and split were not accessible during this audit. A third-party
CivicAI repository's claimed CC BY-SA 4.0 JSONL was downloaded temporarily
for metadata/privacy screening (29,137 rows), then removed. Basic
email/phone/URL/12-digit-number patterns flagged 188 rows; these are screening
signals, not confirmed PII, and contradict a blanket assumption that the file
is ready for training. The data also has duplicate instructions, imbalanced
and non-identical labels, and no authoritative row provenance or independent
split. It was not used to train a model in this 9 December audit. At that date the
expected `ai/model/civic_nlp_model` path was absent. The later synthetic
classifier lives at `ai/models/civic_nlp_xlm_roberta_v1/`; it is a separate
prototype and does not change the data-quality limitation.

Detailed source checks, counts, limitations, and an acquisition/annotation
plan are in `ai/reports/model_expansion_dataset_audit.md` and
`ai/reports/tflite_functional_smoke_2026-12-08.md`. No training data or
checkpoints were added to the repository, no test or metric was created, and
no database was used or modified.

## Phase 2 pretrained NLP runtime smoke (9 December 2026)

The optional local environment `ctp_env` now has Transformers 4.57.6, PyTorch
2.15.0, SentencePiece 0.2.3, Safetensors 0.8.0, and Hugging Face Hub 0.36.2.
The MIT-licensed `FacebookAI/xlm-roberta-base` weights and tokenizer files
were downloaded under the ignored `ai/models/xlm-roberta-base/` directory;
the selected Safetensors checkpoint is about 1.0 GiB (the repository's full
model page lists other framework variants which were not downloaded).
The base model supports representations across 94 languages according to its
model card, but this is not evidence of equal performance for local complaint
language or Hinglish.

On this 8 GiB RAM Apple Silicon Mac, the tokenizer and base encoder loaded
locally. A CPU forward pass produced hidden-state tensor shapes `(1, 14,
768)` for the English sample, `(1, 10, 768)` for Hindi, and `(1, 13, 768)`
for Hinglish. Measured tokenization-plus-forward times were 1,024.6 ms,
70.7 ms, and 52.5 ms respectively; the first English call includes cold
runtime effects and these three illustrative calls are not a benchmark.
Peak memory was not measured. This verifies tokenizer/encoder execution only:
the script deliberately emits no civic category or confidence.

`AIService.classify_text` continues to load only a fine-tuned local
sequence-classification checkpoint from `ai/model/civic_nlp_model`. That
directory remains absent; `/api/v1/ai/models` therefore continues to report
the civic text classifier unavailable. Complaint submission and image
analysis do not depend on the base encoder. Reproduce the optional local
download and smoke with `backend/requirements-ai-nlp.txt`,
`ai/scripts/download_xlm_roberta_base.py`, and
`ai/scripts/smoke_xlm_roberta_base.py`.


## Current multimodal fusion behavior (10 December 2026)

`AIService.analyze_report` delegates category evidence combination to
`backend/app/services/multimodal_fusion_service.py`. The service preserves the
individual NLP, TFLite and optional YOLO results, accepts text-only and
image-only requests, supports available pairs, and marks disagreement or
missing models as uncertain. It does not average raw confidence values. A
consensus recommendation is advisory; citizen-selected categories remain
authoritative. The service and API integration are covered by
`backend/tests/test_ai_fusion.py` and the complete backend suite. No paired,
independently labeled text/image dataset is available, so no fusion-quality
claim is made.

Dataset screening updates and acquisition/license blockers are recorded in
`ai/reports/model_expansion_dataset_audit.md`. No additional corpus was
downloaded or model trained in this continuation.
