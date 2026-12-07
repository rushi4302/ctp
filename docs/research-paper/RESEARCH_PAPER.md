# An AI-Driven Civic Intelligence and Transparency Platform for Urban Issue Detection and Complaint Management

**Research manuscript — implementation study**
**Project:** AI Civic Intelligence & Transparency Platform
**Branch:** `ai-completion`
**Evaluation date:** 7 December 2026
**Authors / institution / course:** [Insert approved author and institutional details]

> This manuscript documents a local software implementation and experiments. The platform has not been validated in municipal operations. Synthetic test records are not official civic data. Replace bracketed items only with verified institutional information.

## Abstract

Urban service requests often arrive as unstructured text and photographs, while residents have limited visibility into triage and resolution. This implementation study describes a Flutter and FastAPI civic issue platform backed by PostgreSQL, with a TensorFlow Lite image classifier, optional YOLOv8 object detection, an optional multilingual semantic duplicate matcher, and explainable rule-based civic issue linking. The existing classifier was exercised on six bundled JPEGs as a functional inference smoke test; these images have no verified ground-truth labels, so no accuracy claim is made. A public Roboflow export was audited and contains one class, pothole, rather than the planned four classes. Its 665 images have valid YOLO boxes across the supplied train/validation/test folders, but source grouping is unavailable. A custom YOLOv8n model is being trained from the checked-in generic YOLOv8n initialization on CPU. Because an earlier one-epoch smoke experiment viewed the source test split, any final metrics on that split are exploratory and cannot be represented as a pristine independent estimate. The text classifier has no local trained civic checkpoint, and real semantic-embedding inference has not been verified. The study therefore separates functional software checks from model evaluation and identifies data provenance, representativeness, licensing, privacy, and operational validation as prerequisites for deployment.

**Keywords:** civic technology; object detection; complaint management; transparency; YOLOv8; multilingual NLP; duplicate detection; explainable indicators

## 1. Introduction

Municipal service issues such as damaged roads, waste accumulation, waterlogging, and faulty streetlights can be reported through citizen-facing applications. A digital platform can structure these reports, attach evidence and coordinates, and expose status changes. Computer-vision and language models may support triage, but model predictions must remain distinct from citizen input and administrative decisions.

This project studies the implementation of a shared mobile/web complaint workflow and its current AI components. The emphasis is on integration boundaries and honest evaluation: classifier outputs are advisory, issue linking is separate from report creation, and synthetic development data are not treated as evidence of actual municipal performance.

## 2. Problem statement

The platform must accept reports with a citizen-selected category, description, image, and location; help reviewers inspect evidence; identify likely reports about the same underlying issue; persist assignments and status history; and expose transparent aggregate indicators. Existing project scaffolding included multiple AI approaches, but model assets and labeled data were incomplete. The research problem is therefore both a system-integration problem and a data-readiness problem. It is not assumed that model availability implies useful predictive quality.

## 3. Research objectives

1. Trace and preserve the existing complaint and civic-issue workflow.
2. Audit and validate a legally sourced, labeled object-detection dataset.
3. Train a first pothole-only detector from a generic pretrained initialization, if the local runtime completes.
4. Integrate optional detections without overriding the citizen-selected category.
5. distinguish functional checks and timing measurements from accuracy evaluation.
6. Document missing data and model prerequisites for remaining classes and NLP evaluation.

## 4. Related work

YOLO introduced a single-stage object detection formulation that predicts bounding boxes and class probabilities from an image [1]. This project uses Ultralytics YOLOv8 tooling [4] and a generic YOLOv8n initialization as transfer-learning initialization; the implementation is not the original YOLO paper's model. Cross-lingual language model research demonstrates transfer across languages, including XLM-RoBERTa [2], while Sentence-BERT enables efficient sentence-vector similarity [3]. These prior works motivate possible components but do not establish performance on local civic complaints.

Public datasets differ in target definitions and annotation schemes. The downloaded civic issue export is pothole-only. Datasets for litter, flood imagery, or streetlight infrastructure cannot be merged merely because their labels sound related: scene perspective, annotation type, license, source grouping, and operational meaning must be reviewed first. In particular, detecting a lighting pole does not determine whether a lamp is faulty, and flood extent segmentation is not equivalent to a street-level waterlogging bounding box.

## 5. Methodology

### 5.1 System architecture and complaint workflow

The system has a Flutter client, FastAPI backend, PostgreSQL persistence, local media storage, and AI service code. A citizen submits a report through the API. The report's chosen category is retained as authoritative. Image analysis can call the TFLite classifier; configured YOLO weights can separately return object detections with labels, confidence scores, and bounding boxes. Text classification is optional and reports unavailable when its local model is missing. The issue service applies existing rule-based matching and may use an optional semantic embedding service when enabled and available; the semantic path retains category and geographic gates and falls back to rules on unavailable inference. Reports are stored and associated with a unique civic issue according to the existing service logic. Administrator assignment, status updates, comments/history, and resolution evidence use persisted backend operations. Dashboard statistics and Civic Health Index values are derived from database issue records; in local development they must not be represented as official municipal statistics.

