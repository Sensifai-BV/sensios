# MCP Gateway & AI Agent Governance

SensiOS treats the Model Context Protocol (MCP) as a strictly governed operational interface built on the official Python `mcp==2.3.0` SDK ([services/control_api/src/robotops/mcp/](../../services/control_api/src/robotops/mcp/)).

## Transports & Auth Model (`VERIFIED`)

- **Stateless Streamable HTTP (`create_mcp_http_app`):** Exposed at `/mcp` (`stateless_http=True`, `json_response=True`), wired to `RobotOpsTokenVerifier` validating JWT tokens via `OIDCJWKSVerifier` (`iss`, `aud`, `validate_token_resource=True`), plus `TransportSecuritySettings` DNS-rebinding allowlist.
- **STDIO (`stdio_server.py`):** Launches via `robotops mcp --transport stdio`, scoped explicitly to `--org-id` (`ROBOTOPS_ORG_ID`) and defaulting strictly to `read_only=True` unless `--read-write` is explicitly supplied.

## Guardrails Enforced on Every Tool Call

1. **`read-only` Default:** Mutation calls (`propose_mission`, `start_sim_validation`) fail closed with `PermissionDeniedError` when `read_only=True`.
2. **Intersection Scope (`assert_agent_org_and_scope`):** AI Agent principals cannot exceed their declared `role_scope`, `allowed_workspace_ids`, `allowed_site_ids`, or `allowed_capabilities`.
3. **Human Approval Mandatory for Actuation:** `propose_mission` transitions only to `PENDING_APPROVAL` with a single-use SHA-256 `approval_digest_sha256`; MCP agents cannot directly execute unapproved actuation.
4. **Telemetry Prompt-Injection Sanitization (`guardrails.py`):** `sanitize_payload_dict()` strips/tags untrusted robot string fields before returning JSON tool outputs to LLMs.
5. **Safety-Exempt Emergency Controls:** `trigger_emergency_stop` and `cancel_mission` remain callable for authorized principals even when commercial/quota limits are tight.
6. **Zero Unbounded Raw Topic Publishing:** No raw `/publish_any_topic` tool exists; `params` referencing `/cmd_vel` bypasses are rejected by `enforce_mcp_mutation_guard`.
