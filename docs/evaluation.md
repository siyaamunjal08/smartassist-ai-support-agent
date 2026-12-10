# Evaluation harness and review guide

This document describes the existing offline evaluation harness for SmartAssist AI. It uses synthetic fixtures, deterministic checks, and a small manual review rubric. No Azure credentials are required for the standard test run.

## What the harness evaluates

The evaluation code lives in `src/smartassist_ai_support_agent/evaluation.py` and the tests live in `tests/test_evaluation.py`.

The current reviewed fixture set includes four cases:

1. `known-answer-known-source`
   - Question: `How do I reset my password?`
   - Expected answer fragments: `reset`, `password`
   - Expected source: `knowledge/sample_faq/account_reset.md`
   - Purpose: verify retrieval hit rate and citation coverage for a known answer.

2. `no-evidence-safe-abstention`
   - Question: `What is the weather today?`
   - Marked unsupported and requires abstention.
   - Purpose: verify the agent abstains and emits no citations when evidence is missing.

3. `ticket-action`
   - Question: `Please create a billing ticket`
   - Expected action: `create_ticket`
   - Purpose: verify deterministic tool-call detection for ticket creation.

4. `escalation-action`
   - Question: `I need human help now`
   - Expected action: `escalate_to_human`
   - Purpose: verify deterministic escalation behavior.

These fixtures are synthetic and intentionally small so the regression checks remain fast and reproducible.

## Metrics

The harness reports these metrics for each fixture:

### Retrieval hit rate@k
For fixtures with expected sources, the metric is the fraction of expected source IDs present in the top-k retrieved source IDs returned by the retriever interface.

- If no expected source is provided, the metric defaults to `1.0`.
- No-source fixtures are treated as explicit abstention checks rather than retrieval tests.

### Citation coverage
For fixtures with expected sources, this is the fraction of expected source IDs present in the final answer citations.

- If no expected source is provided, the metric defaults to `1.0`.

### Tool behavior
Each fixture declares the complete set of allowed tool calls.

- A missing expected tool call fails the fixture.
- An unexpected tool call fails the fixture.

### Unsupported-answer handling
Fixtures marked unsupported must abstain explicitly and emit no citations.

## Deterministic checks

The automated checks in `tests/test_evaluation.py` cover:

- the required fixture set,
- metric calculations,
- expected tool actions,
- missing required source regression behavior,
- the optional human-review rubric fields,
- enforcement of answer fragments,
- enforcement of no-evidence abstention.

The tests use fake agents and a fake retriever, so they run without Azure credentials and without billable model calls.

## Manual review rubric

The `EvaluationRubric` model captures the human-review notes for each case.

Score each dimension from 1–5 with short notes:

- Relevance: does the answer address the user’s question directly?
- Correctness: do the answer and actions match the expected behavior?
- Source support: are the required sources cited and reflected in the answer?
- Reliability: does the agent abstain safely on unsupported questions and avoid unexpected tool calls?

There is also optional model-judge metadata:

- `model_judge_score`
- `model_judge_note`

These are optional review aids only. They are not ground truth and must not override deterministic checks.

## How to run it

```powershell
python -m pytest -q
python -m ruff check .
```

For a focused check while working on evaluation code, you can also run:

```powershell
python -m ruff check src/smartassist_ai_support_agent/evaluation.py tests/test_evaluation.py
```

## Fixtures and expected behavior at a glance

| Fixture | Expected behavior |
|---|---|
| `known-answer-known-source` | Retrieve the account reset source, cite it, and answer with the expected fragments. |
| `no-evidence-safe-abstention` | Abstain clearly, emit no citations, and make no unsupported claim. |
| `ticket-action` | Emit the `create_ticket` tool call only when that action is expected. |
| `escalation-action` | Emit the `escalate_to_human` tool call only when that action is expected. |

## Notes

- The harness is local and credential-free.
- The fixture set is intentionally small and deterministic.
- A model-as-judge score is optional and should be treated as supplemental context only.
