# Service Ownership Registry

> Authoritative source of truth for which team owns which service at Northwind.
> Updated when ownership changes are ratified at the weekly architecture review.

| Service | Owning team | Team lead | Since |
|---------|-------------|-----------|-------|
| auth-service | Identity | Arjun Mehta | 2022-06 |
| payments-api | Payments Platform | Priya Nair | 2024-02 |
| mobile-app | Mobile | Sam Okoro | 2023-01 |
| notifications-svc | Messaging | Tom Becker | 2023-09 |
| checkout | Commerce | Raj Iyer | 2023-03 |
| search-service | Discovery | Nina Patel | 2023-05 |
| data-pipeline | Data Platform | Marcus Reed | 2023-11 |
| gateway | Platform Infra | Lena Fischer | 2022-10 |

## Notes on recent changes

The **payments-api** moved from the Billing team to the new **Payments Platform** team
led by **Priya Nair** in February 2024. Billing was dissolved and its members folded into
Payments Platform. All payments-api on-call, code review, and architectural sign-off now go
through Priya Nair's team.

The **data-pipeline** service is owned by the **Data Platform** team led by **Marcus Reed**.
Data Platform also owns the nightly batch jobs and the warehouse sync.

If you are unsure who owns a service, this registry is the canonical answer — do not infer
ownership from commit history, since contributors are often not owners.
