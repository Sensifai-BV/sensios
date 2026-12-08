# Enterprise Plugin SPI (`robotops.plugins`)

SensiOS decouples proprietary Enterprise extensions cleanly from Apache-2.0 Candidate Core through standard Python entry points and typed `Protocol` ports.

## Entry-Point Discovery Mechanism

In [services/control_api/src/robotops/api/app.py](../../services/control_api/src/robotops/api/app.py), `_load_enterprise_components()` queries:

```python
eps = [ep for ep in entry_points(group="robotops.plugins") if ep.name == "enterprise"]
if not eps:
    raise RuntimeError(
        "ROBOTOPS_EDITION=enterprise requires an installed 'enterprise' edition plugin"
    )
plugin_fn = eps[0].load()
billing_port, license_port, scim_dir = plugin_fn(settings=settings, policy=policy)
```

## Ports Bound by the Enterprise Plugin

Defined in [services/control_api/src/robotops/ports/interfaces.py](../../services/control_api/src/robotops/ports/interfaces.py):

1. **`ApprovalPolicyPort`:** Overrides Community's default `CommunityDefaultApprovalPolicy` via `policy.set_approval_policy(...)` (used in Enterprise to enforce `creator_id != approver_id` 4-eyes separation).
2. **`BillingPort`:** `enqueue_usage_event(...)` and `get_entitlement_state(org_id=...)` (`"active" | "grace" | "readonly_non_safety"`), evaluated on non-safety admin routes while leaving `SAFETY_EXEMPT_ACTIONS` unblocked.
3. **`OfflineLicensePort`:** `build_challenge(...)` and `verify_license(license_jws=..., expected_installation_id=...)` verifying Ed25519 `.lic.jws` bundles cleanly offline.
4. **SCIM Directory Callback (`scim_directory`):** Implements `.apply_scim_user_payload(org_id=..., scim_user=...) -> OrgMembershipRecord` invoked by `POST /api/v1/orgs/{org_id}/enterprise/scim/users`.

## Behavior in Community-Only Environments

- Setting `ROBOTOPS_EDITION=community` (default) skips plugin discovery completely and enforces `CommunityQuotaEvaluator` while returning HTTP `403` (`EditionRequiredError`) on `/api/v1/orgs/{org_id}/enterprise/*` routes.
- Attempting `ROBOTOPS_EDITION=enterprise` without installing `Sensifai-BV/sensios-enterprise` fails closed immediately with `RuntimeError`. Verified by `test_enterprise_edition_fails_closed_when_enterprise_plugin_absent` in [tests/integration/test_release_candidate_hardening.py](../../tests/integration/test_release_candidate_hardening.py).
