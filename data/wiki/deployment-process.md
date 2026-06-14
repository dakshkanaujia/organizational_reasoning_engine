# Deployment Process

How code reaches production at Northwind.

## Pipeline

1. Merge to `main` triggers CI.
2. Green CI builds an artifact and deploys to staging.
3. A manual promotion gate deploys to production.
4. Deployments are announced in `#deploys`.

## Holds and freezes

A deployment can be **held** at the promotion gate if a dependency is unverified, if a release
freeze is active, or at the owning team's discretion. Holds are announced in `#deploys`.

## Rollbacks

Use `make rollback SERVICE=<name>` to revert to the previous artifact. Rollbacks are also
announced in `#deploys`.

This page describes the general process. Specific holds and their reasons are recorded in the
relevant tickets and `#deploys` threads, not here.
