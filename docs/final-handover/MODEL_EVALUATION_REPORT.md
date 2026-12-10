# Model evaluation report

## YOLOv8

The original one-class pothole model remains a separate baseline. Its recorded
source-test results are in [`ai/reports/pothole_training_results.md`](../../ai/reports/pothole_training_results.md)
and `ai/reports/pothole_training_metrics.json`. The test split contains 67
images and 209 boxes. It had already been viewed in an earlier smoke run, so
those metrics are exploratory and do not estimate real-world accuracy.

A separate 10-epoch two-class pothole + broad street-litter experiment
completed on 8 December 2026. The test metrics were:

| Class | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| pothole | 0.6119 | 0.5694 | 0.5932 | 0.3346 |
| garbage/litter | 0.4562 | 0.2063 | 0.2357 | 0.1056 |
| Combined | 0.5340 | 0.3878 | 0.4144 | 0.2201 |

These are exploratory split metrics, not real-world accuracy: the pothole
test split was previously viewed and pLitterStreet parent folders are only a
proxy for capture groups. Full methodology, losses, latency, false-positive
checks and error examples are in
[`ai/reports/pothole_training_results.md`](../../ai/reports/pothole_training_results.md).
Machine-readable artifacts are `ai/reports/civic_yolov8n_two_class_test_metrics.json`,
`ai/reports/civic_yolov8n_two_class_results.csv`, and
`ai/reports/civic_yolov8n_two_class_training_config.yaml`. The confusion
matrix and examples are under `docs/research-paper/figures/` with the
`civic_yolov8n_two_class_` prefix.

The new checkpoint is stored locally and ignored by Git at
`ai/models/civic_yolov8n_multiclass/best.pt`; it has two classes only. It is
not enabled in the normal backend environment by default. A FastAPI TestClient
POST to `/api/v1/reports/analyze-ai`, with authentication dependency overridden
and no database write, returned HTTP 200, TFLite and custom YOLO `available`,
and two garbage detections. A separate `/api/v1/ai/models` TestClient check
reported missing XLM-RoBERTa weights and disabled semantic E5.

## Other models

- TFLite: six-image functional inference smoke only. Two visually apparent
  garbage disagreements were recorded, but there is no labeled test set and
  no accuracy metric. See `ai/reports/tflite_functional_smoke_2026-12-08.md`.
- XLM-RoBERTa: no verified fine-tuned local model or independent classification
  evaluation; the API reports unavailable because the model directory is
  absent.
- Semantic duplicate matching: `intfloat/multilingual-e5-small` is now stored
  locally (ignored by Git) and actual inference was verified. Three
  illustrative similarities were 0.841 (English paraphrase), 0.918
  (Hindi/English related pair), and 0.725 (unrelated pair). No labeled civic
  pair set exists to estimate quality or calibrate the provisional 0.86
  threshold, so the feature remains disabled by default and rule-based
  matching remains the active path.

## PostgreSQL-backed application smoke (9 December 2026)

A FastAPI `TestClient` flow used an outer SQLAlchemy transaction on
`civic_db_test` and rolled it back after completion. It analyzed generated
image/text, submitted a generated synthetic complaint with an image, confirmed
the citizen-selected category remained authoritative, created a comment,
updated status through `IN_PROGRESS` and `RESOLVED`, and retrieved report,
media linkage, comment, and status history. The local two-class YOLO
checkpoint and TFLite both reported available. Follow-up queries confirmed
zero test users and reports remained after rollback. No schema change or
migration was made; `civic_db` was not queried.

With semantic matching explicitly enabled for a separate rollback-only test,
the real E5 service linked two nearby generated Drainage reports (English and
Hindi descriptions) to the same civic issue at threshold 0.86. The related
report count became 2. This verifies the integration path on one constructed
pair; it does not measure duplicate precision, recall, or false-positive rate.

## Reproducibility evidence

The original pothole training configuration and metrics remain in the
`pothole_training_*` artifacts. The additional two-class split manifest,
validation report, per-epoch CSV, arguments and test metrics are retained in
the `civic_yolov8n_two_class_*` artifacts under `ai/reports/`. No training
dataset image archive was copied into the repository. Only the local model
checkpoint is kept in the Git-ignored `ai/models/` directory.

## TFLite/NLP dataset follow-up (9 December 2026)

No new TFLite or XLM-RoBERTa model was trained. QR4Change (Mendeley Data
v2) is a relevant Pune pothole/garbage dataset lead, but its ~5.81 GiB
inventory includes videos and does not reconcile with the card's image counts;
per-file source rights and capture groups remain unclear. AlleyFloodNet
contains ground-level flood/non-flood images, but image rights are not
established by its paper license and the Kaggle data card could not be
inspected. The current TFLite model's `Homeless_people` label is unsuitable
for inferring housing status from appearance; the original checkpoint was
preserved, with no replacement taxonomy silently applied.

