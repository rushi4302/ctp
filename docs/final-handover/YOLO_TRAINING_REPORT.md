# YOLOv8 pothole training report

**Run status:** 15/15 epochs completed. These are the recorded results from the completed run; no new training or evaluation was performed for this report.

## Configuration

| Setting | Recorded value |
|---|---|
| Model | YOLOv8n, initialized from generic `ai/yolov8n.pt` |
| Dataset | Roboflow `civic_issues_v1`, pothole-only export, CC BY 4.0 |
| Classes | One class: `pothole` |
| Epochs | 15/15 |
| Image size | 640 |
| Batch size | 4 |
| Optimizer | `auto`; training log reports AdamW |
| Device / workers | CPU / 2 workers |
| Seed | 42 |
| Host | macOS 15.5, arm64, 8 GB RAM; MPS unavailable |

## Losses and recorded test metrics

Final epoch training losses, in box / class / DFL order: **1.2397 / 1.3376 / 1.3599**. Final epoch validation losses in the same order: **1.2815 / 1.2821 / 1.3260**.

| Recorded test measure | Value |
|---|---:|
| Precision | 0.6609 |
| Recall | 0.6062 |
| mAP@0.5 | 0.6644 |
| mAP@0.5:0.95 | 0.3747 |

The test split **had already been evaluated** during an earlier smoke run; these values are not from a new evaluation and must not be interpreted as an untouched independent estimate or as overall real-world accuracy. The dataset has no verified source/capture groups, so group leakage is also unverified. These metrics apply only to the pothole class.

## Checkpoints

| Artifact | Repository path | Size |
|---|---|---:|
| Best weights (retained for inference) | `ai/models/civic_yolov8n_pothole/best.pt` | 5,620,022 bytes |
| Last weights (local, not retained in Git) | `ai/models/civic_yolov8n_pothole/last.pt` | 5,620,022 bytes |

Only `best.pt` is intended for repository distribution; `last.pt` duplicates the final training state and is not needed for inference. Training configuration, epoch results, and aggregate measurements are retained in `ai/reports/`. The raw training log and full image datasets are excluded.
