# ADR-0011: Add a caching layer to the search service

- **Status:** Accepted
- **Date:** 2024-02-08
- **Decision owner:** Nina Patel (Discovery)
- **Approved at:** Q1 Architecture Review

## Context

During a traffic spike on 2024-02-05 the search service p99 latency breached the 400ms SLA,
peaking at 1.8s. Investigation (SRCH-60) showed the service was recomputing identical ranking
results for popular queries on every request, with no reuse.

## Decision

Introduce a read-through cache (Redis) in front of the ranking computation, keyed by the
normalised query. This was a **remediation for the SLA breach**, not a new product feature.

## Consequences

- Popular-query latency drops to sub-50ms on cache hit.
- Cache invalidation on index rebuild.
- Tracked under SRCH-60. Commits reference **ADR-0011**.

The cache exists *because* the SLA was breached under load — that is the reason it was added,
even though day-to-day the service now simply "uses a cache".