The CivicComp paper and author-linked Kaggle record are promising multilingual
classification leads, but the downloadable schema, license and split were not
available for verification. A third-party CivicAI JSONL was temporarily
screened and removed; 29,137 rows parsed, basic contact/identifier patterns
matched 188 rows, and repeated/ambiguous labels plus unverified provenance
prevented safe training. No NLP model was trained. Detailed findings and the
acquisition plan are in
[`ai/reports/model_expansion_dataset_audit.md`](../../ai/reports/model_expansion_dataset_audit.md).

The pretrained `FacebookAI/xlm-roberta-base` MIT model was downloaded
locally (ignored by Git), and its tokenizer and encoder completed CPU
forward passes for illustrative English, Hindi, and Hinglish inputs. The
observed hidden-state shapes were `(1, 14, 768)`, `(1, 10, 768)`, and
`(1, 13, 768)`; first/next call timings were 1,024.6/70.7/52.5 ms. This
demonstrates multilingual encoder execution only. Civic text classification
is still unavailable because no verified fine-tuned classification checkpoint
exists. Reproduction details are in `ai/AI_IMPLEMENTATION.md`.

## Phase 4 consolidated measured-results snapshot (9 December 2026)

The project does not yet meet the requested three-trained-model acceptance
criteria. The table below separates measured results from unavailable metrics;
it does not treat functional smoke calls as accuracy evaluation.

**TABLE I. AI model performance evaluation of the proposed system**

| Model | Task | Accuracy | Precision | Recall | F1-score | mAP@0.5 | Latency as measured |
|---|---|---:|---:|---:|---:|---:|---|
| Existing TFLite model | Four-output image classification | Not measured | Not measured | Not measured | Not measured | N/A | Six functional calls only; per-call observations 8.909–57.974 ms, not an accuracy benchmark |
| YOLOv8n, pothole + broad litter, initial | Object detection | N/A | Combined 0.5340; pothole 0.6119; litter 0.4562 | Combined 0.3878; pothole 0.5694; litter 0.2063 | Combined 0.4493; pothole 0.5899; litter 0.2841* | Combined 0.4144; pothole 0.5932; litter 0.2357 | Warm local single-image call median 76.44 ms (p95 80.70 ms); not HTTP or end-to-end latency |
| YOLOv8n, validation-selected fine-tune candidate | Object detection | N/A | Combined 0.4882; pothole 0.5543; litter 0.4221 | Combined 0.5261; pothole 0.7273; litter 0.3250 | Combined 0.5065; pothole 0.6291; litter 0.3672* | Combined 0.4936; pothole 0.6977; litter 0.2895 | Warm local single-image call median 56.97 ms (p95 62.66 ms); not HTTP or end-to-end latency |
| XLM-RoBERTa fine-tuned 7-class classifier | Multilingual civic text classification | Synthetic held-out test only: accuracy 1.0000, macro precision/recall/F1 1.0000, weighted-F1 1.0000; not a real-world estimate | N/A | N/A | N/A | N/A | Test set is 252 generated synthetic texts (36/class); templated data is readily separable and requires independent human-labeled validation before any real-world claim. |

YOLO per-class mAP@0.5:0.95 was 0.3346 for pothole and 0.1056 for broad
street litter (combined 0.2201). The YOLO values come from the project’s
recorded exploratory test run; the pothole test split had already been viewed,
and pLitterStreet folder groups are only a proxy for capture groups. Treat
these as split-specific exploratory measurements, not independent real-world
performance. The fine-tuned candidate was chosen on validation data; its
one-time evaluation on the same previously exposed test split is also
exploratory. It raised broad-litter recall and mAP while reducing precision,
so it is an experimental candidate rather than a production claim. Full
per-class metrics, validation comparisons, errors, losses, timing method,
configuration, and dataset caveats are in
[`ai/reports/pothole_training_results.md`](../../ai/reports/pothole_training_results.md).
*F1 values are derived as the harmonic mean of the recorded precision and
recall at the reported operating point; they are rounded to four decimals and
are not separate measurements from a different threshold.

The TFLite result is functional inference only: six bundled sample images
ran through the model, but they have no verified ground-truth manifest. The
sample names and apparent contents do not establish correctness. TensorFlow
Lite model training was not performed because no rights-cleared, source-grouped
four-label dataset or original training provenance was verified. The existing
`Homeless_people` label was not used to train a replacement because housing
status must not be inferred from appearance.

At the time of the 9 December snapshot, XLM-RoBERTa classification had not
been trained, and the endpoint reported the civic classifier unavailable. The
10 December synthetic training update below supersedes that implementation
status, but it does not resolve the lack of a real, independently labeled
English/Hindi/Hinglish evaluation corpus.

### Implementation and verification status

