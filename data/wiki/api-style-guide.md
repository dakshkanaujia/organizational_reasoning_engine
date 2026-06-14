# API Style Guide

Conventions for building and consuming Northwind HTTP APIs.

## Rate limits (current values)

The gateway currently enforces **300 requests per minute per API key**. Clients that exceed
this receive a `429` with a `Retry-After` header. Batch endpoints have a separate, lower limit.

## Versioning

- URL-based versioning (`/v1`, `/v2`).
- Breaking changes require a new major version and a migration note.

## Pagination & errors

- Cursor-based pagination on all list endpoints.
- Standard error envelope: `{ "error": { "code", "message" } }`.

This guide documents the current contract. It does not explain *why* any particular limit or
value was chosen — see incident postmortems for that history.