This is a source-level description of the implemented workflow. Model or database behavior is claimed as verified only where an explicit runtime check or test is reported below. Backend tests in this project use isolated SQLite fixtures unless stated otherwise; this manuscript does not claim a live PostgreSQL read.

### 5.2 Object-detection dataset

Source: Roboflow Universe export identified in its `README` as `civic_issues_v1`, version 1, CC BY 4.0 [5, 6]. The preserved source export is `ai/datasets/civic_issues_v1.v1i.yolov8/`. A preparation script creates a canonical working copy at ignored path `ai/datasets/civic_yolo_pothole/` and repairs the YAML paths without modifying the source export.

Measured directory size is approximately 50 MB for both the original export and the normalized working copy.

| Split | Images | Label files | Pothole boxes |
|---|---:|---:|---:|
| Train | 465 | 465 | 1,170 |
| Validation | 133 | 133 | 360 |
| Test | 67 | 67 | 209 |
| Total | 665 | 665 | 1,739 |

![Measured pothole box counts by source dataset split](figures/pothole_split_counts.svg)

*Figure 1. Counts are read from the prepared dataset labels by `ai/scripts/plot_yolo_dataset_distribution.py`; this chart does not represent model performance.*

All inspected images decode successfully and are 640×640. Labels use one contiguous class ID (0, `pothole`) and valid normalized boxes. There are no empty labels, orphan labels, exact-image duplicates, or candidate perceptual duplicates under the validator's 64-bit difference-hash threshold of Hamming distance ≤4. The initial export's relative train/validation/test paths did not resolve from the copied export directory; the preparation script writes a canonical YAML for the working copy. The dataset supplies no capture/video/source-group identifiers, so image-level duplicate checks cannot establish source-group independence or rule out near-identical captures at larger visual differences.

The source test split was evaluated in a one-epoch smoke run to verify the training pipeline before the 15-epoch run. Consequently, the split has been viewed and must be considered exploratory. Any subsequent metrics on this split are not an untouched independent estimate. A new externally collected or otherwise untouched test set is required for an unbiased final evaluation.

### 5.3 YOLOv8n method

The initial checkpoint `ai/yolov8n.pt` is a generic pretrained YOLOv8n checkpoint, not a civic model. It initializes a one-class pothole detector using Ultralytics 8.3.0, PyTorch 2.7.0, Python 3.13.1, 640-pixel images, batch size 4, random seed 42, deterministic mode, and 15 requested epochs on CPU. The host is macOS arm64 with 8 GB RAM; MPS was unavailable to PyTorch, so training uses CPU. Actual elapsed duration, completion epoch, test results, per-class values, inference timings, and error examples are recorded only after the run completes and are inserted in Section 8 from its generated `test_metrics.json`.

Evaluation uses the source test split and Ultralytics detection metrics (precision, recall, mAP@0.5, mAP@0.5:0.95), plus per-class metrics, confusion matrix, warm single-image prediction timings and manually matched false-positive/missed-box counts at IoU 0.5. The run script's default inference threshold is used for error-example matching. Those error counts are descriptive for the configured threshold, not a calibrated operating point. Since the test split was inspected by smoke evaluation, all results are labeled exploratory.

### 5.4 Image classification

The existing `ai/model/civic_model.tflite` is loaded by the backend's AI service using LiteRT (or its configured TensorFlow Lite fallback). Images are resized to 224×224 RGB, normalized to float32 [0,1], and passed to a four-output model. The six bundled JPEGs previously produced outputs; they are functional smoke inputs without a ground-truth manifest. Thus, they support only the statement that inference returned outputs, not classification accuracy. Output scores are uncalibrated model scores.

### 5.5 NLP and duplicate detection

An XLM-RoBERTa loader is present, but the expected local civic classifier and tokenizer directory is absent. No suitable labeled civic text corpus was acquired or used to fine-tune a classifier. Real NLP precision, recall, F1, and confusion matrix are unavailable.

The existing deterministic duplicate-linking service remains the operational fallback. It uses category compatibility, geospatial distance, and text-token similarity rules. An optional multilingual Sentence Transformer integration is present in source but has not been validated with a locally available model and independently labeled pairs. Unit tests with controlled stub embeddings verify policy gates only; they do not measure real semantic duplicate quality. No semantic duplicate precision, recall, F1, or false-positive rate is claimed.

### 5.6 Civic Health Index

