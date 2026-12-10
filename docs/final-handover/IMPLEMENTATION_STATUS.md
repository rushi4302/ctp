# Implementation status

Status terms: **Implemented** means source behavior exists; **Tested** means a repository test or documented measurement exercised it; **Partial** means optional assets, narrow data scope, or integration gaps remain; **Planned / unavailable** means no verified implementation or measurement is available.

| Area | Status | Evidence / limitation |
|---|---|---|
| Flutter citizen and administrative workflows | Implemented; regression coverage present | Existing client screens and API integration. Current task did not rerun the entire app flow. |
| FastAPI report, user, civic issue and transparency services | Implemented; fixture tests present | Backend tests use in-memory SQLite, not PostgreSQL. |
| TFLite image inference | Implemented; functional smoke tested | Six-image smoke test is not accuracy evaluation; no ground-truth metric. |
| YOLO pothole detection | Partial; trained and service-inference smoke tested | One-class `pothole` checkpoint only. Test split was previously viewed; metrics are exploratory. |
| YOLO garbage, waterlogging, streetlight detection | Planned / unavailable | No corresponding labeled training classes or model. |
| XLM-RoBERTa complaint classification | Implemented; functionally tested on synthetic examples; real-world quality unverified | A local seven-class checkpoint was trained from XLM-R base on 2,450 generated English/Hindi/Hinglish examples. Held-out synthetic metrics were 1.0000 and do not estimate genuine complaint performance. Checkpoint is local/Git-ignored. |
| Semantic duplicate matching | Partial | Optional multilingual embedding service and fallback logic/tests exist; model is opt-in/local, real labeled-pair metrics unavailable. |
| Rule-based duplicate matching | Implemented; fixture coverage present | Retained as semantic-service fallback. |
| Independent model evaluation | Unavailable | YOLO source test split already used in an earlier smoke run; no untouched independent test cohort. |
| Live PostgreSQL verification | Partial | Production `/health` returned `civic_prod`; no production data query was made. Local read-only counts were checked on `civic_db_test`; no writes or migrations occurred. |


## 10 December AI continuation

A dedicated `MultimodalFusionService` now owns category-level fusion and is
called by `AIService.analyze_report`. Its behavior is covered by the complete
backend suite. The implementation supports single modalities and model pairs,
reports uncertainty/disagreement and model availability, and avoids combining
raw uncalibrated scores. The citizen category remains authoritative. No paired
labeled real-world dataset exists to measure fusion quality.

Fresh public dataset screening did not identify a safely usable, independently
labeled multilingual complaint corpus or complete four-class detection corpus.
No new data was downloaded or model trained in this continuation. YOLO remains
two classes at most (pothole and broad litter); TFLite remains functionally
smoke-tested only; XLM-R remains trained on generated synthetic examples; E5
remains optional with an uncalibrated threshold.
