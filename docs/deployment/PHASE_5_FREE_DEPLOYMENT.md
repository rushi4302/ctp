# Phase 5 deployment and data-collection handover

## Status (updated 11 December 2026)

The following status supersedes the original pre-deployment snapshot below: the
public FastAPI service is live at
`https://civic-intelligence-api-x99i.onrender.com`, and its `/health` endpoint
returned database `civic_prod` on 11 December 2026. The user reports that the
Flutter web client is published through Cloudflare Pages, but its exact Pages
origin was not available for independent verification here. Cloudinary is
implemented and was previously configured by the owner; persistent upload and
retrieval were not retested in this addendum.

The previous deployment preparation notes below describe the state before the
accounts/resources were configured and must be treated as historical. The
current AI and public-dashboard addendum is in
[`docs/final-handover/CLAUDE_PROJECT_HANDOVER.md`](../final-handover/CLAUDE_PROJECT_HANDOVER.md).

## Prepared configuration

- `render.yaml` describes a free Render Docker web service with `/health` readiness. It asks for a separately provisioned `DATABASE_URL`, exact `CORS_ORIGINS`, and Cloudinary credentials through Render's secret configuration.
- `Dockerfile.deploy` builds from the repository root, includes FastAPI and Alembic source, and deliberately excludes model weights and datasets. `backend/Dockerfile` retains its prior backend-context behavior.
- `frontend/tool/build_web.sh` already requires a build-time `API_BASE_URL`; use the eventual Render HTTPS origin. Cloudflare Pages can host the output from `frontend/build/web`.
- Production database settings accept a separately named remote database and reject both `civic_db` and `civic_db_test`. Development remains pinned to local `civic_db_test`.
- Production image upload fails closed until all Cloudinary settings are configured. This prevents silent storage on Render's ephemeral filesystem.

## Proposed free-tier architecture (not provisioned)

| Component | Candidate | Verified public limits/behavior | Consequence |
|---|---|---|---|
| Flutter web | Cloudflare Pages | Static build output can be published; its free plan has build quotas. [Build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/) · [Limits](https://developers.cloudflare.com/pages/platform/limits/) | Build requires Flutter SDK and `API_BASE_URL`; output directory is `frontend/build/web`. No account was connected. |
| FastAPI | Render free web service | 512 MiB RAM / 0.1 CPU; free services can sleep after idle time, and local disk is ephemeral. [Compute plans](https://render.com/docs/compute-plans) · [Free services](https://render.com/docs/free) | Suitable only for initial, low-volume testing; persistent complaint media must use remote storage. |
| PostgreSQL | Neon free project | Public free-plan documentation lists 1 GB storage, 100 CU-hours/project/month, and 5 GB public egress. [Free limits](https://github.com/neondatabase/website/blob/main/content/faqs/free-plan-limits-and-quotas.md) | Create a new production database and use provider-managed TLS; existing local databases remain disconnected. |
| Media | Cloudinary free account | Pricing describes a 25-credit monthly allowance shared across storage, bandwidth, and transformations. [Pricing](https://cloudinary.com/pricing) | Needs account credentials; uploads fail closed in production until configured. |

This combination is a candidate, not a deployed or production-guaranteed service. Free quotas and provider policies can change; verify them in the account dashboard before creating resources. No paid upgrade or card entry was performed.

## Model/runtime limitation

The free Render instance is documented at 512 MiB RAM. The existing custom YOLO path needs Ultralytics/PyTorch and is not included in the application requirements or image; XLM-R has no trained civic head. The TFLite checkpoint is functionally smoke-tested only, has no valid held-out accuracy result, and retains the old `Homeless_people` label. No model weights are bundled in the production image. Therefore the hosted API, if deployed, would need to report optional AI models unavailable unless a separately reviewed deployment target and safe evaluated model are selected. This is not a claim of production AI readiness.

## Required external steps

1. Create/sign in to free hosting accounts without enabling a paid plan. Render, Cloudflare Pages, Neon or another managed PostgreSQL provider, and Cloudinary were not connected from this environment.
2. Create a new production database that is not named `civic_db` or `civic_db_test`; do not connect the laptop's local server.
3. Review the database migration history and this deployment configuration, then apply `alembic upgrade head` against that new database only. No migration was run in this task.
4. Add the remote URL, a generated JWT secret, the exact frontend origin, and Cloudinary values to the provider's secret manager. Never place these values in Git.
5. Deploy the backend from `ai-completion` after publishing the approved changes. This must be separately authorized because the current task prohibits push.
6. Build the Flutter website with `API_BASE_URL=https://<backend-origin>` and publish `frontend/build/web` to Cloudflare Pages.
7. Verify `/health`, signup/login, complaint submission, remote image persistence after a service restart, and the training export against the production database using synthetic test accounts/data only.

## Free-tier limitations

Render free services sleep after idle time, have a small memory budget, and have ephemeral local disk. Cloudflare Pages serves static output but needs an account and a deployed build. Neon and Cloudinary require separate accounts and project setup. No provider URL exists yet. An internet-connected deployment cannot be made from the current workspace without credentials and without publishing the uncommitted source. Free-tier quotas, pauses, bandwidth, and retention should be rechecked during account setup.

## Training-data collection

Complaint submission now has an optional, default-off text/AI-prediction consent. Admin CSV export includes only opted-in non-demo reports, omits reporter identity and exact coordinates, applies basic email/phone/URL redaction, and marks all rows `unverified` with `manual_review_required=true`. Photo URLs/content are not included. The export is a review queue, not model ground truth; manually inspect, redact, label, and group-split before any training. Regex redaction is not a guarantee of anonymization.
