# Licensing Matrix & Legal Review Gate

## Current Repository Visibility & Gate

Both `Sensifai-BV/sensios` (Community Core) and `Sensifai-BV/sensios-enterprise` (Enterprise Extensions) were bootstrapped with **`private`** visibility.

| Gate Item | Current Candidate / Artifact | Legal Status | Blocking Effect |
|---|---|---|---|
| **Community Core License** | `Apache-2.0` (`LICENSE`, workspace `pyproject.toml`) | **`BLOCKED`** — Proposed, awaiting formal Sensifai legal counsel approval | Keeps `Sensifai-BV/sensios` `private` until legal sign-off |
| **Contributor Governance (`DCO` vs `CLA`)** | Not yet adopted | **`BLOCKED`** — Awaiting Sensifai B.V. governance sign-off (`DCO` vs `CLA`) | External public PR acceptance remains gated |
| **PostgreSQL Client Driver (`psycopg` / `psycopg-binary` `3.3.10`)** | `LGPL-3.0-only` | **`IMPLEMENTED` / Disclosed** | Legal counsel must verify container image / wheel redistribution compliance for public & commercial bundles |
| **MPL-2.0 Tooling / Certs** | `certifi` (`2026.11.20`), `fqdn`, dev `mypy`/`hypothesis` | **`IMPLEMENTED` / Disclosed** | File-level weak copyleft; untouched dependency modules remain documented |
| **GPL-3.0 Isolation** | Local TTS (`phonemizer`/`espeak-ng`) excluded (`tools/creative_pipeline` not migrated) | **`VERIFIED`** | Confirmed zero GPL packages inside `sensios` or runtime Dockerfiles (`scripts/check_boundaries.py`) |
| **UI Tokens & Primitives** | Original MIT-clean Tailwind v4 tokens (`--aui-*`) + React components (`AffectPrimitives.tsx`) | **`VERIFIED`** | Zero third-party proprietary UI source or commercial fonts present |
| **Code of Conduct (`CODE_OF_CONDUCT.md`)** | Contributor Covenant v2.1 (`https://sensifai.com/en/contact`), matching `Sensifai-BV/ngsi-mcp-community` | **`IMPLEMENTED`** — Governance confirmation noted | Confirm maintainer contact & escalation owner prior to public launch |
| **Commercial Enterprise License (`LicenseRef-Sensifai-Commercial`)** | `Sensifai-BV/sensios-enterprise/LICENSE` | **`BLOCKED`** — Commercial EULA and enterprise distribution terms pending legal finalization | Enterprise repository remains `private` permanently |
| **Regulatory Legal Review** | EU CRA `(EU) 2024/2847`, EU Machinery `(EU) 2023/1230` | **`BLOCKED`** — External counsel classification pending | Software does not claim safety or statutory conformity certification |

See [Open-Source Readiness Checklist](../releases/open-source-readiness-checklist.md) and [Third-Party Components Inventory](third-party-components.md).
