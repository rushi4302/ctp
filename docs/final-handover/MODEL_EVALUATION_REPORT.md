# Model evaluation report

## YOLOv8

The one-class pothole model's recorded source-test results are in [YOLO_TRAINING_REPORT.md](YOLO_TRAINING_REPORT.md) and `ai/reports/pothole_training_metrics.json`. The test split contains 67 images and 209 boxes. It had already been evaluated in an earlier smoke run; no independent, untouched test cohort is available. Reported precision, recall and mAP values are exploratory split metrics, not overall real-world accuracy. Capture-group leakage cannot be ruled out.

The existing service inference smoke record is `ai/reports/pothole_service_inference_smoke.json`. It exercises actual checkpoint inference through `AIService`, not the live HTTP complaint endpoint. The smoke record includes a false positive on a blank white image.

## Other models

- TFLite: functional inference smoke on six images; labels lack independent ground truth, so no accuracy, precision, recall or F1 claim is supported. See `docs/black-book-ai/AI_MODEL_EVALUATION_REPORT.md`.
- XLM-RoBERTa: no verified fine-tuned local model and no independent classification evaluation available.
- Semantic duplicate matching: tests use controlled/stub encoders to exercise policy and fallback; they do not measure real embedding model precision, recall, F1, or false-link rate.

## Reproducibility evidence

Training configuration: `ai/reports/pothole_training_config.yaml`. Per-epoch metrics: `ai/reports/pothole_training_results.csv`. Aggregate metrics: `ai/reports/pothole_training_metrics.json`. Dataset checks: `ai/reports/pothole_dataset_validation.md`. These records describe existing measurements; this document does not rerun them.
