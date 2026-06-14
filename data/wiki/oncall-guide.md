# On-call Guide (current process)

This page documents how on-call works **today**. For the history of why it changed, see the
relevant postmortems.

## Current rotation

- Primary and secondary responders, rotating weekly.
- Handoff every Monday at 10:00 local.
- Pages route through the gateway alerting integration.

## Expectations

- Acknowledge SEV-2 within 10 minutes, SEV-1 within 5.
- Secondary responder is auto-paged if the primary does not acknowledge within 10 minutes.

## Tooling

Use the on-call dashboard to see who is currently on rotation. Swaps must be recorded before
the handoff. This guide describes the current state only and is not a record of past changes.
