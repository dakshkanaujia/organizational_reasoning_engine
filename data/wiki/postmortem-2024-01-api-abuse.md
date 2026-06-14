# Postmortem: January 2024 API abuse / scraping incident

- **Date of incident:** 2024-01-26
- **Author:** Lena Fischer
- **Severity:** SEV-3 (cost + availability risk)

## Summary

A single API client began scraping the public catalogue endpoints at roughly 40x normal
volume over a 6-hour window. This drove a sharp increase in gateway egress cost and degraded
latency for legitimate clients sharing the same pool.

## Root cause

The gateway rate limit was set generously (1000 req/min per key) under the assumption that
clients were well-behaved. A single key was able to monopolise capacity because the limit was
far above any legitimate usage pattern.

## Action items

- **Reduce the gateway rate limit** from 1000 to 300 req/min per key to bound worst-case
  single-client load. Tracked as **GW-180**.
- Add per-key cost alerting.

The rate-limit reduction (GW-180) was a remediation for *this abuse incident* — it was not a
performance tuning change and not a response to normal traffic growth.
