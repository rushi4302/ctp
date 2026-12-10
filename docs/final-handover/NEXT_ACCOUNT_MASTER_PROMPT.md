# Next account master prompt

Continue the existing AI Civic Intelligence & Transparency Platform project from the current `ai-completion` branch. Preserve all committed and uncommitted user work. Read `docs/final-handover/` first, then `ai/AI_IMPLEMENTATION.md` and the linked Black Book/research paper before proposing changes.

The project has a trained YOLOv8n **pothole-only** checkpoint at `ai/models/civic_yolov8n_pothole/best.pt`. Its 15-epoch run and exploratory metrics are documented in `YOLO_TRAINING_REPORT.md`. The test split had already been evaluated and is not independent. Do not call the checkpoint a four-class civic detector or claim real-world accuracy.

Existing TFLite inference is functional but has no independently labeled accuracy evaluation. A local XLM-RoBERTa classifier is integrated and was trained on 2,450 generated synthetic English/Hindi/Hinglish texts. Its held-out synthetic scores were 1.0000 across metrics, but those are not real-world estimates. The checkpoint is local and Git-ignored. A properly licensed, independently sourced human-labeled corpus and real-world evaluation remain pending. Semantic duplicate quality evaluation is also incomplete; preserve existing rule-based duplicate behavior as the fallback. Do not change the citizen-selected report category based on model suggestions.

For all development database actions, use `civic_db_test` only; never alter `civic_db`, reset databases, or remove containers/volumes. Preserve local secrets and never commit `.env` files. Do not include full datasets, redundant checkpoints, training logs/caches, or model environments in Git. Review the dataset and model license obligations before redistribution.

Before implementation, inspect the current Git status and relevant source. Run targeted tests after changes and report actual commands and outcomes. Do not fabricate metrics, data, model assets, or deployment verification.
