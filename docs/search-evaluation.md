# Optional Azure AI Search decision note

## Decision

Defer an Azure AI Search adapter for the MVP. The current SQLite FTS5 retriever
meets the small, synthetic sample below, and there is no measured Azure Search
quality gain to justify adding a cloud dependency. Keep SQLite FTS5 as the
default so the app remains usable without an Azure Search resource.

Microsoft's current documentation also uses the name Foundry IQ (Azure AI
Search). Region support, feature availability, and prices can change, so check
the linked guidance again before a future pilot.

## Local baseline

The sample knowledge directory contains three Markdown files split into six
indexed passages. A local SQLite FTS5 run returned the expected source at rank
1 for all five supported queries and within the top three for all five. The
unsupported query returned no passages.

| Metric | Result |
|---|---:|
| Indexed passages | 6 |
| Supported queries with expected source at top 1 | 5/5 |
| Supported queries with expected source in top 3 | 5/5 |
| Unsupported query with no results | 1/1 |

The fixed query set was:

| Query | Expected source |
|---|---|
| `reset password email forgot sign-in` | `account_reset.md` |
| `locked out after too many failed attempts` | `account_reset.md` |
| `keyboard shortcuts screen reader` | `accessibility.md` |
| `refund course withdrawal graded submission` | `refunds.md` |
| `duplicate charge receipt number billing date` | `refunds.md` |
| `What is the weather today?` | No evidence |

This is a small synthetic baseline, not a broad relevance study. No Azure AI
Search service was created, so Azure quality and latency were not measured and
no Azure improvement is claimed. Revisit the decision if the corpus or query
set grows and FTS5 misses expected sources.

## Cost and keeping the MVP local

The current local search path has $0 incremental Azure Search cost. A future
Azure service adds setup and operational work; its bill depends on region,
pricing model, tier, capacity, query/indexing activity, and indexed storage.
Dedicated services bill for Search Units per hour. Serverless services bill
for Compute Units and indexed storage. Use the [Azure AI Search pricing
page](https://azure.microsoft.com/en-us/pricing/details/search/) and its
calculator for a workload-specific estimate; this note does not claim a fixed
Azure price.

To avoid Azure Search, keep `KnowledgeRetriever` backed by SQLite FTS5, do not
configure an Azure Search endpoint, and do not create a Search resource. The
standard test suite should continue to use local fixtures and must not create
or call a billable service.

## Requirements before a future pilot

- **Region:** Check the current [supported regions and feature
  matrix](https://learn.microsoft.com/en-us/azure/search/search-region-support)
  against data-residency, latency, and feature needs before provisioning.
- **Access:** Use Microsoft Entra ID and least privilege. Assign `Search Index
  Data Reader` to a query-only identity, `Search Index Data Contributor` to an
  identity that uploads documents, and `Search Service Contributor` only to
  the identity that manages index definitions. See [Azure role-based
  access](https://learn.microsoft.com/en-us/azure/search/search-security-rbac).
- **Indexing:** Define a stable unique key (for example, source path plus
  section) and searchable passage fields. A pilot can push the existing
  Markdown passages directly; an indexer requires a supported Azure data
  source. Review [index schema and ingestion
  guidance](https://learn.microsoft.com/en-us/azure/search/search-how-to-create-search-index)
  before choosing an approach.
- **Tier and cost:** Choose a pricing model only after estimating workload.
  [Dedicated and Serverless tiers](https://learn.microsoft.com/en-us/azure/search/search-sku-tier)
  have different billing and feature limits. Do not provision a paid resource
  as part of routine development or tests.
