#!/usr/bin/env python3
"""Fine-tune and evaluate XLM-R on the fixed synthetic civic dataset."""

import argparse
import csv
import hashlib
import json
import math
import os
import random
import shutil
import statistics
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer

LABELS = [
    "Pothole", "Garbage", "Streetlight", "Drainage / Sewage",
    "Flooding / Waterlogging", "Road damage", "Other civic issues",
]
SEED = 42017


class ComplaintDataset(Dataset):
    def __init__(self, rows, tokenizer, max_length):
        self.rows = rows
        self.encodings = tokenizer(
            [r["text"] for r in rows], truncation=True, max_length=max_length,
            padding="max_length", return_tensors="pt",
        )
        self.label_to_id = {label: i for i, label in enumerate(LABELS)}

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        item = {k: v[index] for k, v in self.encodings.items()}
        item["labels"] = torch.tensor(self.label_to_id[self.rows[index]["label"]], dtype=torch.long)
        return item


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def metrics(gold, pred):
    n = len(gold)
    matrix = [[0 for _ in LABELS] for _ in LABELS]
    for actual, guessed in zip(gold, pred):
        matrix[actual][guessed] += 1
    per_class = {}
    supports = []
    for i, label in enumerate(LABELS):
        tp = matrix[i][i]
        fp = sum(matrix[row][i] for row in range(len(LABELS)) if row != i)
        fn = sum(matrix[i][col] for col in range(len(LABELS)) if col != i)
        support = sum(matrix[i])
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
        supports.append(support)
    macro = {k: sum(v[k] for v in per_class.values()) / len(LABELS) for k in ("precision", "recall", "f1")}
    weighted_f1 = sum(per_class[l]["f1"] * per_class[l]["support"] for l in LABELS) / max(1, n)
    return {
        "accuracy": sum(matrix[i][i] for i in range(len(LABELS))) / max(1, n),
        "macro_precision": macro["precision"], "macro_recall": macro["recall"],
        "macro_f1": macro["f1"], "weighted_f1": weighted_f1,
        "per_class": per_class, "confusion_matrix": {"labels": LABELS, "counts": matrix},
    }


def predict_ids(model, loader, device):
    model.eval()
    preds, gold, losses = [], [], []
    with torch.inference_mode():
        for batch in loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            output = model(**batch)
            losses.append(float(output.loss.detach().cpu()))
            preds.extend(output.logits.argmax(dim=-1).detach().cpu().tolist())
            gold.extend(batch["labels"].detach().cpu().tolist())
    return gold, preds, float(np.mean(losses)) if losses else None


