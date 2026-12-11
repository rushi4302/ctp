# Demo handover: 11 December 2026

Branch: `demo-prep-20261211`. It was created from `a015e77` and is not pushed or merged. The academic report was not modified.

This document covers what changed on this branch, how to start the website, the demo accounts, a suggested demo route for the examiner, verified test results, and known limits. Everything marked "verified" was run on the development machine on 11 December 2026.

## 1. Starting the website (local)

All commands run from the repository root unless stated.

```bash
# 1. Database (PostgreSQL 16 in Docker, database civic_db_test)
docker start civic_postgres

# 2. Schema: should report 20261211_demo_flag (head)
cd backend && PYTHONPATH=. ../ctp_env/bin/alembic upgrade head && cd ..

# 3. Demo data (only touches records flagged as demo data; real records are preserved)
cd backend && PYTHONPATH=. ../ctp_env/bin/python scripts/seed_demo_data.py --apply --run-ai && cd ..

# 4. Backend API on http://127.0.0.1:8000 (models preload in the background, ~30 s)
cd backend && PYTHONPATH=. ../ctp_env/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 5. Frontend (second terminal)
cd frontend
flutter build web --release --dart-define=API_BASE_URL=http://127.0.0.1:8000
cd build/web && python3 -m http.server 5000 --bind 127.0.0.1
# open http://127.0.0.1:5000
```

Running the seed without `--apply` only audits and prints what it would do. The seed refuses to run against anything except the local `civic_db_test` database and refuses production settings.

### Environment variables used (names only, values are in `backend/.env`, which is git-ignored)

| Variable | Purpose |
|---|---|
| `DATABASE_URL`, `JWT_SECRET_KEY` | Existing database and auth settings (unchanged) |
| `PUBLIC_STATS_INCLUDE_DEMO_DATA=true` | Include demo-flagged records in public statistics, with a visible "DEMONSTRATION MODE" notice. Forced off when `APP_ENV=production`. |
| `AI_PRELOAD_MODELS=true` | Load AI models in a background thread at startup so the first analysis is not slow |
| `YOLO_MODEL_PATH`, `YOLO_CLASS_NAMES` | Pothole detector checkpoint (`ai/models/civic_yolov8n_pothole/best.pt`, class `pothole`) |
| `SEMANTIC_DUPLICATE_ENABLED`, `SEMANTIC_DUPLICATE_MODEL_PATH` | E5 sentence-embedding model for duplicate matching (`ai/models/multilingual-e5-small`) |
| `DEMO_ACCOUNT_PASSWORD` | Optional override for the demo account password |

Optional AI packages (`backend/requirements-ai-optional.txt`: ultralytics 8.3.0, sentence-transformers 5.7.0) are installed in `ctp_env`. Installing them changed torch to 2.7.0 and numpy to 1.26.4. Model weights and demo photos are git-ignored and exist only on this machine.

## 2. Demo accounts (fictional, local only)

| Role | E-mail |
|---|---|
| Citizen | `citizen@demo.example.com` (also `citizen2` … `citizen8`) |
| Municipal officer | `officer@demo.example.com` |
| Administrator | `admin@demo.example.com` |

These accounts are for a local demo only. The seed and E2E scripts require `DEMO_ACCOUNT_PASSWORD` to be supplied through the local environment; no password is stored in the repository. Any account at `@demo.example.com` creates records flagged as demo data.

## 3. Suggested examiner demo (about 10 minutes)

1. **Landing page → Transparency** (no login). Show the totals (reports vs. unique civic issues), resolution rate, first-response and resolution times, status/category/ageing charts, department table and hotspots. Open the Civic Health Index explainer. Select **Wagholi** (CHI 72.5 from 8 issues after a fresh seed) and then **Kothrud** (CHI withheld: only 3 issues). Point out the "DEMONSTRATION MODE" notice.
2. **Sign in as citizen.** The home grid shows complaint cards with status, "N citizens reported" and "Demo data" labels. Open the "Deep pothole at Kesnand Road junction" card ("4 citizens reported"): it shows the duplicate explanation, the advisory AI suggestion, the status timeline and comments.
3. **Report an issue (duplicate case).** Choose a photo from `backend/demo_assets/photos/` (e.g. `pothole_03.jpg`). Use **Enter coordinates** with `18.58190, 73.97816` (a few metres from the existing Kesnand Road issue), description *"Pothole at Kesnand Road junction near the bus stop is still open and very deep."*, category Pothole / road damage, then **Analyze photo with AI** and **Submit**. The confirmation dialog shows the complaint ID and that it was linked to the existing issue, with the evidence (distance, text similarity, keyword overlap). The issue now shows 5 citizen reports. This exact case is checked by the end-to-end script.
   **New-issue case.** Submit a different problem somewhere else (e.g. garbage, pin picked on the map in another area): the dialog says a new civic issue was created and why.
