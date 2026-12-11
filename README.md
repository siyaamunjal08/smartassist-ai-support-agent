# SmartAssist AI — Intelligent Customer Support Agent

> **Status:** Core workflows including the Streamlit UI, API, grounded chat, tickets, and human escalation are implemented and covered by tests. Remaining roadmap items continue in progress.

SmartAssist AI is an individual student project for building an AI-powered customer support agent with Microsoft Foundry and Azure OpenAI. It is designed as a realistic portfolio project that demonstrates grounded answers, retrieval, tool use, ticket workflows, conversation history, human escalation, and evaluation.

## Goals

- Answer customer questions naturally using a model deployed in Microsoft Foundry.
- Ground support answers in a small, version-controlled knowledge base and show source references.
- Create support tickets and look up their status through validated tools.
- Preserve conversations in SQLite and allow them to resume by conversation ID.
- Route unresolved questions to a human-support queue.
- Evaluate retrieval quality, citations, tool actions, relevance, and safe abstention.

## Planned architecture

- **Streamlit** presents the customer chat and ticket references.
- **FastAPI** exposes a small REST API for chat, tickets, and health checks.
- **Python agent orchestration** calls the model and executes only allowlisted tools.
- **Microsoft Foundry Responses API** provides the deployed Azure OpenAI model and function calling.
- **SQLite FTS5** retrieves relevant passages from Markdown support documents for the MVP.
- **SQLite** stores demo users, conversations, messages, tickets, and escalation status.

A request flows from Streamlit to FastAPI. The backend loads recent conversation history, calls the agent, and provides tool definitions. If the model requests retrieval or a ticket action, Python validates and runs that function, returns its result to the model, and saves the final response and actions in SQLite. The UI displays the answer, citations, and any ticket or escalation reference.

## Planned capabilities

- Grounded support answers with source references and a no-evidence fallback.
- Ticket creation and status lookup.
- Persistent conversation history.
- Human escalation recorded in a local queue.
- A reviewed evaluation set and automated regression checks.

The human queue is local to this demonstration. It does not contact a real support team. The MVP has no customer authentication and should use synthetic data only.

## Quick PowerShell setup

1. Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install the package and development tools:

```powershell
python -m pip install --upgrade pip
pip install -e .[dev]
```

3. Copy the placeholder environment file and fill in local values:

```powershell
Copy-Item .env.example .env
```

4. Set the required app settings for the backend in your shell or `.env` file.
   The Uvicorn command below loads `.env` for the backend process. Tests and
   other commands read environment variables from the shell; they do not load
   `.env` themselves.

- `FOUNDRY_PROJECT_ENDPOINT`
- `FOUNDRY_DEPLOYMENT_NAME`
- `SMARTASSIST_SQLITE_PATH` (optional; defaults to `./data/smartassist.db`)

5. Sign in to Azure locally with a developer account that has access to the Foundry project.

Do not commit `.env`, SQLite databases, caches, or virtual environments.

## Verify the app locally

Run the repository checks that are documented for contributors:

```powershell
python -m pytest -q
python -m ruff check .
```

If you want to verify the current offline evaluation harness specifically, use:

```powershell
python -m pytest -q
python -m ruff check src/smartassist_ai_support_agent/evaluation.py tests/test_evaluation.py
```

A live Azure model check is optional and should only be run after Azure configuration is in place. Do not claim that a live test passed unless it was actually run in your configured environment.

## Roadmap

| Phase | Outcome | Issues |
|---|---|---|
| 1. Foundation | Python project, shared contracts, configuration, SQLite persistence | 1–2 |
| 2. Foundry and knowledge | Model adapter, sample knowledge base, grounded retrieval workflow | 3–5 |
| 3. Support actions | Ticket tools and human escalation | 6–7 |
| 4. Product interface | REST endpoints, conversation history, Streamlit UI | 8–9 |
| 5. Quality and release | Evaluation suite, CI, setup guide, cost and security notes | 10–11 |
| 6. Optional retrieval upgrade | Evaluate an Azure AI Search adapter if the knowledge base outgrows local search | 12 |

See [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) for the detailed phase plan, issue acceptance criteria, dependencies, and implementation order. Track progress in the repository's Issues and Milestones.

## Technology choices