The existing explainable Civic Health Score is based on unique civic issue records (with at least one linked report) and returns no score when fewer than five issues qualify. The score is a weighted combination of: resolved/closed share (resolution component), assigned/in-progress/resolved/closed share (handling component), an unresolved high/critical severity penalty, pending-age penalty for pending issues older than seven days, and recurrence health based on issues with multiple linked reports. The source-code weights are 0.30, 0.20, 0.25, 0.15, and 0.10 respectively. This is an application-defined indicator, not a validated measure of municipal service quality. No formula changes are made by this study.

## 6. Dataset acquisition and licensing

The pothole export identifies CC BY 4.0 in its included README. Attribution and license notices must be retained when redistributing the dataset or derivatives. Only this pothole dataset was locally prepared for training. Other classes are not silently inferred from unrelated datasets. Additional candidate archives were not acquired in this run: shell-side DNS/network access to dataset hosts failed, and the UI browser surface was unavailable for downloads. No login gate or terms acceptance was bypassed. pLitterStreet's reported 13.7 GB image archive [12] is also unsuitable for a local download/expand with roughly 28 GB free disk; TACO requires per-image rights review [8]; StreetScouting detects lighting poles rather than faulty lamps [9]. FloodDET is a promising CC BY 4.0 COCO candidate [7], but the archive itself could not be retrieved and its labels have not been inspected locally, so it is not included in any training or metric.

Public candidates reviewed during this work include pLitterStreet (garbage, CC BY 4.0; reported large image archive), TACO (litter annotations with image-level licensing that varies by source), FloodDET/FloodNet-related flood data (flood scenes or segmentation that may not match street-water boxes), and StreetScouting (lighting-pole infrastructure boxes, not failed-light state). These candidates were not acquired into the training corpus for this run. Their license and label semantics require record-level review before inclusion. No four-class dataset or four-class model is claimed.

## 7. Experimental setup and integrity

The validator command and trainer command are recorded in `ai/reports/pothole_dataset_validation.md` and in the training report delivered with the weights. Training artifacts are written outside the repository under `/tmp/ctp-yolo-runs` to keep model weights and large outputs out of Git. Backend AI unit tests run in the existing Python environment and mock the optional YOLO library for loader and policy cases; this is distinct from real checkpoint inference. No database migrations or database record changes were performed for AI work.

The test split was used in a smoke run before final training. It is therefore not independent of all experiment decisions. Dataset grouping is unknown, and no external validation set exists. Any metrics below are exploratory split metrics, not a deployment estimate. Training accuracy or training loss is not reported as test accuracy.

## 8. Results

### 8.1 Dataset validation

The validator passed on 665 images with the class distribution shown in Section 5.2; all boxes and images passed the checks described above. Exact duplicates: 0. Perceptual near-duplicate candidates at Hamming distance ≤4: 0. Source groups verified: no. This check does not prove complete leakage absence.

### 8.2 Custom pothole detector

**Training status:** Completed 15 requested epochs on CPU in 2,761.25 seconds (46 minutes 1.25 seconds). Test evaluation took 15.48 seconds.
**Checkpoint:** Local ignored `ai/models/civic_yolov8n_pothole/best.pt` (5.4 MB); SHA-256 `d2f4d24448a0f283e6bb962a1e8be4ffe7caa3ddbf9a26e417f3cf4cea0e24be`. The checkpoint reloaded through the actual `AIService` class and returned pothole detections; the full FastAPI route was not run with this model because the backend environment lacks optional inference dependencies.
**Source-test metrics:** 67 images and 209 ground-truth boxes: precision 0.6609, recall 0.6062, mAP@0.5 0.6644, mAP@0.5:0.95 0.3747. Per-class values are the same for the single class, `pothole`.
**Confusion matrix:** Ultralytics confusion matrix for the pothole-only source test split (exploratory; previously viewed during smoke evaluation).
![YOLOv8n exploratory source-test confusion matrix](figures/pothole_test_confusion_matrix.png)
**Error examples:** [`pothole_error_false_positives.jpg`](figures/pothole_error_false_positives.jpg) came from an image with 9 false positives and 1 missed ground-truth box; [`pothole_error_missed_boxes.jpg`](figures/pothole_error_missed_boxes.jpg) came from an image with 1 false positive and 10 missed boxes. Both are actual model prediction renderings from the source test split.
**Inference latency:** Five warmups followed by 30 repeated local single-image `YOLO.predict` calls measured median 72.62 ms and p95 74.96 ms on this Mac CPU. This includes local file decode and the prediction call; it is not API or end-to-end app latency. The separate Ultralytics validation-batch internal measurements were 2.23 ms preprocessing, 205.11 ms inference, and 0.97 ms postprocessing per image. Do not conflate the two modes.
**Integrity note:** An earlier one-epoch smoke run examined this test split; these values are exploratory, and dataset source-group leakage also cannot be excluded. A fresh independently collected or untouched test cohort is required for unbiased evaluation.

