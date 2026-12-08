# Functional Safety Boundaries

**SensiOS is NOT a functional safety controller.**

Nothing inside `Sensifai-BV/sensios` or `Sensifai-BV/sensios-enterprise` (nor any LLM, MCP agent, cloud control plane, or WebSocket UI) is certified to `IEC 61508` (`SIL 1–4`), `ISO 13849-1` (`PLa–PLe`), or `ISO 10218` functional safety hardware requirements.

## Three-Discipline Separation

1. **Platform Cybersecurity (`Zone 1` & `Boundary 1`):** OIDC/JWKS, TLS 1.3 mTLS, PostgreSQL 17 `FORCE RLS`, container isolation, SBOM & dependency audits.
2. **Operational Policy & Command Governance (`Zone 1` & `Zone 2`):** RBAC+ABAC intersection, operational velocity/zone bounds (`EnvelopeSafetyGuard`), single-use SHA-256 approvals, `OUTCOME_UNKNOWN` non-idempotent retry locking.
3. **Functional Safety (`Zone 3` — External Hardware):** Certified Safety PLCs, dual-channel hardwired E-stops, safety laser scanners, and torque-limiting firmware execute strictly below SensiOS `Boundary 2`.
