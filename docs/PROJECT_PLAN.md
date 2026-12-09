# SmartAssist AI — Project Plan

> **Status:** Planning approved. Application code has not started. This document is the source of truth for the MVP architecture, phases, issue dependencies, and completion checks.

## 1. Project overview

SmartAssist AI is an individual student portfolio project: an intelligent customer-support agent using a model deployed in Microsoft Foundry (Azure OpenAI), a Python backend, grounded retrieval, tool calling, SQLite persistence, and a Streamlit interface.

The project should demonstrate a real agent workflow. The model can request named functions; application code validates and runs those functions, then gives their results back to the model. Python owns all database and ticket actions. The MVP uses synthetic support data and a local escalation queue. It does not contact a real support team and has no customer authentication.

### Objectives

- Answer customer questions using a deployed Foundry model.
- Retrieve and cite relevant support-document passages.
- Create support tickets and retrieve their status through validated tools.
- Persist conversations and resume them by conversation ID.
- Record unresolved cases for a human queue and describe that state honestly.
- Evaluate retrieval, citations, tool behavior, answer relevance, factual support, and safe abstention.

### Definition of done

A local user can ask a grounded question, see its sources, create or check a ticket, continue a saved conversation, and request human help. Core behavior has automated tests, the evaluation set gives repeatable results without Azure credentials, and the README explains setup, limits, and costs. Features are not marked complete until implemented and tested.

## 2. Technology decisions

- **Python 3.11 or newer:** broad library support and beginner-friendly tooling.
- **Microsoft Foundry + Azure OpenAI:** host the model deployment and expose it to the app through a Foundry project endpoint.
- **Azure AI Projects Python SDK and Azure Identity:** use Entra ID authentication and the project client to obtain an authenticated OpenAI client for the Responses API. Microsoft’s current Python SDK reference documents this client path and Python 3.10+ support: [Azure AI Projects Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/ai-projects-readme?view=azure-python).
- **Responses API function calling:** the model can request application-defined tools; the Python backend validates and dispatches them. See [Responses API](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/responses) and [function calling](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/function-calling?tabs=python).
- **FastAPI + Streamlit:** FastAPI provides REST endpoints; Streamlit is the customer-facing demo UI.
- **SQLite:** local persistence with Python’s standard sqlite3 module.
- **SQLite FTS5 for MVP retrieval:** search a small Markdown knowledge base without introducing a paid cloud search dependency.
- **pytest + ruff:** automated behavior checks and a consistent lint command.

Keep Azure SDK calls in one adapter and retrieval behind an interface. This limits the effect of SDK changes and makes a later Azure AI Search experiment replaceable.

## 3. Architecture and request flow

Components:

1. Streamlit sends chat messages and ticket lookups to FastAPI using JSON over REST.
2. FastAPI loads recent messages from SQLite and calls the agent orchestrator.
3. The orchestrator calls the Foundry Responses API with conversation context and an allowlist of tool definitions.
4. If the model requests knowledge search, Python queries the SQLite FTS5 index. If it requests a ticket action, Python validates the arguments and calls the ticket service.
5. Tool results are returned to the model. The model writes the final answer with source references when evidence was retrieved.
6. FastAPI stores user/assistant messages and ticket/escalation state in SQLite and returns the answer, citations, and any ticket reference to Streamlit.

Planned REST routes:

- POST /api/v1/chat
- GET /api/v1/tickets/{ticket_id}
- POST /api/v1/tickets (optional direct ticket creation)
- GET /api/v1/health

Planned tools:

- search_knowledge — read-only retrieval that returns passages and source metadata.
- create_ticket — validated, explicit ticket creation through the Python service.
- get_ticket_status — lookup by ticket ID.
- escalate_to_human — add a case to the local human-support queue.

The model must not execute arbitrary Python or SQL. It may not claim that a human was contacted; the MVP only stores a local queue item. If retrieved evidence is weak or absent, the agent should ask a clarifying question or abstain instead of inventing company policy.

## 4. Data and safety boundaries

