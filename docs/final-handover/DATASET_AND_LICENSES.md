# Dataset and model licensing notes

## Used training dataset

The local export README identifies Roboflow Universe `civic_issues_v1`, version 1, with a **CC BY 4.0** license and the source URL: <https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae>. The export contains 665 images in YOLOv8 format. Inspection found only class ID 0, `pothole`; the dataset does not support claims for garbage, waterlogging, or streetlight. Its split counts and validation limitations are documented in `ai/reports/pothole_dataset_validation.md`.

CC BY 4.0 requires attribution and license notice when redistributing covered material. The handover records the source and license; dataset images themselves are excluded from Git. Verify the source listing and any applicable image-level rights again before external redistribution or publication.

## Model licensing and artifact scope

The project uses generic YOLOv8n weights at `ai/yolov8n.pt` as training initialization and retains a custom one-class checkpoint at `ai/models/civic_yolov8n_pothole/best.pt`. Review the applicable Ultralytics license and upstream terms before distributing an application or model. The checkpoint is a derived model from the dataset/training pipeline; this handover does not make a legal determination about all downstream obligations.

The optional multilingual E5 model referenced by the code is not bundled; `ai/AI_IMPLEMENTATION.md` records its model identifier and MIT license. No NLP dataset or NLP model is claimed as available.
