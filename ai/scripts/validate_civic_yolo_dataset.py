#!/usr/bin/env python3
"""Validate a YOLO dataset and report image-level split leakage checks."""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageOps
import yaml

EXPECTED = {0: "pothole", 1: "garbage", 2: "waterlogging", 3: "streetlight"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def difference_hash(path: Path) -> int:
    with Image.open(path) as image:
        pixels = list(ImageOps.grayscale(image).resize((9, 8)).getdata())
    value = 0
    for row in range(8):
        for column in range(8):
            value = (value << 1) | int(pixels[row * 9 + column] > pixels[row * 9 + column + 1])
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("data_yaml", nargs="?", default="ai/config/civic_yolo.yaml")
    parser.add_argument(
        "--allow-subset",
        action="store_true",
        help="Allow a contiguous subset of configured civic classes (for example pothole-only).",
    )
    parser.add_argument(
        "--allow-unverified-groups",
        action="store_true",
        help="Continue with exact/perceptual image checks when source-group metadata is unavailable.",
    )
    parser.add_argument(
        "--report-out",
        type=Path,
        help="Write machine-readable validation results to this JSON path.",
    )
    parser.add_argument("--near-duplicate-distance", type=int, default=4)
    args = parser.parse_args()
    config_path = Path(args.data_yaml).resolve()
    config = yaml.safe_load(config_path.read_text())
    names = config.get("names", {})
    names = {int(key): str(value).lower() for key, value in names.items()} if isinstance(names, dict) else dict(enumerate(map(str.lower, names)))
    if args.allow_subset:
        supported = {name: idx for idx, name in EXPECTED.items()}
        if not names or names != {idx: name for idx, name in enumerate(names.values())}:
            raise SystemExit(f"Class IDs must be contiguous starting at zero; found {names}")
        if any(name not in supported for name in names.values()):
            raise SystemExit(f"Unsupported class names: {names}")
    elif names != EXPECTED:
        raise SystemExit(f"Class IDs must be exactly {EXPECTED}; found {names}")
    class_names = names

    root = Path(config.get("path", "."))
    if not root.is_absolute():
        root = (config_path.parent / root).resolve()
    manifest_path = root / "groups.csv"
    groups_verified = manifest_path.is_file()
    if not groups_verified and not args.allow_unverified_groups:
        raise SystemExit(
            f"Missing {manifest_path}: provide relative_image, source_group, split columns "
            "to prove source groups do not cross splits, or pass --allow-unverified-groups "
            "to continue with image-level duplicate checks only."
        )

    image_to_group = {}
    group_to_split = {}
    if groups_verified:
        with manifest_path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                image = row["relative_image"].replace("\\", "/")
                group = row["source_group"].strip()
                split = row["split"].strip().lower()
                if split not in {"train", "val", "test"} or not group:
                    raise SystemExit(f"Invalid group manifest row: {row}")
                if group in group_to_split and group_to_split[group] != split:
                    raise SystemExit(f"Source group {group!r} leaks across splits")
                group_to_split[group] = split
                image_to_group[image] = (group, split)

    hashes = {}
    perceptual_hashes = []
    class_counts = defaultdict(Counter)
    split_images = Counter()
    split_empty_labels = Counter()
    total_images = 0
    for split in ("train", "val", "test"):
        image_value = config.get(split)
        if not image_value:
            raise SystemExit(f"Dataset config is missing {split!r}")
        image_dir = Path(image_value)
        image_dir = image_dir if image_dir.is_absolute() else root / image_dir
        image_dir = image_dir.resolve()
        image_relative_dir = image_dir.relative_to(root)
        if not image_relative_dir.parts or image_relative_dir.parts[0] != "images":
            raise SystemExit(f"Image split paths must live under {root / 'images'}")
        label_dir = root / "labels" / Path(*image_relative_dir.parts[1:])
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise SystemExit(f"Missing image/label directory for {split}: {image_dir}, {label_dir}")
        images = sorted(p for p in image_dir.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES)
        if not images:
            raise SystemExit(f"No images found in {image_dir}")
        total_images += len(images)
        split_images[split] = len(images)
        expected_labels = set()
        for image in images:
            relative = image.relative_to(root).as_posix()
            if groups_verified and image_to_group.get(relative, (None, None))[1] != split:
                raise SystemExit(f"Group manifest split mismatch or missing entry: {relative}")
            label = label_dir / image.relative_to(image_dir).with_suffix(".txt")
            expected_labels.add(label)
            if not label.is_file():
                raise SystemExit(f"Missing label file (use an empty file for a verified negative): {label}")
            try:
                digest = sha256(image)
                phash = difference_hash(image)
            except Exception as exc:
                raise SystemExit(f"Unreadable or corrupt image {image}: {exc}") from exc
            if digest in hashes:
                previous_split, previous_image = hashes[digest]
                raise SystemExit(
                    f"Duplicate image ({previous_split}/{previous_image} and {split}/{image})"
                )
            hashes[digest] = (split, image)
            for prior_hash, prior_split, prior_image in perceptual_hashes:
                distance = (phash ^ prior_hash).bit_count()
                if distance <= args.near_duplicate_distance:
                    raise SystemExit(
                        f"Near-identical images detected ({prior_split}/{prior_image} and {split}/{image}); "
                        f"64-bit difference-hash distance={distance}; review duplicates before training."
                    )
            perceptual_hashes.append((phash, split, image))
            lines = [line for line in label.read_text().splitlines() if line.strip()]
            if not lines:
                split_empty_labels[split] += 1
            for line_number, line in enumerate(lines, 1):
                parts = line.split()
                if len(parts) != 5:
                    raise SystemExit(f"Expected YOLO box fields at {label}:{line_number}")
                class_id = int(parts[0])
                if class_id not in class_names:
                    raise SystemExit(f"Unsupported class ID {class_id} at {label}:{line_number}")
                values = [float(value) for value in parts[1:]]
                if any(value < 0 or value > 1 for value in values) or values[2] <= 0 or values[3] <= 0:
                    raise SystemExit(f"Invalid normalized box at {label}:{line_number}")
                x, y, width, height = values
                if x - width / 2 < 0 or x + width / 2 > 1 or y - height / 2 < 0 or y + height / 2 > 1:
                    raise SystemExit(f"Box extends outside image at {label}:{line_number}")
                class_counts[split][class_id] += 1

        actual_labels = set(p for p in label_dir.rglob("*.txt"))
        orphan_labels = actual_labels - expected_labels
        if orphan_labels:
            raise SystemExit(f"Orphan label files in {split}: {sorted(orphan_labels)[:5]}")

    extra_manifest_images = set(image_to_group) - {
        p.relative_to(root).as_posix()
        for split in ("train", "val", "test")
        for p in (root / config[split]).rglob("*")
        if p.suffix.lower() in IMAGE_SUFFIXES
    }
    if groups_verified and extra_manifest_images:
        raise SystemExit(f"Manifest lists missing images, e.g. {sorted(extra_manifest_images)[:5]}")
    summary = {
        "dataset_root": str(root),
        "class_names": class_names,
        "total_images": total_images,
        "split_images": dict(split_images),
        "box_counts": {
            split: {class_names[idx]: class_counts[split][idx] for idx in class_names}
            for split in ("train", "val", "test")
        },
        "empty_label_files": {split: split_empty_labels[split] for split in ("train", "val", "test")},
        "corrupt_images": 0,
        "exact_duplicate_images": 0,
        "near_duplicate_pairs": 0,
        "source_groups_verified": groups_verified,
        "image_level_checks": ["image decoding", "exact SHA-256 duplication", f"64-bit dHash <= {args.near_duplicate_distance}"],
    }
    print(f"Validated {total_images} images; source groups {'verified' if groups_verified else 'UNVERIFIED'}.")
    for split in ("train", "val", "test"):
        counts = {class_names[idx]: class_counts[split][idx] for idx in class_names}
        print(f"{split}: {counts}")
        absent = [name for idx, name in class_names.items() if not class_counts[split][idx]]
        if absent:
            raise SystemExit(f"{split} split has no boxes for classes: {', '.join(absent)}")
    print(f"Empty label files: {dict(split_empty_labels)}")
    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(summary, indent=2) + "\n")
        print(f"Wrote report: {args.report_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