SQLite tables are planned for demo users, conversations, messages, tickets, and escalation status. Use generated IDs and synthetic example data. Store only bounded conversation history in each model request. Keep API keys, tokens, and real customer data out of source, tests, logs, and GitHub.

Local configuration should use an ignored .env file plus a placeholder .env.example. Prefer Azure CLI sign-in with DefaultAzureCredential so no long-lived model key is needed in the project. Local database files, virtual environments, caches, and secrets must be ignored by Git.

The MVP has no sign-in or real support queue. It is a local demonstration, not a production customer-support system. SQLite is adequate for a single-user demo; a hosted multi-user deployment would need a managed database and authentication.

## 5. GitHub phases and milestones

| Phase | Outcome | Issues | Milestone |
|---|---|---|---|
| 1. Foundation | Python scaffold, shared contracts, configuration, SQLite persistence | #1–#2 | [Phase 1 — Foundation](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/1) |
| 2. Foundry and Knowledge | Model adapter, sample documents, grounded retrieval/tool loop | #3–#5 | [Phase 2 — Foundry and Knowledge](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/2) |
| 3. Support Actions | Ticket service, ticket tools, local human escalation | #6–#7 | [Phase 3 — Support Actions](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/3) |
| 4. Product Interface | REST API, persisted history, Streamlit UI | #8–#9 | [Phase 4 — Product Interface](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/4) |
| 5. Quality and Release | Evaluation set, CI, Azure setup and final documentation | #10–#11 | [Phase 5 — Quality and Release](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/5) |
| 6. Optional Search Upgrade | Decide whether Azure AI Search improves the MVP | #12 | [Phase 6 — Optional Search Upgrade](https://github.com/siyaamunjal08/smartassist-ai-support-agent/milestone/6) |

## 6. Issue plan

Every issue body in GitHub contains a task checklist, acceptance criteria, priority, suggested labels, dependencies, implementation order, and tests. Keep changes within the issue’s scope, preserve documented contracts, and run pytest -q and ruff check . before opening a pull request.

### Phase 1 — Foundation

