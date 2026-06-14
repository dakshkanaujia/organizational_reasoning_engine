# Search Service Overview

The search service powers catalogue and help-centre search across Northwind.

## Architecture (current)

- Query parsing → ranking → result assembly.
- A **Redis cache** sits in front of ranking for popular queries.
- Index rebuilds run nightly via the data-pipeline.

## Operations

- p99 latency SLA: 400ms.
- Owned by the Discovery team (Nina Patel).

This overview describes how search works today, including the fact that it uses a cache. It is
a current-state reference and does not record the decision history behind the architecture.
