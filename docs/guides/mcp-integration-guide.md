# MCP Integration Guide (Streamable HTTP & STDIO)

SensiOS implements MCP server tooling on `mcp==2.3.0` (`MCPServer`) supporting both authenticated Streamable HTTP and STDIO local execution.

## 1. Local STDIO Server (Read-Only by Default)

```bash
.venv/bin/robotops mcp --transport stdio
# Or directly with explicit org scope:
.venv/bin/robotops-mcp-stdio --org-id org-alpha
# Enable mission staging/validation writes (mutations still enforce human SHA-256 approvals):
.venv/bin/robotops-mcp-stdio --org-id org-alpha --read-write
```

## 2. Authenticated Streamable HTTP (`/mcp`)

`create_mcp_http_app()` ([gateway.py](../../services/control_api/src/robotops/mcp/gateway.py)) exposes stateless JSON-RPC (`/mcp`, `stateless_http=True`, `json_response=True`) protected by `OIDCJWKSVerifier` + `RobotOpsTokenVerifier` (`validate_token_resource=True`) and `TransportSecuritySettings` host protection.

See [MCP Tools & Auth Reference](../reference/mcp-tools-reference.md) for all 8 implemented tools and OAuth verification rules verified in `tests/integration/test_mcp_gateway_http_and_stdio.py`.