### 8.3 Existing classifier and backend tests

The six-image TFLite outputs and warm function timings are documented in `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`; no accuracy is inferred. The actual trained checkpoint was loaded and called through `AIService` with real inference dependencies: source test images returned one and multiple pothole detections, malformed image bytes returned `available=false`, and model loading remained cached. The import used a minimal injected settings object because the active backend Python 3.12 environment lacks Torch/Ultralytics, so this was not a live FastAPI endpoint test. A blank white image generated a false-positive pothole detection (confidence 0.3245). The empty-list no-detection branch passed a mocked unit test; the trained checkpoint did not abstain on that negative input. These checks demonstrate code and model execution, not predictive reliability. The full raw records are in `ai/reports/pothole_service_inference_smoke.json`.

### 8.4 Unavailable measurements

No four-class YOLO metrics, XLM-R metrics, semantic duplicate metrics, independently labeled TFLite accuracy, or real-municipality operational outcomes are available. These are unavailable measurements, not zero performance.

## 9. Discussion

The validated annotation structure permits a first pothole-only fine-tuning experiment, but it does not provide evidence for garbage, waterlogging, or streetlight recognition. The 67-image source test split is small, has no group provenance, and was used in an earlier pipeline smoke run. Even if numerical results are high, they should not be used to claim generalization to Pune roads, mobile-camera input, lighting conditions, or municipal workflows. A four-class model requires compatible licensed examples and consistent annotations for every class. NLP and semantic duplicate components similarly require local assets and independent labeled evaluations.

The service design protects user intent by keeping the citizen-selected category authoritative while returning AI suggestions separately. This distinction reduces the risk that an image model silently changes the meaning of a complaint. Duplicate linking can consolidate reports, but false links could hide separate issues; human review and an audited correction path are needed before operational use.

## 10. Limitations

- One-class pothole dataset only; no validated four-class model.
- Source groups and capture provenance are not supplied; exact/perceptual checks cannot prove group separation.
- Smoke evaluation already accessed the source test split; subsequent results are exploratory.
- Dataset size and domain diversity are limited; local geographic and seasonal representativeness are unknown.
- TFLite samples have no ground-truth labels and do not support accuracy claims.
- XLM-RoBERTa local fine-tuned model and suitable labeled corpus are absent.
- Real multilingual embedding inference and duplicate-pair evaluation are unavailable.
- Optional model inference is not evidence of end-to-end application latency or production readiness.
- Civic Health Index weights are project-defined and have not been validated against external outcomes.
- No evidence establishes deployment in municipal operations or official status of dashboard data.

## 11. Ethical considerations and privacy

Complaint photos and coordinates may expose people, homes, vehicles, or sensitive locations. A deployment should minimize collection, restrict access to identifying details, define retention periods, secure uploads, and avoid publishing original evidence without appropriate review and consent. Dataset redistribution must preserve license attribution and privacy limitations. Model outputs should be labeled as advisory; low-confidence or out-of-domain results should not cause automatic rejection or reprioritization. Synthetic demo records must remain marked internally and must not be presented as actual citizen or municipal work.

## 12. Future work

1. Acquire a fresh, provenance-documented pothole evaluation cohort, with capture groups held out.
2. Source and license compatible street-level garbage, waterlogging, and streetlight-fault datasets; annotate only through a documented human workflow.
3. Evaluate per-class performance across geography, lighting, weather, device, and relevant demographic/privacy conditions.
4. Obtain labeled multilingual civic narratives and duplicate pairs, split by time/source, and calibrate thresholds on development data before a final holdout.
5. Test the full FastAPI complaint flow using a real custom checkpoint while verifying that model outages do not block reports.
6. Conduct accessibility, security, privacy, and municipal stakeholder evaluation.
7. Validate the Civic Health Index against independently chosen service-quality outcomes before interpreting score differences as governance quality.

## 13. Conclusion

This work establishes an auditable starting point for AI-assisted civic complaint handling rather than a completed four-class AI system. The downloaded Roboflow export supports pothole-only training and passed structural validation. A local YOLOv8n training attempt uses a generic pretrained initialization, with CPU constraints and limited test-set independence explicitly documented. Existing TFLite inference is functional on a small unlabeled smoke set, while NLP and real semantic duplicate evaluation remain incomplete. The platform's citizen report and administrative workflows provide the surrounding application context, but local software tests and synthetic records do not establish municipal deployment or public-service impact. A new independent, provenance-controlled test set and additional licensed class data are required before making predictive-performance claims.

## References

See [`REFERENCES.md`](REFERENCES.md) for complete bibliographic details and source links.
