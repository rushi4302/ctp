# TFLite functional inference smoke — 8 December 2026

**Type:** Functional model-load/inference smoke only. This is not an accuracy evaluation. Sample image filenames were not treated as ground truth, and no accuracy, precision, recall, or F1 is calculated.

## Model and preprocessing

- Model: `ai/model/civic_model.tflite` (2,091,132 bytes); labels: `ai/model/labels.txt`.
- Runtime: LiteRT interpreter from the existing `ctp_env` Python 3.12.15 environment; XNNPACK CPU delegate initialized.
- Inspected input tensor: `[1, 224, 224, 3]`, `float32`; output tensor: `[1, 4]`, `float32`.
- Service preprocessing: decode image, convert RGB, resize to 224×224, convert to `float32`, divide by 255, add batch dimension.
- Label mapping: `pothole` → Pothole/Road Damage; `Trash` → Garbage; `Flood` → Drainage Problem; `Homeless_people` → Other.
- The four scores are raw model output values. Calibration and ground-truth quality are not established.

## Six sample calls

Times below are per-call wall-clock observations from this local CPU process, including image load and service preprocessing; the first call includes interpreter/delegate warm-up effects. They are not backend/API or mobile-device latency.

| Sample file (not a label) | Output label | Mapped output | Raw score | Wall time (ms) |
|---|---|---|---:|---:|
| `sample.jpg` | Flood | Drainage Problem | 0.9811 | 57.974 |
| `sample2.jpg` | pothole | Pothole/Road Damage | 1.0000 | 21.030 |
| `sample3.jpg` | pothole | Pothole/Road Damage | 1.0000 | 9.279 |
| `sample4.jpg` | Flood | Drainage Problem | 0.5207 | 9.241 |
| `trash.jpg` | Homeless_people | Other | 0.8314 | 9.467 |
| `trash2.jpg` | Flood | Drainage Problem | 0.5811 | 8.909 |

All six calls returned `available=true`. Some filenames may suggest content, but they were not independently labeled and are not a test set; the outputs must not be interpreted as correct/incorrect predictions. This run confirms code-path execution only.

## Qualitative follow-up

A manual visual spot-check of the two files named `trash.jpg` and `trash2.jpg`
shows visible refuse/litter in both. Their recorded predictions were
`Homeless_people` (mapped to `Other`, score 0.8314) and `Flood` (mapped to
`Drainage Problem`, score 0.5811), respectively. These are apparent label
disagreements on two illustrative files, not an accuracy estimate: there is
no documented ground-truth manifest or held-out evaluation split for the six
images. The service's four-label mapping and 224×224 RGB /255 preprocessing
match the model's tensor shape, so the available evidence does not identify a
mapping or shape mismatch as the cause. Model training data, class balance,
calibration and training source remain unavailable. At least one sample image
contains a visible Alamy watermark; the repository does not document its
image-level reuse license, so it should not be redistributed as evaluation
evidence without source/license review.

## Labeled evaluation data search (9 December 2026)

No original TFLite training source, dataset, manifest, or split was found in
the repository. Public sources were checked for a usable labeled evaluation
set, but no complete set matching all four TFLite labels and the phone-photo
civic context was identified:

| Candidate | Source labels/context and license | Why it was not used for a full TFLite evaluation |
|---|---|---|
| Existing local civic pothole export | 665 images, pothole boxes; CC BY 4.0 on the source page | Covers potholes only. The TFLite model's training provenance is unknown, so independence from its training images cannot be established. It cannot provide four-class accuracy or a full confusion matrix. |
| [QR4Change Urban Civic Issues Image Dataset, Mendeley Data v2](https://data.mendeley.com/datasets/zndzygc3p3/2) | Card states 1,004 pothole, 1,962 plain-road, 712 garbage and 1,259 non-garbage images; Pune smartphone field photos plus open-source/government sources; CC BY 4.0 | Promising for pothole and garbage, but not acquired. The API inventory is 4,938 files / 6,235,221,439 bytes (~5.81 GiB), including five videos, and its folder/media totals do not cleanly match the card. The license warns that third-party content may need additional permission; visible metadata lacks per-image provenance and capture groups. Get author clarification before use. No flood or streetlight-fault labels. |
| [AlleyFloodNet](https://www.kaggle.com/datasets/seonyseony/alleyfloodnet) | Paper reports 1,110 manually reviewed ground-level flood/non-flood images, including smartphone/CCTV views; images were gathered from Google/YouTube. Paper is CC BY 4.0; dataset-specific license was not retrievable. | Relevant flood classification candidate, but not acquired. The paper license does not grant rights to source images; require the Kaggle license, image provenance/permissions, privacy review, and capture-group metadata before use. |
| [Streetlight operational monitoring dataset](https://zenodo.org/records/6046759) | Zenodo states CC BY 4.0 and ~350,000 fixed-camera images; complete archive is 158.2 GB, example archive 1.0 GB. Labels represent lamp operating state. | Not acquired. Camera view and labels do not establish citizen-view damaged-streetlight recognition; too large for a label-mismatched experiment. |
| [UCI RealWaste](https://archive.ics.uci.edu/dataset/908/realwaste) | 4,752 landfill images, nine material classes; 656.6 MB; CC BY 4.0 as stated by UCI | `Miscellaneous Trash` is landfill material classification, not street-side garbage scenes; domain and class meanings differ. Not acquired or treated as civic-trash ground truth. |
| [FloodNet-Supervised v1.0](https://github.com/BinaLab/FloodNet-Supervised_v1.0) | 2,343 post-Hurricane-Harvey UAV images, segmentation labels including flooded/non-flooded road; CDLA-Permissive-1.0 | Aerial imagery/segmentation is not the citizen phone-photo context of the TFLite model; class semantics and scale differ. Not acquired. |
| `Homeless_people` | No suitable rights-cleared, consent-based, reliably labeled evaluation set verified | Housing status cannot be responsibly established from appearance alone. Do not gather or label identifiable people without a consent/ethics process and verified source rights. |

The local model therefore has **no valid labeled overall evaluation**. No
accuracy, precision, recall, F1, support, or confusion matrix is reported.
Functional inference and the two visually apparent disagreements above are
not a substitute. A future evaluation needs model-training provenance, an
image-level dataset whose labels and licenses match each output class, and a
split checked against the model's training sources. Until then, treat outputs
as uncalibrated suggestions and keep the citizen-selected category
authoritative.

## Follow-up dataset review (9 December 2026)

No candidate was downloaded, prepared, or used to train a TFLite model in this
follow-up. QR4Change is the most relevant current lead for pothole and garbage,
but the published card and public file inventory disagree and file-level
third-party rights/capture provenance are absent. AlleyFloodNet is relevant
for flood/non-flood classification, but its article's CC BY license covers
the paper; the linked Kaggle record's dataset license could not be inspected.
Neither source closes the full-class evaluation gap.

`Homeless_people` is a sensitive and unsuitable infrastructure label because
housing status cannot be reliably inferred from appearance. Do not gather or
train person-status imagery. Do not silently change the bundled four-output
model or its labels; retire that class only as part of an explicitly versioned
future model/taxonomy update. A streetlight dataset with bulb on/off labels is
not a substitute for damaged streetlight complaint photographs. Detailed
access, rights, and count checks are in
`ai/reports/model_expansion_dataset_audit.md`.
