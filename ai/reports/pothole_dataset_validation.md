# Pothole dataset validation

**Inspection date:** 2026-12-07
**Original export:** `ai/datasets/civic_issues_v1.v1i.yolov8/` (preserved; ignored by Git)
**Working copy:** `ai/datasets/civic_yolo_pothole/` (regenerable; ignored by Git)
**Source:** Roboflow Universe, civic_issues_v1, version 1. The export README and YAML identify CC BY 4.0 and the source URL: <https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae>.

## Verified contents

The downloaded export declares only one class, `pothole` (class ID 0). Inspection of every non-empty annotation confirmed that all boxes use class ID 0. The multi-class Roboflow project taxonomy is not represented by this export; this is not a four-class dataset.

| Split | Images | Label files | Pothole boxes | Empty labels |
|---|---:|---:|---:|---:|
| Train | 465 | 465 | 1,170 | 0 |
| Validation | 133 | 133 | 360 | 0 |
| Test | 67 | 67 | 209 | 0 |
| **Total** | **665** | **665** | **1,739** | **0** |

All images decoded successfully and are 640 x 640. All labels were parseable YOLO rows with five fields; class IDs were in range, values normalized to [0, 1], width and height positive, and each box remained inside the image. No orphan labels or images without a label file were found. Dataset paths in the original Roboflow YAML do not resolve from this export's checked-out directory; the working-copy generator writes an explicit local dataset root and canonical `images/{train,val,test}` paths.

## Split leakage checks and limitation

The original train/validation/test split was preserved. SHA-256 exact-image checks found no repeated image files. An all-pairs 64-bit difference hash search with Hamming distance <= 4 found no near-duplicate candidates, including across split boundaries. The reproducible validator repeats image decoding, exact-hash, perceptual-hash, image/label pairing and annotation-boundary checks.

No source, video, capture-sequence or camera-group metadata was present in the export. Filenames alone do not establish capture groups. Therefore, source-group leakage is **unverified**; the image-level checks do not rule out correlated shots from the same capture sequence. Training is permitted only via the explicit `--allow-unverified-groups` option and this limitation must accompany every result.

## Reproduction

```sh
python3 ai/scripts/prepare_pothole_dataset.py
python3 ai/scripts/validate_civic_yolo_dataset.py \
  ai/datasets/civic_yolo_pothole/data.yaml \
  --allow-subset --allow-unverified-groups \
  --report-out ai/datasets/civic_yolo_pothole/validation_report.json
```

The preparation script refuses to overwrite an existing working copy and never edits the downloaded source export. Its validation JSON is intentionally local with the ignored dataset; this Markdown report records the measured counts for the project documents.