4. **Sign in as officer → Municipal dashboard.** Show the status counts, search (e.g. `#<issue id>`), category/locality filters and sorting. On the new issue: **Assign department** → **Update status** to In progress → **Update status** to Resolved with notes and a photo. Open the issue to show linked reports, before/after evidence, the resolution-location check and the timeline. Only valid next statuses are offered; the backend also rejects invalid transitions (HTTP 409).
5. **Back as citizen** → My reports: the complaint is Resolved and the timeline shows the department and resolution notes.
6. **Transparency** again: totals and resolved counts include the new activity.

After the demo, re-run the seed command (step 3 in section 1) to restore the demo dataset. Records created by demo accounts are removed and rebuilt; real records are left alone.

## 4. What changed on this branch

| Area | Change | Status |
|---|---|---|
| Duplicate detection | Location gate (75 m), compatible-category gate, evidence from E5 semantic similarity (≥0.86), keyword overlap (Jaccard ≥0.20), near-identical photo hash (dHash distance ≤6), and a documented rule linking within 30 m when E5 ≥0.80. Each match stores a human-readable explanation. Reports remain individual records under one civic issue. Recurrence after resolution (within 75 m / 90 days) is noted, not merged. | Complete |
| Demo-data separation | `is_demo_data` column on reports and civic issues (migration `20261211_demo_flag`, additive). Public stats exclude demo data unless the setting is on, and then show a notice. | Complete |
| AI | Confidence thresholds for TFLite (0.6) and YOLO (0.5); low-confidence results are reported as "no supported prediction" instead of a guess. Flood label maps to "Flooding / Waterlogging". Thread-safe model loading and optional startup preload. The citizen's category is always kept; AI is shown as advisory. | Complete |
| Officer workflow bug | Resolving with GPS >150 m from the issue crashed (missing `MISMATCH` status). Fixed; now flagged as a location mismatch. | Complete |
| Transparency metrics | Average first-response time, pending-age buckets, department performance, recurring issues, duplicate reports linked, top hotspots; map points include title, department and date with no reporter identity. CHI formula unchanged (0.30 resolution + 0.20 response + 0.25 severity + 0.15 pending age + 0.10 recurrence), withheld below 5 issues. | Complete |
| Demo dataset | `backend/scripts/seed_demo_data.py`: 49 fictional reports → 37 civic issues across Wagholi, Kharadi, Viman Nagar, Lohegaon, Dhanori and Kothrud; 12 duplicates linked by the real matching code and verified against the scenario (0 mismatches); control cases for different category, 120 m distance, similar text far away and recurrence; all statuses, departments, remarks and resolution evidence. | Complete |
| Website UI | Transparency dashboard with charts and CHI explainer; card grid on home; map-based location picker, locality and severity on the report form; submission result dialog with duplicate explanation; report detail with duplicate count, advisory AI card, full-date timeline; municipal dashboard with counts, search, filters, sorting, valid-transition status dialog, department picker; issue detail with linked reports list; readable app bars; UTC timestamps shown in local time; honest location-source labels (camera / device / manual pin). | Complete |
| Ward boundaries | No verified ward boundary data is available, so `ward` stays empty and statistics use locality. | Not implemented (documented) |
| Android app | Code kept; not rebuilt or tested on this branch. | Not verified |

## 5. Demo photos and provenance