1. [#1 Scaffold the Python project and define shared contracts](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/1) — **P1; no dependencies.** Create the package, development config, safe environment placeholders, API shapes, Copilot instructions, and PowerShell setup notes. Accept when a clean checkout installs, missing configuration is explained, and model/API configuration tests pass.
2. [#2 Add SQLite schema and persistence repositories](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/2) — **P1; depends on #1.** Add repeatable schema setup and repositories for demo users, conversations, ordered messages, and tickets. Accept when create/read/update and reopen-persistence tests pass against temporary databases.

### Phase 2 — Foundry and Knowledge

3. [#3 Connect the backend to the Foundry model deployment](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/3) — **P1; depends on #1.** Add the Azure Identity/Foundry client adapter and Responses API call. Mock the client in standard tests; document the separate live smoke test. No Azure credentials or billable calls in CI.
4. [#4 Index and search sample support documents](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/4) — **P1; depends on #1.** Add synthetic Markdown FAQs, repeatable SQLite FTS5 indexing, a retriever interface, ranked passages, and citation metadata. Test known queries, repeated indexing, metadata, and no-match results.
5. [#5 Build agent orchestration and grounded response flow](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/5) — **P1; depends on #3 and #4.** Implement the allowlisted search tool loop, citation-aware context, no-evidence behavior, malformed-input handling, and tool-call limit. Test with mocked model and retrieval responses.

### Phase 3 — Support Actions

6. [#6 Implement ticket creation and status lookup services](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/6) — **P1; depends on #2.** Add validated ticket creation, generated IDs, allowed status transitions, duplicate handling, and safe status summaries. Test through temporary SQLite.
7. [#7 Add ticket tools and human escalation workflow](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/7) — **P1; depends on #5 and #6.** Connect ticket/status/escalation tools to the agent. Require user intent, ask for missing fields, and store unresolved cases in a local queue. Test with mocks; no external notification calls.

### Phase 4 — Product Interface

8. [#8 Expose chat, ticket, and history REST endpoints](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/8) — **P1; depends on #2 and #7.** Add FastAPI chat, ticket-status, and health routes; persist messages and load bounded history. Test validation, resumed conversations, storage, and errors using a fake agent.
9. [#9 Build the Streamlit customer support interface](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/9) — **P1; depends on #8.** Add chat, citation display, ticket status, and explicit escalation UI using the REST API. Test API-client behavior with mocks and document a manual UI checklist. Keep Azure credentials in the backend.

### Phase 5 — Quality and Release

10. [#10 Add an evaluation set and response reliability checks](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/10) — **P1; depends on #4, #5, and #7.** Add reviewed questions with expected sources/actions and deterministic retrieval, citation, tool, and abstention checks. Include human review for relevance, correctness, and factual support.
11. [#11 Add CI, Azure setup guide, and final project documentation](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/11) — **P1; depends on #1–#10.** Add GitHub Actions for lint/tests and beginner setup, Azure RBAC/configuration, cost, security, limitations, and demo documentation. Verify from a clean PowerShell environment.

### Phase 6 — Optional Search Upgrade

12. [#12 Evaluate an optional Azure AI Search retriever adapter](https://github.com/siyaamunjal08/smartassist-ai-support-agent/issues/12) — **P3; depends on #4 and #10.** Compare quality and cost against FTS5. Document an adopt/defer decision. The MVP must continue working without an Azure Search resource; any adapter must pass the same retriever contract tests.

## 7. Recommended implementation order

Work sequentially at first to keep changes small and reduce conflicts: #1, #2, #3, #4, #5, #6, #7, #8, #9, #10, #11. Issue #12 is optional and follows evaluation of the working MVP. Do not assign a dependent issue to a coding agent until its prerequisites are merged.

Each pull request should explain what changed, show the relevant test output, and state any Azure live checks that were not run. Review generated code before merging; GitHub Copilot should not merge changes automatically.

At repository setup time, Copilot was not present in the issue assignee picker, so no issue was assigned. Recheck agent availability and repository policy before the first implementation issue. If enabled later, assign only the next ready issue and provide the same architecture, file-boundary, test, and secret-handling requirements.

## 8. Azure setup and cost plan

Before live model tests, create an Azure subscription, Microsoft Foundry project, and model deployment. Confirm model/region availability, quota, and the Foundry project role for the student account. Store the project endpoint and deployment name in local environment variables. Use Azure CLI sign-in and Entra ID authentication where possible.

Start with local development and SQLite FTS5. Azure model calls can incur usage charges, so check current [Azure OpenAI pricing](https://azure.microsoft.com/en-us/pricing/details/azure-openai/) and set a budget alert. Azure Search is optional; consult [Foundry IQ/Azure AI Search pricing](https://azure.microsoft.com/en-us/pricing/details/search/) before creating a service. The current documentation describes free and paid options, but free-tier limits and offer terms can change. Eligible students can check [Azure for Students](https://azure.microsoft.com/en-us/pricing/offers/ms-azr-0170p/); do not assume every model or service is covered by credits.

## 9. Evaluation plan

Maintain a small reviewed dataset with user question, expected source(s), expected action, and expected safe outcome. Report retrieval hit rate at k, citation coverage, expected vs. actual tool calls, unsupported-answer handling, and a human rubric for relevance, factual correctness, and reliability. Use deterministic tests wherever possible. A model-as-judge can be an optional aid, not ground truth.

## 10. Risks and mitigations

- **SDK and API changes:** isolate Foundry calls in one adapter and follow current Microsoft docs.
- **Unsupported model claims:** ground answers in retrieved passages and abstain when evidence is missing.
- **Unsafe tool behavior:** use strict allowlists, validate inputs, and keep all SQL in Python repositories.
- **Privacy:** synthetic data only, ignored local credentials, bounded conversation history, no secret logging.
- **Cost:** keep retrieval local for the MVP, use small test volumes, set Azure budget alerts, and check pricing before enabling services.
- **Scaling:** document SQLite and local escalation limits; migrate only after the MVP is evaluated.
- **Agent conflicts:** assign one issue at a time and review every pull request.

## 11. Current project state

The public repository contains the README, six phase milestones, and twelve planned issues. Application code has not been implemented. This plan and the issue tracker are the roadmap for future work.
