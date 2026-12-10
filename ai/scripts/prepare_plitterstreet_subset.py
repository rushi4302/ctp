#!/usr/bin/env python3
"""Build a small, group-separated pothole + street-litter YOLO experiment.

The 13.7 GB source image archive is accessed with HTTP byte ranges; only the
selected images are written to the requested output directory. The dataset is
experimental and must not be treated as a production-ready civic detector.
"""

import argparse
import hashlib
import json
import random
import shutil
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

from remotezip import RemoteZip

ANNOTATION_URL = "https://zenodo.org/records/8288500/files/annotations.zip?download=1"
IMAGE_URL = "https://zenodo.org/records/8288500/files/images.zip?download=1"
ANNOTATION_MD5 = "2484e076b1e9d66036b0a15e9928692f"
TARGET_LABELS = {"litter", "pile", "plastic bag", "bottle", "cup", "rope", "sachet", "straw"}
EXCLUDED_LABELS = {"face mask", "trash bin"}
# Manually reviewed adjacent frames with dHash distance 4 from the same
# capture group; exclude the second frame from this reproducible subset.
REVIEWED_NEAR_DUPLICATE_EXCLUSIONS = {5977, 6092}


def fetch_annotations(path: Path) -> None:
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(ANNOTATION_URL, path)


def validate_annotation_archive(path: Path) -> None:
    digest = hashlib.md5(path.read_bytes()).hexdigest()
    if digest != ANNOTATION_MD5:
        raise SystemExit(f"Annotation archive checksum mismatch: {digest}")