`backend/demo_assets/provenance.json` and `PROVENANCE.md` record the source, author and licence of each photo: 15 pothole photos from the Roboflow civic_issues_v1 dataset (CC BY 4.0), 10 garbage photos from pLitterStreet (CC BY 4.0, Zenodo 10.5281/zenodo.8288500), and 11 Wikimedia Commons photos for waterlogging, drainage, streetlights and leakage (CC BY / BY-SA, per file). Traffic and "Other" reports use generated illustrations, and "after" images of resolved demo issues are synthetic illustrations, labelled as such in the UI. All people, addresses near landmarks and complaints are fictional.

## 6. AI models: what they can and cannot do (measured locally)

| Model | Role | Observed behaviour |
|---|---|---|
| XLM-RoBERTa (fine-tuned, 7 labels) | Text category | Correct on English and Hinglish pothole, garbage, streetlight and waterlogging sentences (scores ≈0.997). Cold load ≈27 s (hidden by preload). |
| YOLOv8n pothole detector | Pothole boxes | Detects potholes with confidence 0.28–0.95 on pothole photos; also fires at 0.34–0.40 on some litter photos, which the 0.5 threshold suppresses. Detects potholes only. |
| TFLite image classifier | Image category | Unreliable: classified a garbage photo as Flood (0.58) and a pothole photo as Flood (0.98). The 0.6 threshold and model-agreement check prevent most bad suggestions, but it should be described as experimental. |
| multilingual-e5-small | Duplicate text similarity | Paraphrase 0.87, unrelated text 0.79, near-copy 0.93; hence the 0.86 threshold plus the 30 m / 0.80 proximity rule. |

Scores are model outputs, not calibrated probabilities or accuracy figures. When the image and text models agree, no single confidence number is shown. No new accuracy metrics were produced on this branch; see `MODEL_EVALUATION_REPORT.md` for earlier evaluations.

## 7. Verified test results (11 December 2026)

| Check | Result |
|---|---|
| Backend unit/integration tests: `PYTHONPATH=backend ./ctp_env/bin/python -m pytest backend/tests -q` | 125 passed (121 before this branch) |
| Frontend: `flutter analyze` / `flutter test` | No issues / 13 of 13 passed |
| Web release build | Succeeded |
| API end-to-end check: `cd backend && PYTHONPATH=. ../ctp_env/bin/python scripts/e2e_demo_check.py` | 35 of 35 passed: logins and invalid login, AI analysis, invalid image rejected, duplicate linked with explanation, unrelated report creates new issue, validation errors, citizen and anonymous permission denials, officer assign → in progress → resolve with far GPS (flagged, no crash), invalid transition rejected, citizen history, transparency counts, CHI withheld for small localities, CHI equals weighted components, no reporter identity on public map |
| Browser (Chrome via Playwright) | Citizen chose a photo, picked the location on the map, ran AI analysis and submitted; the result dialog showed the new complaint and civic issue. Officer searched, assigned a department, moved to In progress and resolved with a photo through the dashboard; the citizen's report showed Resolved with notes. No console errors on landing, login, home, report form, report detail, my reports, map, transparency, municipal dashboard and issue detail. |
| Demo seed | 49 reports, 37 issues, 12 duplicates linked, 0 grouping mismatches; re-running is idempotent; 5 real reports and 4 real issues preserved. After a fresh seed the public totals are 54 reports, 41 civic issues and 10 resolved (demo plus the earlier real test records). |

The end-to-end check and browser tests create demo-flagged records. Re-run the seed afterwards for a clean dataset.

## 8. Known limitations and fallbacks

- If the AI models fail to load, the analysis reports them as unavailable instead of guessing (covered by `test_unavailable_models_are_reported_without_fabricating_a_result`), and submission keeps the citizen's category.
- If the E5 model is unavailable, duplicate matching falls back to keyword overlap, photo hash and the 30 m proximity rule.
- Browser geolocation may be denied; the citizen can pick the location on the map or enter coordinates, and the form labels the location as set manually.
- Address lookup uses OpenStreetMap (internet required). If it fails, coordinates are kept and the locality can be chosen from the list.
- The transparency page includes a few earlier real test records (e.g. department names typed by hand) because demo mode includes all public records.
- Nothing was deployed. Cloudflare, production settings and the `main` branch were not touched.
