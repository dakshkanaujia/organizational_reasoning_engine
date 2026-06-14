# Postmortem: December 2023 overnight incident (delayed response)

- **Date of incident:** 2023-12-19, 02:40 UTC
- **Author:** Lena Fischer
- **Severity:** SEV-2

## Summary

A gateway degradation began at 02:40 UTC. The single overnight on-call engineer was paged but
did not acknowledge for 38 minutes because they were also covering a second unrelated service
and missed the page. Time-to-acknowledge breached our SEV-2 target of 10 minutes.

## Root cause

The overnight rotation assigned **one** engineer to cover multiple services simultaneously.
There was no secondary responder, so a single missed page meant nobody else was notified.

## Action items

- **Recommendation: move to dual coverage overnight** — a primary and a secondary responder,
  so a missed page escalates to a second person automatically. Tracked as **OPS-150**.
- Add an auto-escalation rule after 10 minutes unacknowledged.

This postmortem is the reason the on-call rotation was changed in January (see OPS-150). The
rotation change was a direct consequence of this incident, not a routine schedule update.