| Component | Status | Evidence and limitation |
|---|---|---|
| Existing TFLite model | Implemented; functionally tested; not accuracy-evaluated | Six real interpreter calls are recorded in `ai/reports/tflite_functional_smoke_2026-12-08.md`; no labeled held-out test set or training artifact is available. |
| YOLOv8n pothole + broad litter | Trained and evaluated; partially integrated; exploratory | Initial and fine-tuned local checkpoints exist with measured run artifacts. The real AI API route loaded the fine-tuned checkpoint and returned YOLO detections when run in the isolated compatible training environment with `YOLO_MODEL_PATH` and matching class names. The default `ctp_env` lacks Ultralytics, and the custom model is opt-in. |
| XLM-RoBERTa civic classifier | Implemented and functionally tested; trained only on synthetic text; real-world quality unverified | Local `ai/models/civic_nlp_xlm_roberta_v1/` checkpoint, training JSON, and 21 English/Hindi/Hinglish inference prompts exist. Held-out synthetic test metrics are all 1.0000, which do not estimate genuine complaint performance. The checkpoint is local and Git-ignored. |
| Multimodal AI response | Partially integrated and unit/API tested; comparative quality unverified | The response can include XLM-R text, TFLite image, optional configured YOLO detections, availability and uncertainty. Category recommendations are advisory; citizen-selected category remains authoritative. Scores are not calibrated and no paired labeled text/image dataset supports fusion-quality metrics. |

The same-day focused verification command was
`PYTHONPATH=backend ctp_env/bin/python -m pytest backend/tests/test_ai.py -q`:
17 passed, with one Starlette/httpx deprecation warning. A separate
authenticated-dependency-overridden FastAPI TestClient request exercised the
real multipart route and real TFLite interpreter; it returned HTTP 200. These
checks establish current service behavior, not classifier quality. Two report
submission regression tests also passed using the in-memory SQLite fixture.
The fine-tuned candidate checkpoints are kept in the Git-ignored `ai/models/`
directory; no existing checkpoint was overwritten. No PostgreSQL database was
accessed or changed in this Phase 4 pass.

## XLM-RoBERTa synthetic training update (10 December 2026)

The local seven-class classifier was fine-tuned from the existing local
XLM-R base model using 2,450 generated synthetic English/Hindi/Hinglish texts:
1,953 train, 245 validation, and 252 held-out test examples. Data was grouped
by label-language-template family before splitting; these are generated
examples, not citizen submissions or labels collected from a municipal
service. CPU training ran four epochs, selecting epoch 4 by validation
macro-F1. Train loss by epoch: 1.223805, 0.199862, 0.022292, 0.005602;
validation loss: 0.400655, 0.194285, 0.075154, 0.009501. Final validation
macro-F1 was 1.0000.

On the one held-out **synthetic** test evaluation (36 examples per class),
accuracy, macro precision, macro recall, macro-F1, and weighted-F1 were all
1.0000; test loss was 0.002180. The perfect score demonstrates the generated
templates' separability and is not a real-world accuracy estimate. No
independent human-labeled text set is available. Raw softmax scores are not
calibrated probabilities.

Warm local CPU model-call timing was median 79.19 ms and p95 80.34 ms after
three warmups and 25 measured calls. This excludes FastAPI, image processing,
and network latency. The model checkpoint is
`ai/models/civic_nlp_xlm_roberta_v1/` (1,134,379,100 bytes, ignored by Git).
The exact configuration, dataset hash, checkpoint hashes, confusion matrix,
and per-class metrics are recorded in
`ai/reports/civic_nlp_synthetic_v1_evaluation.json`.

The generator and trainer commands are in `ai/scripts/`. The focused combined
test command ran **41 passed** with one Starlette/httpx deprecation warning:

```bash
PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests/test_ai_fusion.py backend/tests/test_ai_nlp_inference.py backend/tests/test_semantic_duplicates.py backend/tests/test_ai.py backend/tests/test_reports.py::test_ai_recommendation_does_not_overwrite_citizen_selected_category -q
```

The test fixture uses temporary SQLite; this run made no PostgreSQL database
connection or write. See `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`
for the detailed metrics and interpretation.


## Latest verification and dataset review (10 December 2026)

The latest complete backend suite passed **117 tests with 6 warnings in 21.41
seconds** using `PYTHONPATH=backend ./ctp_env/bin/python -m pytest
backend/tests -q`. These are isolated SQLite-backed tests and not live database
verification. The dedicated fusion tests exercise text-only, image-only, model
pairs, YOLO-only, disagreement, unavailable models, and empty inputs; they do
not measure fusion accuracy.

No new external dataset was downloaded or used. CivicComp's linked package was
unavailable for schema/license/split verification; Boston and Chicago 311
sources inspected here are structured records without narrative text; RDD2022
was too large for safe selective retrieval in the current environment; TACO has
mixed or missing per-image rights; and RoLID-11K's dataset license was not
verified. These sources therefore produced no new training metrics. See
`ai/reports/model_expansion_dataset_audit.md` and the updated Black Book AI
evaluation report for exact source notes.
