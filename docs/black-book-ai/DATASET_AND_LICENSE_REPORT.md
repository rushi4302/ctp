# Dataset and license report

## Current downloaded data and validation (7 December 2026)

The user's newly downloaded [Roboflow civic_issues_v1 export](https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae) is now present at `ai/datasets/civic_issues_v1.v1i.yolov8/`; its bundled README states CC BY 4.0. The actual export is **pothole-only**, despite the broader project taxonomy. A non-destructive preparation script makes an ignored normalized copy at `ai/datasets/civic_yolo_pothole/`; the original export is preserved. The local validation report is `ai/reports/pothole_dataset_validation.md`.

| Split | Images | YOLO labels | Pothole boxes | Empty labels |
|---|---:|---:|---:|---:|
| Train | 465 | 465 | 1,170 | 0 |
| Validation | 133 | 133 | 360 | 0 |
| Test | 67 | 67 | 209 | 0 |
| Total | 665 | 665 | 1,739 | 0 |

All images decoded and measured 640×640. Class IDs were only 0; boxes passed normalized-coordinate, positive-area and image-boundary checks. No orphan files, exact duplicate images or pHash candidates at Hamming distance ≤4 were found. No source/capture-group metadata exists, so group-level leakage is unverified. The original YAML's relative paths were invalid at the export's actual location; the working copy generator creates valid canonical paths. A one-epoch trainer smoke run evaluated the source test split, so later metrics on it are exploratory, not an untouched independent test estimate.

Reproduce preparation/validation:

```sh
python3 ai/scripts/prepare_pothole_dataset.py
python3 ai/scripts/validate_civic_yolo_dataset.py \
  ai/datasets/civic_yolo_pothole/data.yaml \
  --allow-subset --allow-unverified-groups \
  --report-out ai/datasets/civic_yolo_pothole/validation_report.json
```

The remainder of this document describes other candidate sources and the reason they were not merged. Prior language below claiming that no downloaded dataset exists is superseded by this section.

Additional class archives were not acquired in this run. Shell-side DNS/network access to dataset hosts failed, and the UI browser surface was unavailable for downloads; no authentication or terms gate was bypassed. pLitterStreet's reported 13.7 GB image archive is not practical with roughly 28 GB free disk once extraction is considered. TACO requires per-image rights review. StreetScouting is for lighting-pole infrastructure, not verified lamp faults. FloodDET is a plausible licensed COCO candidate but its archive was inaccessible here and its actual annotations have not been inspected locally. None of these candidates are counted as acquired or used.

