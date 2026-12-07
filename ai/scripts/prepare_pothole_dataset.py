#!/usr/bin/env python3
"""Make a normalized, non-destructive working copy of a Roboflow YOLO export."""

import argparse
import shutil
import tempfile
from pathlib import Path

import yaml


SPLIT_SOURCE = {"train": "train", "val": "valid", "test": "test"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="ai/datasets/civic_issues_v1.v1i.yolov8")
    parser.add_argument("--output", default="ai/datasets/civic_yolo_pothole")
    args = parser.parse_args()
    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    source_yaml = source / "data.yaml"
    if not source_yaml.is_file():
        raise SystemExit(f"Roboflow dataset YAML not found: {source_yaml}")
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing working dataset: {output}")

    metadata = yaml.safe_load(source_yaml.read_text())
    names = metadata.get("names", [])
    names = list(names.values()) if isinstance(names, dict) else list(names)
    if names != ["pothole"] or metadata.get("nc", len(names)) != 1:
        raise SystemExit(f"Expected a pothole-only export; found nc={metadata.get('nc')} names={names}")

    for split, source_split in SPLIT_SOURCE.items():
        image_dir = source / source_split / "images"
        label_dir = source / source_split / "labels"
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise SystemExit(f"Missing {source_split} images/labels under {source}")

    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".civic_yolo_pothole-", dir=output.parent))
    try:
        for split, source_split in SPLIT_SOURCE.items():
            shutil.copytree(source / source_split / "images", staging / "images" / split)
            shutil.copytree(source / source_split / "labels", staging / "labels" / split)

        config = {
            "path": str(output),
            "train": "images/train",
            "val": "images/val",
            "test": "images/test",
            "names": {0: "pothole"},
        }
        (staging / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
        for filename in ("README.dataset.txt", "README.roboflow.txt"):
            original = source / filename
            if original.is_file():
                shutil.copy2(original, staging / filename)
        (staging / "SOURCE_AND_LIMITATIONS.md").write_text(
            "# Pothole training copy\n\n"
            "This normalized copy was made from the local Roboflow civic_issues_v1 version 1 export. "
            "The untouched export remains in its original directory. The export supplies only class 0, "
            "pothole. Its train/validation/test membership is preserved. The export does not provide "
            "capture-sequence or source-group metadata; this copy deliberately does not invent it. "
            "The validator must therefore use exact-image and perceptual near-duplicate checks, and "
            "any resulting evaluation must disclose that source-group leakage could not be ruled out.\n"
        )
        staging.rename(output)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    print(f"Created non-destructive pothole dataset copy: {output}")
    print("Original downloaded dataset was not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
