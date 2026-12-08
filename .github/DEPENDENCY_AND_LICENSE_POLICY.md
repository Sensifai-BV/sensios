# Dependency and License Policy — SensiOS Community Core

1. **Repository Scope:** `Sensifai-BV/sensios` contains only Community Core components intended for open-source distribution (candidate `Apache-2.0`; repository stays `private` pending formal legal/IP sign-off on open-source licensing and contributor governance).
2. **Forbidden in Community Source & Runtime:**
   - Proprietary code from `Sensifai-BV/sensios-enterprise`.
   - GPL-3.0 / AGPL-3.0 runtime dependencies (for example `phonemizer`, `espeak-ng`, `MinIO CE`, `Garage`, `Zitadel`).
   - Binary model weights (`.pt`, `.pth`, `.safetensors`, `.onnx`, `.ort`, `.gguf`) or non-cleared font binaries.
   - Live `.env` files, private keys, or internal workstation paths.
3. **Weak-Copyleft & Third-Party Transparency:**
   - `psycopg` and `psycopg-binary` (`3.3.10`) are `LGPL-3.0-only` PostgreSQL client libraries listed explicitly in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
   - `certifi`, `fqdn`, and dev tool `mypy`/`hypothesis` use `MPL-2.0`.
   - Any net-new dependency must undergo license compatibility verification and `pip-audit` / `npm audit --omit=dev` review before merge.
4. **Automated Enforcement:** `scripts/check_boundaries.py` and `tests/unit/test_community_enterprise_boundary.py` fail CI immediately if Enterprise coupling, prohibited tokens, secrets, or contract drift are detected.

5. **Permanent Information Hygiene:** Unpublished internal planning directories, working research archives, conversation transcripts, notes, secrets, and local workstation paths must never be committed and are blocked automatically by `scripts/check_boundaries.py`.