| Candidate | Source-reported content / format | License indication | Decision |
|---|---|---|---|
| [pLitterStreet](https://zenodo.org/records/8288500) | More than 13,000 images for street litter with COCO annotations; record reports a 13.7 GB image archive | License metadata was not exposed in the source page text retrieved for this review; must verify the record's license before reuse | Semantically suitable for garbage candidate review, but archive plus extraction is not feasible with roughly 28 GB free; not downloaded or counted. |
| [FloodDET v2](https://data.mendeley.com/datasets/px48m7vwvf/2) | COCO JSON, 45 classes with flood-depth/object classes and negatives; record lists a 304 MB ZIP | CC BY 4.0 on the record | Promising urban-flood candidate, but its archive and exact box class distribution could not be inspected locally; not used as waterlogging labels. |
| [StreetScouting](https://zenodo.org/records/7564876) | 763 annotated street-scene images, reported 716 Lighting Pole instances in COCO; separate route imagery is much larger | License metadata was not exposed in the source page text retrieved for this review; must verify the record's license before reuse | Detects lighting infrastructure, not lamp condition/fault; not mapped to streetlight complaints. |
| [TACO](https://github.com/pedropro/TACO) | Contextual litter images with COCO segmentation labels | Image rights vary by source image | Not downloaded because every included image would require a rights audit before reuse. |

## Repository dataset inventory

No training or labeled evaluation dataset is available in the repository. `ai/test_images/` contains six JPEG smoke-test images, without a label/ground-truth manifest. `ai/nlp/civic_nlp_training.ipynb` references missing data and is not a dataset or model artifact. `ai/datasets/civic_yolo/` is absent; the configured class taxonomy is only a target mapping, not evidence that training examples exist. No source dataset was downloaded for this work.

## Public source candidates

These sources may be obtained without a paid subscription, subject to source terms and the restrictions below. Open availability is not the same as permission to redistribute every source image.

| Source | Relevant content and annotation | License / caveat | Suitability |
|---|---|---|---|
| [RDD2022, official Figshare](https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547), [official project](https://github.com/sekilab/RoadDamageDetector) | Road images with road-damage boxes; includes potholes as D40 among crack classes. Published corpus is large (about 47k images); multi-country sources and source-group leakage must be controlled. Official challenge test annotations may be withheld. | Figshare record indicates CC BY 4.0; cite source and retain attribution. Confirm individual file/edition terms before reuse. | Useful pothole source, not garbage, waterlogging or streetlight. Convert annotations carefully and make group-aware splits. |
| [TACO official repository](https://github.com/pedropro/TACO), [annotation archive DOI](https://doi.org/10.5281/zenodo.3587843) | Litter in context, COCO segmentation annotations and a long-tail taxonomy. | Annotation terms and image terms differ. Source image rights vary per image; some lack clear license. The repository software license is not a blanket license for the images. Use only individually cleared images and preserve attribution. | Potential garbage/litter source after a rights audit and category mapping. Severe class imbalance and image-license review required. |
| [FloodNet Supervised v1.0](https://github.com/BinaLab/FloodNet-Supervised_v1.0) | 2,343 post-Hurricane Harvey aerial images with semantic masks (including flooded road/water classes). | CDLA-Permissive 1.0 according to project page; cite paper/source. | Not equivalent to street-level waterlogging bounding boxes. Do not convert segmentation labels into target object boxes without a defensible task redesign. |
| [Lamp State Detection dataset](https://huggingface.co/datasets/ngocleltt/lamp-state-detection) | Public image set with lamp/bulb-region detection annotation reported in YOLO TXT/JSON formats. | Dataset card states CC BY 4.0; inspect the snapshot/card before reuse and retain attribution. | Bulb boxes in Moscow transit/road imagery are not whole streetlight fixtures or failed streetlights; only potentially useful if target definition is changed. |

## Planned four-class data readiness

| Target class | Available plausible source? | Annotation gap / decision |
|---|---|---|
| pothole | RDD2022 has pothole boxes | Best-supported planned class; source-group splits and class balance still need review. |
| garbage | TACO has litter instances | Individually verify source image license; map hierarchy deliberately; likely long-tailed. |
| waterlogging | FloodNet has aerial flood segmentation | Does not meet street-level issue bounding-box task. Need suitable box data or new human annotation. |
| streetlight | Lamp dataset marks bulb regions | Does not label the complete fixture or civic fault. Need a redefined class or additional reviewed annotations. |

The three latter classes cannot be treated as solved by class-name resemblance. Do not relabel images or create bounding boxes from image-level/segmentation metadata without a documented, reviewed conversion procedure. If collecting/annotating new images, obtain consent/rights as appropriate and maintain provenance and split groups.

## Model and code licensing notes

- The E5 model selected for optional semantic embeddings is [MIT licensed](https://huggingface.co/intfloat/multilingual-e5-small) and supports multilingual embeddings. The weights are not present locally; downloading public weights does not require a paid subscription or account for ordinary public model files, but access may depend on network availability.
- The current YOLO integration uses Ultralytics. Its [official licensing page](https://www.ultralytics.com/license) describes AGPL-3.0 and an enterprise-license alternative. This project has no enterprise license. A public academic project should retain notices and review obligations before distribution or service deployment. No purchase is required to evaluate an AGPL-compliant project, but no legal determination is made here.
- Existing `ai/yolov8n.pt` is generic YOLOv8n pretrained initialization, not a custom civic checkpoint. It must not be presented as civic detection performance.
- TFLite model provenance/training license is not documented in the inspected repository. `LICENSE` at repository root alone does not establish rights to the model or bundled sample images. Record upstream provenance before redistribution.

## Split and evaluation requirements

Before future multi-class training, preserve source URL, license/version, image attribution, original annotation meaning, capture/video/source group, mapping decisions, and any human corrections. Group related frames by video/capture source, deduplicate exact/near-duplicate images, then assign groups to train/validation/test before augmentation. Do not use validation or test images in training/selection. The four-class workflow described above is not yet supported by this pothole-only dataset; the new validator permits a contiguous subset only when explicitly requested and requires explicit acknowledgement that source groups are unverified.
