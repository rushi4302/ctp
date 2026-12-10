# Project context

The AI Civic Intelligence & Transparency Platform is an existing Flutter client and FastAPI service backed by PostgreSQL. This handover records the state of the repository on branch `ai-completion` as of 7 December 2026. It summarizes source code and the evidence already present in the repository; the backend is publicly reachable on Render and health-check identity confirmed `civic_prod`; this does not establish official municipal use.

The platform supports citizen reports, image uploads, report and civic-issue workflows, administrative assignment and status updates, and public transparency views. AI capabilities are advisory and have differing completion levels; consult [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

Synthetic demonstration data must remain identified internally and must not be described as actual citizen or municipal activity. PostgreSQL test and development instructions in this handover use only `civic_db_test`; no database operation was part of this handover.

## Handover references

- [Architecture](ARCHITECTURE.md)
- [Setup and execution](SETUP_AND_EXECUTION.md)
- [Remaining tasks](REMAINING_TASKS.md)
- Existing academic materials: [`docs/black-book-ai/`](../black-book-ai/) and [`docs/research-paper/`](../research-paper/).


For current production observations, the two issue/dashboard addendum, AI model availability, and handover branch details, see [CLAUDE_PROJECT_HANDOVER.md](CLAUDE_PROJECT_HANDOVER.md).