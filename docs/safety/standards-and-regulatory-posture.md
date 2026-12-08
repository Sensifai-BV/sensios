# Standards & Regulatory Posture

SensiOS explicitly separates **interoperability protocols** and **statutory conformity readiness helpers** from **hardware/regulatory certifications**.

| Standard / Regulation | Classification | SensiOS Relationship & Limitations |
|---|---|---|
| **`VDA 5050 v3.0.0`** | AMR/AGV Interoperability Protocol | `VDA5050v3InteropAdapter` translates steps cleanly into VDA order JSON/state structures with `safety_certified=False`. Interoperability protocol ONLY; does not certify fleet safety (`INTEROP_SAFETY_DISCLAIMER`). |
| **`ISO 21423:2026`** | Mobile Robot Fleet Management Interoperability | `ISO21423InteropAdapter` provides canonical interoperability translation (`safety_certified=False`). It is an interoperability standard, NOT a functional safety certification. |
| **`Open-RMF`** | Multi-Fleet Traffic & Door/Lift Interop | `OpenRMFInteropAdapter` translates place/task dispatch concepts (`safety_certified=False`). Live physical building elevator/door controller hardware runs are `NOT VERIFIED` here. |
| **EU Cyber Resilience Act `(EU) 2024/2847`** | Product Cybersecurity Regulation (reporting milestones Sept 2026 / full Dec 2027) | Supported operationally via CycloneDX SBOMs (`sbom/`), `pip-audit` / `npm audit`, non-root containers, fail-closed auth, and coordinated disclosure timelines in [SECURITY.md](../../SECURITY.md). Legal statutory conformity classification remains pending counsel review. |
| **EU Machinery Regulation `(EU) 2023/1230`** | Industrial Machinery Safety Regulation (effective Jan 20, 2027) | SensiOS supports OEMs/integrators with tamper-evident `PolicyDecisionLog` audit chains, mTLS, and command bounds. Software alone does **not** constitute compliant machinery without OEM physical risk assessment and Safety PLC design. |
| **ISO 10218:2025 / ISO 13849 / IEC 61508** | Industrial Robot / Functional Safety Standards | Physical Zone 3 hardware domain outside SensiOS software certification scope. |