def round_robin_by_group(records, group_for, limit, rng):
    by_group = defaultdict(list)
    for record in records:
        by_group[group_for(record)].append(record)
    groups = list(by_group)
    rng.shuffle(groups)
    for values in by_group.values():
        rng.shuffle(values)
    chosen = []
    while len(chosen) < limit:
        made_progress = False
        for group in groups:
            if by_group[group] and len(chosen) < limit:
                chosen.append(by_group[group].pop())
                made_progress = True
        if not made_progress:
            break
    return chosen


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--annotations", type=Path, default=Path("/tmp/ctp-plitterstreet-annotations.zip"))
    parser.add_argument("--images-zip-url", default=IMAGE_URL)
    parser.add_argument("--pothole-dataset", type=Path, default=Path("ai/datasets/civic_yolo_pothole"))
    parser.add_argument("--output", type=Path, default=Path("/tmp/ctp-civic-multiclass"))
    parser.add_argument("--train-litter", type=int, default=210)
    parser.add_argument("--val-litter", type=int, default=50)
    parser.add_argument("--test-litter", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    annotations_path = args.annotations.expanduser().resolve()
    fetch_annotations(annotations_path)
    validate_annotation_archive(annotations_path)
    with zipfile.ZipFile(annotations_path) as archive:
        source = json.loads(archive.read("annotations/10_class_splits/annotations_all.json"))

    names_by_id = {int(item["id"]): item["name"].strip().lower() for item in source["categories"]}
    if not TARGET_LABELS.issubset(set(names_by_id.values())):
        raise SystemExit(f"Expected street-litter labels are missing: {names_by_id}")
    target_ids = {class_id for class_id, name in names_by_id.items() if name in TARGET_LABELS}
    excluded_ids = {class_id for class_id, name in names_by_id.items() if name in EXCLUDED_LABELS}

    annotations_by_image = defaultdict(list)
    for annotation in source["annotations"]:
        annotations_by_image[int(annotation["image_id"])].append(annotation)
    images_by_group = defaultdict(list)
    image_by_id = {}
    for image in source["images"]:
        image_by_id[int(image["id"])] = image
        group = str(PurePosixPath(image["path"]).parent)
        images_by_group[group].append(image)

    # Rebuild the splits from source-folder groups. The published split files
    # share capture folders and are therefore not used as independent splits.
    groups = sorted(images_by_group)
    random.Random(args.seed).shuffle(groups)
    train_end = round(len(groups) * 0.60)
    val_end = round(len(groups) * 0.80)
    group_split = {
        **{group: "train" for group in groups[:train_end]},
        **{group: "val" for group in groups[train_end:val_end]},
        **{group: "test" for group in groups[val_end:]},
    }

    split_records = defaultdict(lambda: {"positive": [], "negative": []})
    for image in source["images"]:
        if int(image["id"]) in REVIEWED_NEAR_DUPLICATE_EXCLUSIONS:
            continue
        group = str(PurePosixPath(image["path"]).parent)
        image_annotations = annotations_by_image[int(image["id"])]
        if any(item["category_id"] in excluded_ids for item in image_annotations):
            continue
        if any(item["category_id"] in target_ids for item in image_annotations):
            split_records[group_split[group]]["positive"].append(image)
        elif not image_annotations:
            # COCO records with no boxes are the source's explicit background
            # examples; records with excluded labels are not used as negatives.
            split_records[group_split[group]]["negative"].append(image)

    rng = random.Random(args.seed)
    positive_limits = {"train": args.train_litter, "val": args.val_litter, "test": args.test_litter}
    # The reviewed train subset excludes two near-identical background frames.
    # These are measured sample sizes, not minimums for a future larger run.
    negative_limits = {"train": 78, "val": 20, "test": 40}
    selected = {}
    for split in ("train", "val", "test"):
        positives = round_robin_by_group(
            split_records[split]["positive"],
            lambda item: str(PurePosixPath(item["path"]).parent),
            positive_limits[split],
            rng,
        )
        negatives = round_robin_by_group(
            split_records[split]["negative"],
            lambda item: str(PurePosixPath(item["path"]).parent),
            negative_limits[split],
            rng,
        )
        if len(positives) != positive_limits[split]:
            raise SystemExit(f"Only {len(positives)} positive {split} images available; wanted {positive_limits[split]}")
        selected[split] = positives + negatives
        rng.shuffle(selected[split])

    output = args.output.expanduser().resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Refusing to overwrite non-empty output directory: {output}")
    for split in ("train", "val", "test"):
        (output / "images" / split).mkdir(parents=True, exist_ok=True)
        (output / "labels" / split).mkdir(parents=True, exist_ok=True)

    image_members = {}
    with RemoteZip(args.images_zip_url) as remote_archive:
        for info in remote_archive.infolist():
            image_members[Path(info.filename).name] = info.filename
        for split in ("train", "val", "test"):
            for image in selected[split]:
                original_name = image["file_name"]
                member = image_members.get(original_name)
                if member is None:
                    raise SystemExit(f"Image not present in source archive: {original_name}")
                suffix = Path(original_name).suffix.lower()
                unique_name = hashlib.sha256(f"{image['path']}|{image['id']}".encode()).hexdigest()[:12] + suffix
                image_path = output / "images" / split / unique_name
                with remote_archive.open(member) as source_file, image_path.open("wb") as target_file:
                    shutil.copyfileobj(source_file, target_file)

                labels = []
                for annotation in annotations_by_image[int(image["id"])]:
                    category_id = int(annotation["category_id"])
                    if category_id not in target_ids:
                        continue
                    x, y, width, height = map(float, annotation["bbox"])
                    image_width, image_height = float(image["width"]), float(image["height"])
                    center_x = (x + width / 2) / image_width
                    center_y = (y + height / 2) / image_height
                    norm_width = width / image_width
                    norm_height = height / image_height
                    # Keep boxes on image edges inside YOLO's normalized bounds
                    # after decimal serialization; the source COCO boxes were
                    # checked to be within the decoded image dimensions.
                    epsilon = 1e-7
                    center_x = max(norm_width / 2 + epsilon, min(center_x, 1 - norm_width / 2 - epsilon))
                    center_y = max(norm_height / 2 + epsilon, min(center_y, 1 - norm_height / 2 - epsilon))
                    labels.append(f"1 {center_x:.10f} {center_y:.10f} {norm_width:.10f} {norm_height:.10f}")
                (output / "labels" / split / f"{image_path.stem}.txt").write_text("\n".join(labels) + ("\n" if labels else ""))

    # Add the preserved one-class pothole export without editing its source.
    pothole_root = args.pothole_dataset.expanduser().resolve()
    for split in ("train", "val", "test"):
        source_images = pothole_root / "images" / split
        source_labels = pothole_root / "labels" / split
        for source_image in sorted(path for path in source_images.iterdir() if path.is_file()):
            destination = output / "images" / split / f"pothole__{source_image.name}"
            shutil.copy2(source_image, destination)
            source_label = source_labels / f"{source_image.stem}.txt"
            destination_label = output / "labels" / split / f"{destination.stem}.txt"
            lines = source_label.read_text().splitlines()
            for line in lines:
                fields = line.split()
                if len(fields) != 5 or fields[0] != "0":
                    raise SystemExit(f"Unexpected pothole label in {source_label}")
            destination_label.write_text("\n".join(lines) + ("\n" if lines else ""))

    (output / "data.yaml").write_text(
        "path: " + json.dumps(str(output)) + "\n"
        "train: images/train\nval: images/val\ntest: images/test\n"
        "names:\n  0: pothole\n  1: garbage\n"
    )
    summary = {
        "source": "pLitterStreet, Zenodo record 8288500, CC BY 4.0",
        "source_images_in_archive": len(source["images"]),
        "source_annotations": len(source["annotations"]),
        "source_categories": names_by_id,
        "included_litter_categories": sorted(TARGET_LABELS),
        "excluded_categories": sorted(EXCLUDED_LABELS),
        "excluded_near_duplicate_source_image_ids": sorted(REVIEWED_NEAR_DUPLICATE_EXCLUSIONS),
        "class_mapping": {"pothole": 0, "litter_categories_to_garbage": 1},
        "split_method": "Seed 42; 60/20/20 split by parent folder group, then round-robin sampling within groups. Published split files were not used because their groups overlap.",
        "split_group_counts": {split: sum(value == split for value in group_split.values()) for split in ("train", "val", "test")},
        "plitterstreet_selected": {
            split: {
                "positive_images": sum(bool(annotations_by_image[int(image["id"])]) for image in selected[split]),
                "background_images": sum(not annotations_by_image[int(image["id"])] for image in selected[split]),
                "images_total": len(selected[split]),
                "boxes": sum(item["category_id"] in target_ids for image in selected[split] for item in annotations_by_image[int(image["id"])]),
            }
            for split in ("train", "val", "test")
        },
        "selected_source_images": {
            split: [
                {
                    "source_image_id": int(image["id"]),
                    "source_path": image["path"],
                    "source_file_name": image["file_name"],
                }
                for image in selected[split]
            ]
            for split in ("train", "val", "test")
        },
        "pothole_source": "Existing local civic_yolo_pothole split copied unchanged; source capture groups unavailable, test split previously viewed/evaluated.",
        "output": str(output),
    }
    (output / "dataset_manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    (output / "SOURCE_LICENSE.txt").write_text(
        "pLitterStreet images and annotations: CC BY 4.0. Source: https://doi.org/10.5281/zenodo.8288500\n"
        "Attribution: Sriram Reddy Mandhati et al., pLitterStreet - Street Level Plastic Litter Detection Dataset (2022).\n"
        "The local pothole source has its own attribution/license in its original dataset documentation.\n"
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
