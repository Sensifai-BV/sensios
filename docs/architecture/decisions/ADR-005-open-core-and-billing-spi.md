# ADR-005: Open-Core Repository Split & Billing/License SPI

- **Status:** `IMPLEMENTED` / Pre-Public Legal Gate (Pre-Public Legal Review Pending)
- **Context:** SensiOS requires both an openly usable Community Edition and commercial Self-Hosted Enterprise capabilities (`4-eyes`, Gatekeeper billing sync, Ed25519 offline `.lic.jws`, SCIM, Helm) without tainting Community licensing or gating emergency safety controls.
- **Decision:** Split codebase across `Sensifai-BV/sensios` (candidate Apache-2.0 Core, kept `private` until legal sign-off) and `Sensifai-BV/sensios-enterprise` (`LicenseRef-Sensifai-Commercial`, permanently `private`). Bind Enterprise via the `robotops.plugins` Python entry-point SPI (`BillingPort`, `OfflineLicensePort`, `ApprovalPolicyPort`) and exempt safety operations (`robot.estop`, `mission.cancel`, `mission.reconcile`, `audit.read`) from billing or quota lockouts.
- **Consequences:** Zero `robotops_enterprise` imports exist in `sensios`; safety preemption stays 100% functional even under `readonly_non_safety` billing suspension.