def file_hashes(directory):
    out = {}
    for path in sorted(Path(directory).rglob("*")):
        if path.is_file():
            out[str(path.relative_to(directory))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="ai/nlp/dataset/civic_complaints_synthetic_v1.csv")
    parser.add_argument("--base-model", default="ai/models/xlm-roberta-base")
    parser.add_argument("--output", default="ai/models/civic_nlp_xlm_roberta_v1")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--gradient-accumulation", type=int, default=4)
    parser.add_argument("--max-length", type=int, default=112)
    parser.add_argument("--learning-rate", type=float, default=1.5e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--patience", type=int, default=2)
    parser.add_argument("--freeze-layers", type=int, default=8,
                        help="Freeze embedding and lower encoder layers to fit local memory; 0 unfreezes the full encoder.")
    parser.add_argument("--device", choices=["auto", "mps", "cpu"], default="auto")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    dataset_path, base_path, output_path = map(lambda p: Path(p).expanduser().resolve(), (args.dataset, args.base_model, args.output))
    if output_path.exists():
        raise SystemExit(f"Refusing to overwrite existing model output: {output_path}")
    if not dataset_path.is_file() or not (base_path / "model.safetensors").is_file():
        raise SystemExit("Dataset or local pretrained XLM-R weights are missing; this script does not download them.")
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(args.seed)
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    device = "mps" if args.device == "auto" and torch.backends.mps.is_available() else ("cpu" if args.device == "auto" else args.device)
    if device == "mps" and not torch.backends.mps.is_available():
        raise SystemExit("MPS was requested but is unavailable in this PyTorch runtime.")

    rows = load_rows(dataset_path)
    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "validation"]
    test_rows = [r for r in rows if r["split"] == "test"]
    if any(r["is_synthetic"] != "true" for r in rows):
        raise SystemExit("This training script accepts only rows explicitly marked synthetic.")
    if not (train_rows and val_rows and test_rows):
        raise SystemExit("Train/validation/test split is incomplete.")
    if set(r["group_id"] for r in train_rows) & set(r["group_id"] for r in val_rows + test_rows):
        raise SystemExit("Template group leakage detected across splits.")

    tokenizer = AutoTokenizer.from_pretrained(str(base_path), local_files_only=True, use_fast=True)
    id2label = {i: label for i, label in enumerate(LABELS)}
    label2id = {label: i for i, label in id2label.items()}
    model = AutoModelForSequenceClassification.from_pretrained(
        str(base_path), local_files_only=True, num_labels=len(LABELS),
        id2label=id2label, label2id=label2id, attn_implementation="eager",
    )
    encoder_layers = model.base_model.encoder.layer
    if args.freeze_layers < 0 or args.freeze_layers >= len(encoder_layers):
        raise SystemExit(f"--freeze-layers must be between 0 and {len(encoder_layers) - 1}")
    for parameter in model.parameters():
        parameter.requires_grad = True
    for parameter in model.base_model.embeddings.parameters():
        parameter.requires_grad = False
    for layer in encoder_layers[:args.freeze_layers]:
        for parameter in layer.parameters():
            parameter.requires_grad = False
    model.config.use_cache = False
    # With a frozen lower encoder the first trainable layer receives a tensor
    # without grad history, so per-layer checkpointing can suppress its weight
    # gradients. The active four-layer block is small enough to train without it.
    if args.freeze_layers == 0:
        model.gradient_checkpointing_enable()
    model.to(device)
    train_ds = ComplaintDataset(train_rows, tokenizer, args.max_length)
    val_ds = ComplaintDataset(val_rows, tokenizer, args.max_length)
    test_ds = ComplaintDataset(test_rows, tokenizer, args.max_length)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=max(args.batch_size, 4), shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=max(args.batch_size, 4), shuffle=False)
    optimizer = torch.optim.AdamW(
        (parameter for parameter in model.parameters() if parameter.requires_grad),
        lr=args.learning_rate, weight_decay=args.weight_decay,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    training_rows, best_f1, stale_epochs, best_epoch = [], -1.0, 0, 0
    started = time.perf_counter()
    optimizer.zero_grad(set_to_none=True)
    for epoch in range(1, args.epochs + 1):
        model.train(); loss_sum = 0.0; count = 0; epoch_start = time.perf_counter()
        for batch_index, batch in enumerate(train_loader, start=1):
            batch = {k: v.to(device) for k, v in batch.items()}
            output = model(**batch)
            loss = output.loss / args.gradient_accumulation
            loss.backward()
            loss_sum += float(output.loss.detach().cpu()); count += 1
            if batch_index % args.gradient_accumulation == 0 or batch_index == len(train_loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step(); optimizer.zero_grad(set_to_none=True)
        val_gold, val_pred, val_loss = predict_ids(model, val_loader, device)
        val_metrics = metrics(val_gold, val_pred)
        row = {"epoch": epoch, "train_loss": loss_sum / max(1, count), "validation_loss": val_loss,
               "validation_macro_f1": val_metrics["macro_f1"], "epoch_seconds": time.perf_counter() - epoch_start}
        training_rows.append(row)
        print(json.dumps(row), flush=True)
        if val_metrics["macro_f1"] > best_f1:
            best_f1 = val_metrics["macro_f1"]; best_epoch = epoch; stale_epochs = 0
            model.save_pretrained(output_path, safe_serialization=True)
            tokenizer.save_pretrained(output_path)
            (output_path / "labels.json").write_text(json.dumps({"labels": LABELS, "id2label": id2label}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (output_path / "training_config.json").write_text(json.dumps({
                "base_model": str(base_path), "dataset": str(dataset_path), "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
                "seed": args.seed, "device": device, "epochs_requested": args.epochs,
                "batch_size": args.batch_size, "gradient_accumulation": args.gradient_accumulation,
                "effective_batch_size": args.batch_size * args.gradient_accumulation,
                "max_length": args.max_length, "learning_rate": args.learning_rate,
                "weight_decay": args.weight_decay, "optimizer": "AdamW", "early_stopping_patience": args.patience,
                "frozen_encoder_layers": args.freeze_layers,
                "selection_metric": "validation macro-F1", "best_epoch": best_epoch,
                "dataset_is_synthetic": True,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        else:
            stale_epochs += 1
            if stale_epochs >= args.patience:
                break

    # Load the validation-selected checkpoint and touch the synthetic test split once.
    del model, optimizer
    if device == "mps":
        torch.mps.empty_cache()
    model = AutoModelForSequenceClassification.from_pretrained(str(output_path), local_files_only=True).to(device)
    test_gold, test_pred, test_loss = predict_ids(model, test_loader, device)
    test_metrics = metrics(test_gold, test_pred)
    test_metrics.update({"evaluation_type": "held-out synthetic test; not a real-world accuracy estimate", "test_loss": test_loss})
    # Warm per-example inference timing is a local smoke measurement, not API latency.
    probe = test_ds[0]
    probe = {k: v.unsqueeze(0).to(device) for k, v in probe.items() if k != "labels"}
    for _ in range(3):
        with torch.inference_mode(): model(**probe)
    latencies = []
    for _ in range(25):
        t0 = time.perf_counter()
        with torch.inference_mode(): model(**probe)
        if device == "mps": torch.mps.synchronize()
        latencies.append((time.perf_counter() - t0) * 1000)
    model.save_pretrained(output_path, safe_serialization=True)
    (output_path / "training_history.json").write_text(json.dumps(training_rows, indent=2) + "\n")
    (output_path / "test_metrics.json").write_text(json.dumps(test_metrics, ensure_ascii=False, indent=2) + "\n")
    (output_path / "runtime_measurements.json").write_text(json.dumps({
        "training_duration_seconds": time.perf_counter() - started,
        "warm_single_text_inference_ms_median": statistics.median(latencies),
        "warm_single_text_inference_ms_p95": sorted(latencies)[int(0.95 * (len(latencies) - 1))],
        "warmups": 3, "measured_calls": len(latencies), "device": device,
        "note": "Local tokenization/model call timing only; not FastAPI or network latency.",
    }, indent=2) + "\n")
    hashes = file_hashes(output_path)
    report = {
        "model": "XLM-RoBERTa base fine-tuned with a seven-class civic head",
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "dataset_examples": len(rows), "train_examples": len(train_rows), "validation_examples": len(val_rows), "test_examples": len(test_rows),
        "best_epoch": best_epoch, "training_history": training_rows,
        "held_out_synthetic_test": test_metrics,
        "runtime": json.loads((output_path / "runtime_measurements.json").read_text()),
        "model_file_bytes": sum(p.stat().st_size for p in output_path.rglob("*") if p.is_file()),
        "checkpoint_sha256": hashes,
        "limitations": ["All complaint examples are synthetic.", "Metrics do not estimate real citizen complaint performance.", "Template-group split avoids same-frame crossing but lexical/context values are synthetic and can still share across partitions.", "Raw softmax scores are not calibrated probabilities."],
    }
    report_path = Path("ai/reports/civic_nlp_synthetic_v1_evaluation.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output_path), "best_epoch": best_epoch, "test": test_metrics, "runtime": report["runtime"], "report": str(report_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
