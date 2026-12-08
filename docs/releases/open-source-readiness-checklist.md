# Pre-Public Open-Source Readiness Checklist

`Sensifai-BV/sensios` was created with **`private`** repository visibility and must remain `private` until **every gate below** is signed off by Sensifai B.V. leadership and legal counsel:

- [ ] **Open-Source License Sign-Off:** Formal IP counsel approval confirming `Apache-2.0` for all files in `Sensifai-BV/sensios` ([Licensing Matrix](../legal/licensing-matrix.md)).
- [ ] **LGPL-3.0 Driver Sign-Off (`psycopg` / `psycopg-binary` `3.3.10`):** Counsel confirms dynamic Python DB client usage and container bundling comply cleanly with Apache-2.0 distribution and Enterprise commercial terms.
- [ ] **Contributor Governance (`DCO` vs `CLA`):** Legal/Engineering sign-off on Developer Certificate of Origin vs Contributor License Agreement and enforcement branch protections/bots before opening external PRs.
- [ ] **Code of Conduct Ratification:** Confirm `CODE_OF_CONDUCT.md` escalation contacts and maintainer team membership (`@Sensifai-BV/maintainers` team exists in GitHub Org).
- [ ] **EU CRA & Machinery Regulatory Advice:** Counsel confirmation of commercial vs OSS boundary notices under `(EU) 2024/2847` and `(EU) 2023/1230`.
- [x] **Technical Open-Core Isolation Verified:** Zero `robotops_enterprise` imports, GPL packages (`phonemizer`/`espeak-ng`), proprietary UI code, binary weights, secrets, or local workstation paths remain in `sensios` (`scripts/check_boundaries.py` + `test_community_enterprise_boundary.py`).
- [x] **External Source Separation:** Zero files or binary weights copied from external or proprietary robotics repositories.

Only after all legal/governance checkboxes are satisfied should an Org Owner change repository visibility from `Private` to `Public` and configure GitHub Rulesets / Branch Protection on `main`.
