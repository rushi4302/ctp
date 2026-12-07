# Test results and measurement evidence

This file distinguishes earlier recorded test results from verification in the handover task. No database connection, migration, or model training was run while preparing these documents.

## Recorded results

- The existing Black Book test report records **89 passed** backend tests with **6 warnings**, run 7 December 2026 against the in-memory SQLite fixture. See `docs/black-book-ai/TEST_CASES_AND_RESULTS.md`. These are not PostgreSQL verification results.
- `backend/tests/test_ai.py` includes TFLite smoke and YOLO loader/response tests. The test suite uses mocked YOLO loader behavior; actual checkpoint inference is separately recorded in `ai/reports/pothole_service_inference_smoke.json`.
- `backend/tests/test_semantic_duplicates.py` exercises duplicate policy using controlled encoders; no real embedding model quality metric is established.
- `ai/reports/pothole_training_results.csv` is the source for epoch losses. `ai/reports/pothole_training_metrics.json` records the earlier source-test evaluation values. The split had previously been viewed and is not independent.

## Commands for repeatable checks

From repository root, if the existing `ctp_env` is available:

```sh
PYTHONPATH=backend ctp_env/bin/python -m pytest backend/tests -q
```

This test configuration uses in-memory SQLite as shown in `backend/tests/conftest.py`. Do not point tests or local development at `civic_db`. For a PostgreSQL development run, first confirm the effective `DATABASE_URL` names only `civic_db_test`.

The handover task itself ran no tests; any new test result must be reported with its actual command and output.
