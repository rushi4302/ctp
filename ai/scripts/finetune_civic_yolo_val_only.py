#!/usr/bin/env python3
"""Fine-tune the existing civic detector and evaluate on validation only.

This script intentionally never reads or scores the test split. Use it for
candidate selection only; do not treat validation metrics as final test
performance or overwrite a released checkpoint from this run.
"""

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path


def validate_dataset(data_path: Path) -> None:
    scripts_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(scripts_dir))
    from validate_civic_yolo_dataset import main as validate_main

    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], str(data_path), "--allow-subset", "--allow-unverified-groups"]
        validate_main()
    finally:
        sys.argv = original_argv


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--runs-dir", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--lr0", type=float, default=0.001)
    args = parser.parse_args()

    data_path = args.data.expanduser().resolve()
    weights = args.weights.expanduser().resolve()
    runs_dir = args.runs_dir.expanduser().resolve()
    if not data_path.is_file() or not weights.is_file():
        raise SystemExit("The dataset YAML and initialization checkpoint must exist.")
    if runs_dir.exists() and any(runs_dir.iterdir()):
        raise SystemExit(f"Refusing to reuse non-empty run directory: {runs_dir}")

    validate_dataset(data_path)
    from ultralytics import YOLO
    import yaml

    dataset = yaml.safe_load(data_path.read_text())
    model = YOLO(str(weights))
    train_config = {
        "initial_weights": str(weights),
        "data_yaml": str(data_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "workers": args.workers,
        "device": args.device,
        "seed": 42,
        "deterministic": True,
        "optimizer": "AdamW",
        "lr0": args.lr0,
        "selection": "Ultralytics best checkpoint selected using validation fitness only",
        "test_split_used": False,
    }
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / "training_config.json").write_text(json.dumps(train_config, indent=2) + "\n")

    started = time.perf_counter()
    model.train(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=args.workers,
        device=args.device,
        optimizer="AdamW",
        lr0=args.lr0,
        lrf=0.1,
        close_mosaic=5,
        patience=args.epochs,
        project=str(runs_dir),
        name="civic-yolov8n-finetune",
        exist_ok=False,
        seed=42,
        deterministic=True,
        plots=True,
        save=True,
        val=True,
    )
    training_seconds = time.perf_counter() - started

    best_weights = runs_dir / "civic-yolov8n-finetune" / "weights" / "best.pt"
    if not best_weights.is_file():
        raise SystemExit(f"Training did not create expected candidate: {best_weights}")

    # This is validation-only. Do not replace split="val" with "test" here.
    candidate = YOLO(str(best_weights))
    evaluation_started = time.perf_counter()
    metrics = candidate.val(
        data=str(data_path),
        split="val",
        plots=True,
        project=str(runs_dir),
        name="civic-yolov8n-finetune-val",
        exist_ok=True,
    )
    validation_seconds = time.perf_counter() - evaluation_started
    names = metrics.names
    per_class = {}
    for index, class_id in enumerate(metrics.box.ap_class_index):
        class_name = names[int(class_id)]
        precision = float(metrics.box.p[index])
        recall = float(metrics.box.r[index])
        per_class[class_name] = {
            "precision": precision,
            "recall": recall,
            "f1_from_precision_recall": (
                2 * precision * recall / (precision + recall)
                if precision + recall
                else 0.0
            ),
            "map50": float(metrics.box.ap50[index]),
            "map50_95": float(metrics.box.ap[index]),
        }

    data_root = Path(dataset.get("path", data_path.parent))
    if not data_root.is_absolute():
        data_root = (data_path.parent / data_root).resolve()
    val_images = Path(dataset["val"])
    if not val_images.is_absolute():
        val_images = data_root / val_images
    image_paths = sorted(
        path for path in val_images.rglob("*")
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    )
    if not image_paths:
        raise SystemExit(f"No validation images found under {val_images}")
    for _ in range(5):
        candidate.predict(str(image_paths[0]), verbose=False)
    latency = []
    for _ in range(30):
        call_started = time.perf_counter()
        candidate.predict(str(image_paths[0]), verbose=False)
        latency.append((time.perf_counter() - call_started) * 1000)

    results = {
        "checkpoint": str(best_weights),
        "evaluation_split": "validation",
        "test_split_used": False,
        "validation_precision": float(metrics.box.mp),
        "validation_recall": float(metrics.box.mr),
        "validation_f1_from_precision_recall": (
            2 * float(metrics.box.mp) * float(metrics.box.mr)
            / (float(metrics.box.mp) + float(metrics.box.mr))
            if float(metrics.box.mp) + float(metrics.box.mr)
            else 0.0
        ),
        "validation_map50": float(metrics.box.map50),
        "validation_map50_95": float(metrics.box.map),
        "per_class": per_class,
        "validation_speed_ms_per_image": dict(metrics.speed),
        "warm_single_image_latency_ms": {
            "warmup_runs": 5,
            "measured_runs": len(latency),
            "mean": statistics.mean(latency),
            "median": statistics.median(latency),
            "p95": sorted(latency)[int(0.95 * (len(latency) - 1))],
        },
        "training_duration_sec": training_seconds,
        "validation_duration_sec": validation_seconds,
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "torch": __import__("torch").__version__,
            "ultralytics": __import__("ultralytics").__version__,
        },
        "note": "Validation-only fine-tuning candidate. Metrics are for model selection, not final independent test performance. Existing checkpoint was not overwritten.",
    }
    (runs_dir / "validation_metrics.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
