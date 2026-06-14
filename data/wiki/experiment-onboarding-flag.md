# Experiment readout: new-onboarding feature flag (EXP-12)

- **Experiment:** EXP-12 — "new-onboarding" guided signup flow
- **Owner:** Elena Cruz (Growth)
- **Window:** 2024-03-01 to 2024-03-21
- **Decision:** Roll back

## Hypothesis

The new guided onboarding flow would increase signup completion versus the classic single-page
form.

## Result

The new flow **increased signup drop-off** by 6.2 percentage points (statistically significant,
p < 0.01). Most of the loss occurred on the third step, where users were asked to connect an
external account before finishing.

## Decision

Roll back the `new-onboarding` feature flag to the classic flow. Tracked as **GROW-45**.

The rollback was caused by the experiment result in **EXP-12** — drop-off went up, not down.
It was not rolled back for a bug or an outage; the readout numbers are the reason.
