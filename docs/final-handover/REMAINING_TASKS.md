# Remaining tasks

1. Acquire compatible, licensed street-level datasets and human-reviewed annotations for garbage, waterlogging, and streetlight; then train and evaluate a four-class detector with provenance-grouped splits.
2. Collect a fresh, untouched pothole test cohort with capture/source groups and evaluate once after model selection. Current test metrics are exploratory.
3. Review Ultralytics license obligations and dataset attribution before redistributing the checkpoint or application.
4. Obtain an appropriately licensed, independently sourced, human-labeled multilingual civic complaint corpus; map labels to platform categories and evaluate the existing local XLM-R classifier without using the synthetic training set as evidence of real-world quality. The current checkpoint was trained only on generated synthetic examples.
5. Install and verify the optional multilingual embedding model, curate labeled duplicate/non-duplicate pairs, calibrate threshold on development pairs, and measure once on a held-out set.
6. Run an end-to-end FastAPI complaint submission with the custom checkpoint in a properly isolated environment; verify outage fallbacks and citizen-selected category authority.
7. Run the current backend test suite, Flutter analysis/tests/build, and device/browser smoke tests from the handover commit; record actual results.
8. Verify PostgreSQL connectivity and any migrations only against `civic_db_test`; no live database result is asserted here.
9. Complete institutional and author placeholders, final PDF layout/citation review, and paper submission requirements.
