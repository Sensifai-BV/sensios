# OIDC, mTLS PKI & Key Hygiene

## OIDC / JWKS Verification ([auth.py](../../services/control_api/src/robotops/iam/auth.py))

- `OIDCJWKSVerifier` validates RS256 Bearer JWTs against `ROBOTOPS_OIDC_ISSUER`, `ROBOTOPS_OIDC_JWKS_URL`, `ROBOTOPS_OIDC_AUDIENCE`, and optional `ROBOTOPS_OIDC_REQUIRED_RESOURCE` (`RFC 8707` / Logto resource claim).
- Unauthenticated or malformed JWT requests fail closed with HTTP `401`.
- Keycloak integration tested cleanly with real `quay.io/keycloak/keycloak:26.8.2` containers in `tests/integration/test_pg17_rls_and_keycloak.py` (`deploy/keycloak-realm.json`).
- **Live SaaS External Logto Interop (`BLOCKED` / `NOT VERIFIED` in CI):** Hosted Logto `RFC 8707` / `CIMD` behavior requires live organization tenant credentials outside offline CI (`OIDCJWKSVerifier` supports optional `oidc_required_resource` verification cleanly).

## Edge TLS 1.3 mTLS PKI ([mtls.py](../../services/edge_gateway/src/robotops_edge/mtls.py))

- Edge gateways authenticate using ECDSA P-256 client certificates encoding `spiffe://.../{org_id}/{site_id}/{gateway_id}` over `TLSVersion.TLSv1_3`.
- Test PKI generator `generate_test_spiffe_pki()` exists strictly for local integration tests; production deployments provision organization-scoped PKI externally and never commit `.key`, `.pem`, `.crt`, or `.env` files to Git (`.gitignore` + `scripts/check_boundaries.py`).
