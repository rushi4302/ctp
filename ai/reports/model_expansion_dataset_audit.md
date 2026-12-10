# Model expansion dataset audit

**Audit date:** 8 December 2026
**Purpose:** Decide whether existing and publicly documented data supports an honest, resource-conscious multi-class YOLO experiment.

## Decision

Do not claim a four-class YOLO experiment from the available data. The local `civic_issues_v1` v1 export contains only 665 images and class ID 0 `pothole`; the 12-class taxonomy visible on the current project/model page does not prove those classes are included in this specific export. The local export's train/validation/test split is 465/133/67 images and 1,170/360/209 boxes. Its test split had already been viewed in an earlier run. pLitterStreet supplied one compatible additional target, broad street-litter `garbage`, and a limited 10-epoch two-class experiment has now completed. Damaged-streetlight and street-level waterlogging were not added because a sufficiently compatible, rights-cleared box dataset was not verified. The combined test results remain exploratory because the pothole test split was previously seen and the pLitterStreet parent-folder grouping is only a proxy.

No four-class civic corpus exists locally. The pLitterStreet annotation archive was downloaded to `/tmp` only (8.4 MiB; verified against Zenodo's published MD5) and inspected without acquiring its 13.7 GB image archive. It contains 13,064 COCO image records, 79,101 boxes, and ten classes. The eight litter-object classes selected for a broad `garbage` target have 77,511 boxes; `face mask` (822) and `trash bin` (768) are excluded to avoid treating a mask/person or bin infrastructure as the garbage issue. Its published train/validation/test splits share parent folders (138, 132 and 124 shared parent groups pairwise), so those published splits are not independent. A small subset can be prepared by assigning whole parent-folder groups to new splits and fetching only selected images with HTTP byte ranges. This is one valid additional category, not waterlogging or damaged streetlights. The pothole source groups remain unavailable and its test split was already viewed. Any combined 10-epoch run must therefore be labelled a limited, exploratory two-class experiment with those limits stated.

## Dataset candidates inspected

| Candidate | Public source / stated terms | Publicly reported size, labels, format and split | Suitability decision |
|---|---|---|---|
| Existing `civic_issues_v1` v1 export | [Roboflow version 1](https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae/dataset/1); CC BY 4.0 | 665 images; public page gives 465 train / 133 valid / 67 test and 640×640 stretch preprocessing. Local `data.yaml` and label inspection show one class, `pothole`; YOLO text labels. No capture-group metadata. | Use only for pothole. Source/test history and absent groups make its test split exploratory. Not multi-class. |
| Current Roboflow civic project/model taxonomy | [Project/model page](https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae); CC BY 4.0 | Page lists 665 images and a 12-class project taxonomy including pothole, garbage, broken streetlight and waterlogging. Per-class annotation counts/quality are not shown there. | Candidate for a newly downloaded, explicitly versioned export only after confirming its actual classes, boxes, class distribution, licenses, split and provenance. The local v1 export must not be silently treated as this taxonomy. |
| pLitterStreet source inspection and subset | [Zenodo DOI 10.5281/zenodo.8288500](https://zenodo.org/records/8288500); CC BY 4.0 | 13,064 COCO image records; 79,101 boxes; 10 categories. Measured counts: litter 58,283; pile 1,295; face mask 822; trash bin 768; plastic bag 8,231; bottle 1,896; cup 935; rope 1,296; sachet 3,614; straw 1,961. The verified 8.4 MiB annotation ZIP and selected image subset were downloaded to `/tmp`; the full 13.7 GB image ZIP was not. | Eight litter-object classes were mapped to broad `garbage`; face masks and trash bins excluded. A sampled subset has 210/50/50 positive images and 78/13/40 backgrounds over train/validation/test. Parent-folder groups were reassigned with seed 42, but are not independently verified capture IDs. Two adjacent near-duplicate background frames (IDs 5977, 6092) were excluded. Source terms permit use with attribution; image/source domain is street-level litter. |
| Urban Civic Issues / QR4Change | [Mendeley Data record](https://data.mendeley.com/datasets/zndzygc3p3/2); CC BY 4.0 shown on record | 2,966 pothole/non-pothole and 1,971 garbage/non-garbage images according to the record. The described labels are class folders (image-level), and it does not establish bounding-box annotations. | Not used for YOLO detection without verified boxes. It may be a classification candidate after archive and source-image license review; it is not a substitute for the current bounding-box dataset. |
| TACO (Trash Annotations in Context) | [Official repository](https://github.com/pedropro/TACO); repository code is MIT, annotation license is reported CC BY 4.0; image rights vary per source image. | COCO polygons/boxes and a hierarchical litter taxonomy; long-tail/rare classes and some unlabeled litter. Repository fetches images from URLs. No single image-level license applies to every picture. | Do not bulk-use. Only images with individually verified redistribution/training rights could be considered; converting polygon extents to box labels is technically possible but must retain image license and taxonomy provenance. |
| CLICK Trash Dataset | [Mendeley record](https://data.mendeley.com/datasets/htcvvz6fm2/1); page shows CC BY 4.0, while its description says license is “to be added.” | Page description reports 1,126 images and 2,213 polygon annotations, YOLO/COCO formats, splits 901/113/112, high class imbalance, and only four background images. 3072×3072 source photos. | Potential garbage candidate, but the contradictory license statement needs author/source clarification and the small negative set is weak for background evaluation. Not acquired. |
| FloodNet Supervised v1.0 | [Official repository](https://github.com/BinaLab/FloodNet-Supervised_v1.0); CDLA-Permissive-1.0 stated by repository | 2,343 post-Hurricane Harvey UAS aerial images, roughly 60/20/20 split; semantic segmentation masks with `Road Flooded`, `Water`, and other scene classes. Not object-detection boxes. | Excluded from street-level complaint detection due to aerial domain/task mismatch. Do not convert masks into boxes for this target without a separately justified road-water task definition. |
| Lamp State Detection | [Hugging Face dataset card](https://huggingface.co/datasets/ngocleltt/lamp-state-detection); CC BY 4.0 shown on card | 8,428 JPG images, 1280×720, YOLO TXT and JSON box annotations; `lamp_on`, `lamp_off`, `lamp_occluded`; metadata includes video/frame IDs and timestamps. Card reports 1.69 GB total. It does not document a held-out split in the inspected summary. | Not a direct damaged-streetlight dataset. Boxes target bulbs, not whole fixtures; `lamp_off` can reflect time/conditions and is not proof of damaged infrastructure. Could support a separately named lamp-state task after split design. |

## Split and annotation integrity

- Current pothole export: image-label pairing, box validity and exact/perceptual duplicate checks are documented in `pothole_dataset_validation.md`; source/capture groups are absent, so correlated-frame leakage cannot be ruled out.
- pLitterStreet and CLICK: public summaries do not establish group-key semantics for this project. Their splits/metadata must be inspected before making leakage claims.
- Lamp State: video/frame metadata appears available and could support group-based splitting, but its public summary does not establish an existing train/val/test split.
- FloodNet segmentation-to-box conversion is not being applied because the aerial task does not fit the requested complaint-image target.
- No labels or bounding boxes were fabricated, inferred from filenames, or silently merged.
- The prepared two-class subset validated 1,106 combined images: 753 train, 196 validation, 157 test; 0 corrupt images, exact duplicates or dHash <=4 near-duplicate pairs remained. Its pLitterStreet split used parent-folder groups, not verified capture identifiers; pothole groups are unavailable. See `ai/reports/civic_yolov8n_two_class_dataset_validation.json` and `ai/reports/civic_yolov8n_two_class_dataset_manifest.json`.

## NLP dataset candidates

| Candidate | Source / terms | Scale and coverage | Decision |
|---|---|---|---|
| CivicDex | [Hugging Face dataset](https://huggingface.co/datasets/JadeSamLee/civicdex), MIT shown on card | 1,260 rows, one published `train` split; Tamil, Tanglish, English and code-mixed text; 10 broad categories including roads, sanitation, drainage and street lighting; card states a mixture of synthetic and realistic/synthetic examples, Chennai-only generalized geography. | Small seed data, not a verified independent test set. Category mapping and synthetic/source filtering required. Not used to report NLP metrics or claim a trained classifier. |
| CivicComp | [IEEE paper record](https://doi.org/10.1109/WiSPNET69615.2026.11489415) | Paper abstract describes 48,000 Hindi/English/Hinglish civic complaints and seven categories. A directly accessible dataset, exact license, split, and annotation package were not verified in this audit. | Promising research lead, but not acquired or treated as reusable training data until the paper/data source and license are confirmed. |
| NYC 311 | [NYC Open Data](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9) | Large structured English-language service-request data with complaint types, descriptors, agency, status and outcomes; open data terms apply. | Useful for operational/category research, but structured selections/short descriptors are not equivalent to multilingual citizen-written narratives. No NLP training performed. |

## Next safe experiment

1. For a stronger detector estimate, acquire or create provenance-controlled train/validation/test data with verified capture groups; keep the already-viewed pothole test out of independent evaluation.
2. Add damaged streetlight and waterlogging only after confirming annotations actually represent those issues in street-level complaint images and their licenses permit use.
3. Expand garbage examples with reviewed scene diversity and a reliable negative set; current garbage recall is low in the short experiment.
4. Train a later candidate only after those data gaps are resolved, then evaluate once on a genuinely untouched group-level test set.
5. Train/evaluate NLP only after a licensed labeled text dataset with a meaningful held-out split and platform-category mapping is verified.

## Completed limited detector experiment (8 December 2026)

The ten-epoch CPU run is documented in `ai/reports/pothole_training_results.md` and machine-readable artifacts are in `ai/reports/civic_yolov8n_two_class_*`. Classes are `pothole` and broad `garbage`; no waterlogging or streetlight class is present. Combined test precision/recall/mAP@0.5/mAP@0.5:0.95 were 0.5340/0.3878/0.4144/0.2201. Per-class garbage recall was 0.2063. These numbers are exploratory rather than independent real-world estimates because the pothole source test was already viewed and pLitterStreet group semantics are unverified. The locally saved best checkpoint is ignored by Git at `ai/models/civic_yolov8n_multiclass/best.pt`.

## Source notes

Public counts above are those stated on the linked dataset pages/cards, not counts re-measured from downloaded archives. License notices describe the cited dataset pages; they do not replace review of source-image terms or legal advice.

## NLP source recheck

CivicDex's [public dataset card](https://huggingface.co/datasets/JadeSamLee/civicdex) lists MIT, 1,260 rows, four language modes (Tamil, Tanglish, English, code-mixed), and a single published `train` split. The card describes the samples as seed data mixing synthetic and realistic/synthetic examples, with no real citizen PII. It is a candidate for exploratory training after inspecting the actual rows and mapping categories; it does not provide an independent published test split, so it cannot by itself support an independent evaluation claim. The CivicComp paper/data source and redistribution license remain unverified from a primary downloadable dataset package; a third-party repository's statements are not treated as proof of an available corpus.

## Phase 1 dataset access and privacy audit (9 December 2026)

This addendum records a further independent search for the TFLite classifier
and XLM-RoBERTa data gaps. It does not replace the earlier YOLO experiment
history above.

### TFLite image classification candidates

| Candidate | Verified source facts | Decision for this project |
|---|---|---|
| [QR4Change Urban Civic Issues Image Dataset, Mendeley Data v2](https://data.mendeley.com/datasets/zndzygc3p3/2) | Dataset card states 2,966 pothole/plain-road images (1,004 pothole, 1,962 plain road) and 1,971 garbage/non-garbage images (712 garbage, 1,259 non-garbage); it describes Pune smartphone field photographs plus material from open-source/government sources and manual labels. The record displays CC BY 4.0. Its public file inventory reports 4,938 files and 6,235,221,439 bytes (~5.81 GiB): 4,932 JPEGs, one PNG, and five MP4s. The four folder counts are 1,259, 1,004, 713, and 1,962 files; the third includes 708 JPEGs and five videos. | Strongest category/context lead found for pothole and garbage, but not downloaded. Inventory does not reconcile exactly with the card's image totals, the garbage folder includes videos, and the license explicitly says further permission may be required for third-party content. The card does not provide file-level source attribution or capture groups in its visible metadata. Obtain a corrected manifest and source/rights confirmation before training or evaluation. It contains no flood or streetlight-fault class. |
| [AlleyFloodNet, Kaggle record linked by its authors' paper](https://www.kaggle.com/datasets/seonyseony/alleyfloodnet) | The paper describes 1,110 manually reviewed ground-level flood/non-flood images from CCTV and smartphones, including India, with 468/380 flood/non-flood training, 79/90 validation, and 133/129 test examples. Images were gathered from Google and YouTube. The article is CC BY 4.0, but that licenses the article and does not establish image-level rights. The Kaggle dataset's own license and files were not retrievable in this environment. | Relevant classification task and viewpoint, but not acquired or used. Require the Kaggle data card/license and source-image reuse rights, privacy review for identifiable people, and group/source leakage metadata. It is not a bounding-box dataset. |
| [Images of Public Streetlights with Operational Monitoring](https://zenodo.org/records/6046759) | Zenodo lists CC BY 4.0, ~350,000 images, and a 158.2 GB complete archive; its 1.0 GB example is from fixed cameras mounted on 17 lampposts. The labels relate to lamp operational state, not necessarily broken streetlights. | Not downloaded. The fixed upward/fixture view and operational-state label do not represent citizen street photographs or establish a streetlight-fault category. Full archive is disproportionate for this project environment. |
| Existing `civic_issues_v1` and pLitterStreet material | Existing records remain pothole-only and a limited street-litter subset, respectively; pLitterStreet selected images are temporary and its previous two-class YOLO results are exploratory. | Do not treat the YOLO source splits or generated image-level interpretations as a clean independent four-class TFLite training/evaluation set. Keep original TFLite checkpoint and labels unchanged. |

The existing model's `Homeless_people` output is not a suitable civic
infrastructure class: housing status cannot be reliably inferred from an
image, and the class creates avoidable privacy and stigma risks. Do not collect
or train a replacement model for that label. Retire it from any future civic
issue taxonomy through a separately versioned model and explicit migration;
do not silently relabel the current checkpoint. A future classifier should
use only visually verifiable infrastructure categories, keep an explicit
`Other/uncertain` path if the training objective supports it, and leave the
citizen-selected category authoritative. Streetlight fault remains unsupported
until suitable rights-cleared citizen-view imagery is available.

No TFLite candidate was trained or integrated in this phase. The required
four-class, rights-cleared, source-grouped data and the original model's
training provenance are still missing. A practical next acquisition step is
to request from QR4Change's authors a corrected image manifest with per-file
source, license/permission, category, and capture-group ID, and permission
confirmation for all third-party media. Separately retrieve AlleyFloodNet's
Kaggle terms and provenance. Then create a human-reviewed taxonomy and
group-level train/validation/test split; only train a new checkpoint after
the four-class coverage and rights are settled. Do not use test samples to
choose thresholds or tune the model.

### XLM-RoBERTa dataset access and safety audit

| Candidate | Verified source facts | Decision for this project |
|---|---|---|
| [CivicComp: Hindi–English Corpus for Automated Civic Complaint Categorization](https://doi.org/10.1109/WiSPNET69615.2026.11489415) and [author-linked Kaggle dataset](https://www.kaggle.com/datasets/shyamtripathi373/civiccomp-hien-hindienglish-civic-complaints) | IEEE abstract states 48,000 complaints over English, Hindi, and Hinglish and seven categories, with multiple annotations and reported inter-rater agreement. The author announced the Kaggle package. The article abstract does not identify the dataset license; the Kaggle page/files were inaccessible from this environment (web page had no readable card and anonymous API requests returned 404). | Best-looking language/domain lead, but no data archive, schema, category list, license, or split was available to inspect. Do not train until the author/Kaggle record exposes these items and redistribution/training terms are confirmed. |
| CivicAI GitHub repo's `civic_complaints_dataset.jsonl` | README claims 29,137 English/Hindi/Hinglish instruction-output pairs derived from OpenCity and CC BY-SA 4.0, but this is a third-party repository claim. The raw file was downloaded to `/tmp` for a metadata-only audit (27,630,581 bytes; SHA-256 `cecb999c23c7b8c898d81a800b99f7767ddf0b671467fb1aded0dceb246dd021`), then removed. It parsed as 29,137 JSONL rows with no malformed lines; all outputs were JSON-shaped with fields including `issueType`, `description`, `location`, `department`, `detectedLanguage`, and other generated fields. The `issueType` label counts were Water Leakage 853, Garbage Overflow 11,105, Pothole 4,705, Broken Streetlight 3,688, and Damaged Infrastructure 8,786. Reported detected-language counts were English 9,921, Hindi 9,608, Hinglish 9,608. Exact normalized instruction text repeated in 1,134 rows beyond first occurrences; 60 normalized instructions appeared with multiple target issue types. Basic email/phone/URL/12-digit-number patterns matched 188 rows (150 phone, 38 URL, 5 email, 3 12-digit-number hits; patterns overlap). | Not used for training. The README's claim that PII was removed conflicts with these regex hits; these are screening flags, not proof that each match is personal data, but every hit requires privacy review. The file lacks authoritative source IDs, label definitions, per-row provenance, and a reproducible independent split. It is third-party evidence for license/provenance, not sufficient license verification. Its five labels do not map cleanly to all app categories; `Water Leakage` is not the same as drainage/waterlogging, and `Damaged Infrastructure` is broad. Do not copy or redistribute the downloaded file. |
| CivicDex | Earlier audit applies: small single split, repeated request IDs/text leakage, seed/synthetic material, and broad labels. | Not a held-out evaluation corpus and not used for training. |

No XLM-RoBERTa checkpoint was trained or integrated. The existing expected
model directory remains absent. The first next step is to obtain CivicComp's
authoritative downloadable schema/license and independently verify the data;
otherwise collect consented/anonymized complaints, define the platform label
mapping with annotators, and split by source complaint before making
translation or transliteration variants. All language variants of one base
complaint must stay in one split. Remove or review personal identifiers before
training. Keep an untouched external test set and report per-class metrics.

### Phase 1 outcome

- **Downloaded:** only the third-party CivicAI JSONL for temporary privacy and
  schema screening; it was removed after the audit. No image dataset or model
  weights were downloaded in this phase.
- **Prepared/trained:** no new dataset was prepared and no image or NLP model
  was trained. No result or metric is claimed.
- **Existing application behavior:** unchanged; existing TFLite remains the
  only image classifier, XLM-RoBERTa remains unavailable, and classifier
  predictions remain advisory. No database, app code, checkpoint, or labels
  were changed.



## Independent source check and current continuation status (10 December 2026)

This update records a fresh check for safe, usable data. It does not invalidate
the earlier local pothole and pLitterStreet experiments, and it does not claim
new training. No external training corpus was downloaded in this continuation.
Existing local/temporary materials and checkpoints remain preserved.

| Source checked | What could be verified | Decision / blocker |
|---|---|---|
| [CivicComp paper](https://doi.org/10.1109/WiSPNET69615.2026.11489415) and [author-linked Kaggle package](https://www.kaggle.com/datasets/shyamtripathi373/civiccomp-hien-hindienglish-civic-complaints) | Paper reports 48,000 Hindi/English/Hinglish complaints. Kaggle direct page/API requests returned 404 in this environment; no data schema, exact labels, split, or dataset license could be reviewed. | Do not acquire/train until a working primary data package and license/split metadata are available. |
| [Boston 311 metadata](https://learn.microsoft.com/en-us/azure/open-datasets/dataset-boston-safety) and [Chicago 311 catalog](https://catalog.data.gov/dataset/311-service-requests) | Inspected source schemas expose structured request/category/status/location fields and no citizen complaint narrative field suitable for this text task. | Not suitable for multilingual free-text classification or independent NLP evaluation. |
| [RDD2022 official Figshare record](https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547), [project repository](https://github.com/sekilab/RoadDamageDetector) | Figshare describes 47,420 road images and an aggregate package of about 12.36 GB. The smaller India archive download returned HTTP 403 in the environment. Figshare page indicates CC BY 4.0; the API license field was empty. | No download attempted given 16 GB free disk and inaccessible subset. Confirm exact item license before redistribution. Pothole-only domain; does not add garbage, waterlogging, or streetlight. |
| [TACO Zenodo v0.2](https://zenodo.org/records/3354286), [official repository](https://github.com/pedropro/TACO) | Public project has 1,500 images, 4,784 annotations and 60 litter classes. Aggregate license statement is CC BY 4.0, but original image metadata is mixed: 319 entries use `CC`, 466 ODbL, and 715 have no license value. | Do not bulk train until each source image's applicable rights are reviewed; repository code license does not grant blanket rights to photos. |
| [RoLID-11K repository](https://github.com/xq141839/RoLID-11K) and [paper](https://openaccess.thecvf.com/content/WACV2026W/WasteVision/papers/Wu_RoLID-11K_A_Dashcam_Dataset_for_Small-Object_Roadside_Litter_Detection_WACVW_2026_paper.pdf) | Roadside litter detection source is described, but repository Apache license applies to code and no clear dataset license was identified in inspected materials. | Do not download or train pending explicit dataset terms. |

No reviewed source here provides clean, licensed streetlight-fault boxes or
street-level waterlogging boxes. The 2,450-example XLM-R dataset already in
`ai/nlp/dataset/` is generated synthetic material and is not a substitute for
real citizen text. No paired, labeled real complaint image/text set exists for
comparing the seven requested fusion combinations.

### Implementation progress and evaluation boundary

`MultimodalFusionService` is now a dedicated implementation called from
`AIService.analyze_report`. It takes the already-produced NLP, TFLite, and
optional YOLO outputs, preserves them, supports text-only/image-only and all
available pairs, flags unavailable/conflicting evidence, does not average raw
uncalibrated confidence values, and leaves the citizen-selected category
authoritative. Automated tests cover those response-contract cases. These tests
do not establish that fusion is more accurate. The rule-based duplicate
matcher remains the fallback. E5 real inference is available locally but
semantic matching remains disabled by default because its 0.86 threshold is
not calibrated on labeled pairs.

No further model training was justified by the source checks above. Existing
XLM-R metrics are only from synthetic held-out data. Existing YOLO results are
exploratory due to test-set exposure or unverified source groups. TFLite has
only a six-image functional inference smoke set. There are no independent
quality metrics for E5, the rule matcher, or fusion.