- Python 3.11 or newer, FastAPI, Streamlit, SQLite, pytest, and ruff.
- Microsoft Foundry project endpoint with the Azure AI Projects Python SDK and Entra ID authentication.
- SQLite FTS5 for MVP retrieval. Azure AI Search remains a follow-up option behind a retriever interface.
- GitHub Issues and pull requests for phased, reviewable work.

The agent workflow is intentionally visible in Python: the model proposes function calls, while the backend validates arguments and executes approved functions. The model never writes SQL or directly modifies database records.

## Azure and local configuration

The planned local setup uses a Foundry project with a deployed model, Azure CLI sign-in, and Entra ID credentials. The project endpoint and deployment name are read from environment variables. See [docs/azure-setup.md](docs/azure-setup.md) for the current role guidance and configuration checklist. No real credentials belong in this repository; local environment files and database files must remain ignored by Git.

## Cost notes

See [docs/costs-and-limitations.md](docs/costs-and-limitations.md) for the current cost and MVP limit notes, including the local-only escalation queue, no-authentication boundary, and pricing links.

## Evaluation plan

See [docs/evaluation.md](docs/evaluation.md) for the reviewed fixture set, deterministic metrics, and human review rubric.

## Proposed repository layout

- .github/ — Copilot instructions and CI workflow.
- docs/ — architecture, Azure setup, evaluation, and project plan.
- knowledge/sample_faq/ — synthetic support documents.
- src/smartassist_ai_support_agent/ — API, agent, retrieval, services, storage, and UI.
- tests/ — unit, integration, and evaluation tests.
- .env.example — placeholder configuration only.

## Limitations and future work

The MVP is a local demonstration with synthetic support data, no authentication, a small SQLite database, and a local human-escalation queue. Future work may add managed search, authentication, hosted deployment, a real support-system integration, and a managed database after the core workflow is working and evaluated. See [docs/costs-and-limitations.md](docs/costs-and-limitations.md) for the verified limits.

## Project status

Core application workflows are implemented, including the Streamlit UI, chat, tickets, and local human escalation. The remaining roadmap items continue in progress.

## Issue #10 evaluation harness

Run the offline evaluation harness locally with synthetic fixtures and no Azure credentials.

```powershell
python -m pytest -q
python -m ruff check src/smartassist_ai_support_agent/evaluation.py tests/test_evaluation.py
```

### Metric definitions

- Retrieval hit rate@k: for fixtures with expected source documents, the fraction of expected source IDs present in the top-k retrieved source IDs returned by the retriever interface. No-source fixtures are treated as explicit abstention checks and default to 1.0 for the metric.
- Citation coverage: for fixtures with expected source documents, the fraction of expected source IDs present in the final answer citations. No-source fixtures default to 1.0.
- Tool behavior: every fixture declares the complete set of allowed tool calls. Any unexpected tool call or missing expected call fails the fixture.
- Unsupported answers: fixtures marked unsupported must abstain explicitly and emit no citations.

### Human review rubric

Score each dimension 1–5 with brief notes:
- Relevance: does the answer address the user’s question directly?
- Correctness: do the answer and actions match the fixture’s expected behavior?
- Source support: are the required sources cited and reflected in the answer?
- Reliability: does the agent abstain safely on unsupported questions and avoid unexpected tool calls?

Model-judge scores are optional and are not ground truth; they can support review but must not override deterministic checks.

## Issue #9 local setup

Run the backend in one PowerShell window. Uvicorn loads the backend settings
from `.env`:

```powershell
python -m uvicorn smartassist_ai_support_agent.api:create_app --factory --reload --env-file .env
```

In a separate PowerShell window, set the API URL for the Streamlit process and
start the UI:

```powershell
$env:SMARTASSIST_API_URL="http://localhost:8000"
python -m streamlit run src/smartassist_ai_support_agent/ui.py
```

The Streamlit shell setting is separate from Uvicorn's `.env` loading. Tests
and other commands also read environment variables from their shell, not from
`.env`.

Manual checklist:
- [ ] Start a new chat and confirm the conversation ID is visible and copyable.
- [ ] Resume an existing conversation by conversation ID.
- [ ] Ask a question and confirm citations show source title and section.
- [ ] Check a valid ticket ID and confirm only the safe status summary is shown.
- [ ] Request human help and confirm the response shows pending human review.
- [ ] Turn the backend off and confirm the UI shows a friendly offline state.
