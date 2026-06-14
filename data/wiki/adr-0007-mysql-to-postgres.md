# ADR-0007: Migrate the primary datastore from MySQL to PostgreSQL

- **Status:** Accepted
- **Date:** 2024-01-18
- **Decision owner / approver:** Marcus Reed (Staff Engineer, Data Platform)
- **Reviewers:** Priya Nair, Lena Fischer
- **Approved at:** Q1 Architecture Review

## Context

Several services were hitting limits with MySQL: weak support for partial indexes, painful
JSON querying, and replication behaviour that complicated our reporting workloads. The Data
Platform team proposed standardising on PostgreSQL.

## Decision

We will migrate the primary transactional datastore from MySQL to PostgreSQL. The migration
is **approved and signed off by Marcus Reed** as the accountable Staff Engineer. This ADR is
the authoritative record of that approval — the move was not decided in a pull request or a
Slack thread, it was ratified here at the Q1 Architecture Review.

## Consequences

- Migration tickets are tracked under the DB- prefix (see DB-301).
- Commits implementing the migration reference **ADR-0007** in their messages.
- Rollback plan: keep MySQL read replicas warm for two sprints.
