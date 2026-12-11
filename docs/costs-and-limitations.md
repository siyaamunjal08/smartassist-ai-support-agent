# Costs and limitations

This document records the verified MVP limits and cost guidance for SmartAssist AI. It avoids fixed cost promises because Azure pricing, credits, and eligibility can change.

## Cost guidance

The MVP is designed to keep day-to-day development local wherever possible:

- Streamlit, FastAPI, and SQLite run locally.
- Retrieval uses local SQLite FTS5 for the MVP.
- Evaluation tests use synthetic fixtures and mocked behavior.

Azure model calls can still incur usage charges. Before enabling live model testing or broader deployment, review the current official pricing pages:

- Azure OpenAI pricing: https://azure.microsoft.com/en-us/pricing/details/azure-openai/
- Azure AI Search pricing: https://azure.microsoft.com/en-us/pricing/details/search/
- Azure for Students: https://azure.microsoft.com/en-us/pricing/offers/ms-azr-0170p/

Student credits, free offers, and eligibility vary by subscription and region. Do not assume a fixed amount of credit or that a particular service is covered.

## Verified MVP limitations

The repository documents the following MVP boundaries:

- **Local-only escalation queue:** unresolved cases are stored locally for later review. The app does not contact a real support team.
- **No customer authentication:** the MVP does not implement sign-in for end users.
- **Synthetic data only:** sample knowledge documents, fixture data, and demo records are synthetic.
- **SQLite persistence:** the application uses a local SQLite database and is not a managed multi-user backend.
- **Bounded history:** only a limited recent conversation history is loaded into the model context.
- **Allowlisted tools only:** the model can call only the registered Python functions.
- **No arbitrary SQL:** SQL stays inside the repository/service layer.
- **No secrets in source:** `.env` files, credentials, and database files stay out of Git.

## What the app does not promise

- It does not promise a real support-system handoff.
- It does not promise production-grade scaling.
- It does not promise live Azure availability in standard tests.
- It does not promise a specific monthly or per-request cost.

## Recommended review points

Before a live demo, confirm:

1. The Foundry project endpoint and deployment name are set locally.
2. The developer identity has the correct Foundry role.
3. The SQLite path points to a writable local location.
4. The repository’s ignore rules still cover local data and secrets.

## Related docs

- `docs/azure-setup.md` for Azure roles and configuration.
- `docs/evaluation.md` for the offline harness.
- `README.md` for the beginner setup flow.
