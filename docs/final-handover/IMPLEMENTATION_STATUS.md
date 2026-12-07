# Implementation status

Status terms: **Implemented** means source behavior exists; **Tested** means a repository test or documented measurement exercised it; **Partial** means optional assets, narrow data scope, or integration gaps remain; **Planned / unavailable** means no verified implementation or measurement is available.

| Area | Status | Evidence / limitation |
|---|---|---|
| Flutter citizen and administrative workflows | Implemented; regression coverage present | Existing client screens and API integration. Current task did not rerun the entire app flow. |
| FastAPI report, user, civic issue and transparency services | Implemented; fixture tests present | Backend tests use in-memory SQLite, not PostgreSQL. |
| TFLite image inference | Implemented; functional smoke tested | Six-image smoke test is not accuracy evaluation; no ground-truth metric. |
| YOLO pothole detection | Partial; trained and service-inference smoke tested | One-class `pothole` checkpoint only. Test split was previously viewed; metrics are exploratory. |
| YOLO garbage, waterlogging, streetlight detection | Planned / unavailable | No corresponding labeled training classes or model. |
| XLM-RoBERTa complaint classification | Partial / unavailable at runtime | Scaffolding exists, but no verified trained local model or labeled corpus/evaluation is included. |
| Semantic duplicate matching | Partial | Optional multilingual embedding service and fallback logic/tests exist; model is opt-in/local, real labeled-pair metrics unavailable. |
| Rule-based duplicate matching | Implemented; fixture coverage present | Retained as semantic-service fallback. |
| Independent model evaluation | Unavailable | YOLO source test split already used in an earlier smoke run; no untouched independent test cohort. |
| Live PostgreSQL verification | Unverified in this handover | No database was connected. |
