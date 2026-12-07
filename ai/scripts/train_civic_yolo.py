#!/usr/bin/env python3
"""Train and independently evaluate YOLOv8n on a reviewed local dataset."""

import argparse
import json
import os
import platform
import statistics
import time
from pathlib import Path

from validate_civic_yolo_dataset import main as validate_main


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="ai/config/civic_yolo.yaml")
    parser.add_argument("--weights", default="ai/yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="")
    parser.add_argument(
        "--allow-unverified-groups",
        action="store_true",
        help="Allow training after image-level checks when source-group metadata is unavailable.",
    )
    parser.add_argument("--allow-subset", action="store_true", help="Allow a contiguous class subset.")
    parser.add_argument("--runs-dir", default=os.environ.get("AI_RUNS_DIR", "/tmp/ctp-yolo-runs"))
    args = parser.parse_args()

    # Reuse the leakage and annotation preflight before training starts.
    import sys
    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], args.data]
        if args.allow_unverified_groups:
            sys.argv.append("--allow-unverified-groups")
        if args.allow_subset:
            sys.argv.append("--allow-subset")
        validate_main()
    finally:
        sys.argv = original_argv

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Install backend/requirements-ai-optional.txt before training YOLO.") from exc

    data_path = Path(args.data).resolve()
    output_root = Path(args.runs_dir).expanduser().resolve()
    initial_weights = Path(args.weights).expanduser().resolve()
    if not initial_weights.is_file():
        raise SystemExit(f"Pretrained initialization weights do not exist locally: {initial_weights}")
    model = YOLO(str(initial_weights))
    train_args = {
        "data": str(data_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "project": str(output_root),
        "name": "civic-yolov8n",
        "exist_ok": False,
        "plots": True,
        "save": True,
        "seed": 42,
        "deterministic": True,
        "workers": 2,
    }
    if args.device:
        train_args["device"] = args.device
    train_started = time.perf_counter()
    model.train(**train_args)
    training_duration_sec = time.perf_counter() - train_started

    best_weights = output_root / "civic-yolov8n" / "weights" / "best.pt"
    if not best_weights.is_file():
        raise SystemExit(f"Training did not produce expected weights: {best_weights}")
    trained = YOLO(str(best_weights))
    evaluation_started = time.perf_counter()
    metrics = trained.val(
        data=str(data_path),
        split="test",
        plots=True,
        project=str(output_root),
        name="civic-yolov8n-test",
        exist_ok=True,
    )
    evaluation_duration_sec = time.perf_counter() - evaluation_started
    box = metrics.box
    class_names = metrics.names
    per_class = {}
    for index, class_id in enumerate(getattr(box, "ap_class_index", [])):
        per_class[class_names[int(class_id)]] = {
            "precision": float(box.p[index]),
            "recall": float(box.r[index]),
            "map50": float(box.ap50[index]),
            "map50_95": float(box.ap[index]),
        }

    # Measure per-image model prediction latency on a test image after warm-up.
    import yaml
    data_config = yaml.safe_load(data_path.read_text())
    dataset_root = Path(data_config.get("path", data_path.parent))
    if not dataset_root.is_absolute():
        dataset_root = (data_path.parent / dataset_root).resolve()
    test_images = Path(data_config["test"])
    if not test_images.is_absolute():
        test_images = dataset_root / test_images
    test_image_paths = sorted(
        path for path in test_images.rglob("*") if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    )
    if not test_image_paths:
        raise SystemExit(f"No test images found under {test_images}")
    latency_samples_ms = []
    for _ in range(5):
        trained.predict(str(test_image_paths[0]), verbose=False)
    for _ in range(30):
        started = time.perf_counter()
        trained.predict(str(test_image_paths[0]), verbose=False)
        latency_samples_ms.append((time.perf_counter() - started) * 1000)

    prediction_dir = output_root / "civic-yolov8n" / "test_predictions"
    prediction_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    for image_path in test_image_paths:
        result = trained.predict(str(image_path), verbose=False)[0]
        label_path = (Path(str(image_path).replace("/images/", "/labels/")).with_suffix(".txt"))
        image = result.orig_img
        height, width = image.shape[:2]
        truth = []
        for line in label_path.read_text().splitlines():
            parts = line.split()
            if not parts:
                continue
            _, cx, cy, bw, bh = map(float, parts)
            truth.append([
                (cx - bw / 2) * width,
                (cy - bh / 2) * height,
                (cx + bw / 2) * width,
                (cy + bh / 2) * height,
            ])
        predictions = result.boxes.xyxy.cpu().tolist() if result.boxes is not None else []
        matched_truth = set()
        fp = 0
        for predicted in predictions:
            best_iou, best_index = 0.0, None
            for index, expected in enumerate(truth):
                if index in matched_truth:
                    continue
                x1, y1 = max(predicted[0], expected[0]), max(predicted[1], expected[1])
                x2, y2 = min(predicted[2], expected[2]), min(predicted[3], expected[3])
                intersection = max(0, x2 - x1) * max(0, y2 - y1)
                p_area = max(0, predicted[2] - predicted[0]) * max(0, predicted[3] - predicted[1])
                t_area = max(0, expected[2] - expected[0]) * max(0, expected[3] - expected[1])
                union = p_area + t_area - intersection
                iou = intersection / union if union > 0 else 0
                if iou > best_iou:
                    best_iou, best_index = iou, index
            if best_iou >= 0.5 and best_index is not None:
                matched_truth.add(best_index)
            else:
                fp += 1
        fn = len(truth) - len(matched_truth)
        if fp or fn:
            plotted = result.plot()
            from PIL import Image
            Image.fromarray(plotted[:, :, ::-1]).save(prediction_dir / image_path.name)
            errors.append({"image": image_path.name, "false_positives": fp, "missed_ground_truth_boxes": fn})
    results = {
        "weights": str(best_weights),
        "dataset_yaml": str(data_path),
        "test_precision": float(box.mp),
        "test_recall": float(box.mr),
        "test_map50": float(box.map50),
        "test_map50_95": float(box.map),
        "per_class": per_class,
        "test_speed_ms_per_image": dict(metrics.speed),
        "single_image_predict_latency_ms": {
            "warmup_runs": 5,
            "measured_runs": len(latency_samples_ms),
            "median": statistics.median(latency_samples_ms),
            "p95": sorted(latency_samples_ms)[int(0.95 * (len(latency_samples_ms) - 1))],
        },
        "training_duration_sec": training_duration_sec,
        "test_evaluation_duration_sec": evaluation_duration_sec,
        "runtime_environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "torch": __import__("torch").__version__,
            "ultralytics": __import__("ultralytics").__version__,
        },
        "confusion_matrix": str(Path(metrics.save_dir) / "confusion_matrix.png"),
        "test_error_examples": errors[:20],
        "training": {
            "epochs_requested": args.epochs,
            "image_size": args.imgsz,
            "batch_size": args.batch,
            "device": args.device or "auto",
            "seed": 42,
            "deterministic": True,
        },
        "note": (
            "Metrics are computed on the source test split. An earlier one-epoch smoke run also evaluated this split, "
            "so these results are exploratory and are not an untouched independent estimate. Source-group leakage "
            "cannot be excluded because the dataset supplies no capture/source identifiers."
        ),
    }
    results_path = best_weights.parent.parent / "test_metrics.json"
    results_path.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
