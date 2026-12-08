import type {
  CanonicalRobot,
  EstopState,
  MiddlewareKind,
  MissionState,
  RiskClass,
} from "../../../packages/contracts/ts/contracts";

export type { CanonicalRobot, EstopState, MiddlewareKind, MissionState, RiskClass };

export interface EditionMeta {
  edition: "community" | "enterprise";
  environment: string;
  contract_version: string;
  persistence: "postgresql" | "memory";
  billing_enabled: boolean;
  offline_license_enabled: boolean;
  installation_id: string;
  oidc_issuer: string;
  oidc_audience: string;
  deployment_mode?: "self_hosted" | "sensifai_hosted";
  browser_sign_in?: boolean;
  marketplace_url?: string | null;
}

export interface AuthConfig {
  browser_sign_in: boolean;
  provider: "sensifai" | "oidc";
  provider_name: string;
  login_url: string | null;
  bearer_tokens: boolean;
  dev_sandbox: boolean;
  deployment_mode: "self_hosted" | "sensifai_hosted";
}

export interface AuthMe {
  authenticated: boolean;
  sign_in: AuthConfig;
  user?: { subject: string; email: string | null; name: string | null; issuer: string };
  organizations?: { org_id: string; display_name: string; role: string }[];
  active_org_id?: string | null;
  session_expires_at?: string;
}

export interface SubscriptionInfo {
  deployment_mode: "self_hosted" | "sensifai_hosted";
  has_subscription: boolean | null;
  billing_state: string;
  reason?: string;
  marketplace_url: string | null;
  gatekeeper_configured?: boolean;
  subscription: {
    org_id: string;
    billing_owner: string;
    status: string;
    subscription_id: string | null;
    price_model: { id: string | null; name: string | null; model_type: string | null };
    plan_code: string | null;
    currency: string | null;
    current_period_start: string | null;
    current_period_end: string | null;
    trial_end: string | null;
    cancel_at_period_end: boolean;
    canceled_at: string | null;
    wallet_depleted: boolean;
    as_of: string | null;
    checked_at: string | null;
  } | null;
}

export interface OrgSummary {
  org_id: string;
  slug: string;
  display_name: string;
  edition: "community" | "enterprise";
  status: string;
}

export interface WorkspaceSummary {
  workspace_id: string;
  org_id: string;
  slug: string;
  kind: "prod" | "stg" | "sim";
  display_name: string;
}

export interface SiteSummary {
  site_id: string;
  org_id: string;
  workspace_id: string;
  name: string;
  timezone: string;
}

export interface OrgMemberSummary {
  org_id: string;
  user_id: string;
  email: string;
  role: string;
  status: string;
}

export interface TeamSummary {
  team_id: string;
  org_id: string;
  name: string;
  description: string;
}

export interface AgentSummary {
  agent_id: string;
  org_id: string;
  delegated_user_id: string;
  display_name: string;
  role_scope: string;
  allowed_workspace_ids: string[];
  allowed_site_ids: string[];
  allowed_capabilities: string[];
  max_risk_class: RiskClass;
  revoked: boolean;
}

export interface MissionApiRecord {
  mission_id: string;
  org_id: string;
  workspace_id: string;
  site_id: string;
  robot_id: string;
  idempotency_key: string;
  state: MissionState;
  risk_class: RiskClass;
  created_by: string;
  fencing_token: number | null;
  step_correlation_id: string | null;
  reconciliation_required: boolean;
  approval: {
    approval_id: string;
    nonce: string;
    payload_sha256: string;
    status: string;
    expires_at: string;
  } | null;
  evidence: {
    terminal_state: MissionState;
    failure_reason?: string | null;
    fencing_token: number;
    reconciled_after_token: number | null;
    postcondition_verified: boolean;
    observed_pose?: number[] | null;
    mcap_artifact_uri?: string | null;
    mcap_sha256?: string | null;
    audit_hash_tail: string;
    recorded_at?: string;
  } | null;
  audit_hash_tail: string;
  updated_at: string;
}

export interface AuditEntrySummary {
  decision_id: string;
  occurred_at: string;
  trace_id: string;
  robot_id: string;
  decision: "ALLOW" | "DENY";
  entry_sha256: string;
  prev_audit_sha256: string;
  action: {
    capability: string;
    mode: string;
    risk_class: RiskClass;
  };
}

export interface TelemetryArtifactSummary {
  artifact_id: string;
  org_id: string;
  workspace_id: string;
  site_id: string;
  robot_id: string;
  mission_id: string | null;
  object_key: string;
  storage_uri: string;
  sha256: string;
  size_bytes: number;
  message_count: number;
  topic: string;
  created_at: string;
}

export interface SimRunSummary {
  run_id: string;
  org_id: string;
  robot_id: string;
  scenario_id: string;
  passed: boolean;
  steps_executed: number;
  sim_time_s: number;
  final_pose: number[];
  mcap_artifact_uri: string | null;
  mcap_sha256: string | null;
  created_at: string;
}

export interface GatewaySummary {
  gateway_id: string;
  org_id: string;
  site_id: string;
  spiffe_uri: string;
  status: string;
  last_sync_at: string | null;
  last_events_count: number;
}

export interface DiagnosticsSummary {
  org_id: string;
  edition: string;
  environment: string;
  persistence: {
    mode: string;
    role?: string;
    rolsuper?: boolean;
    rolbypassrls?: boolean;
    rls_enforced?: boolean;
  };
  telemetry_archive: string;
  robot_count: number;
  online_robots: number;
  gateway_count: number;
  audit_chain_valid: boolean;
  audit_entries: number;
}

export interface EntitlementSummary {
  org_id: string;
  edition: "community" | "enterprise";
  installation_id: string;
  billing_enabled: boolean;
  billing_state: string;
  deployment_mode?: "self_hosted" | "sensifai_hosted";
  subscription?: SubscriptionInfo | null;
  four_eyes_enforced: boolean;
  offline_license_enabled: boolean;
  offline_license: Record<string, unknown> | null;
  safety_exempt_actions: string[];
  quotas: {
    orgs_limit: number | null;
    workspaces: { used: number; limit: number | null };
    robots: { used: number; limit: number | null };
    users: { used: number; limit: number | null };
    retention_days: number;
  };
  features: {
    community_core: boolean;
    four_eyes_approval: boolean;
    scim_2_0: boolean;
    ed25519_offline_license: boolean;
    gatekeeper_billing: boolean;
  };
}

export class RobotOpsApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export class RobotOpsClient {
  private token = "";

  setToken(token: string) {
    this.token = token;
  }

  hasToken() {
    return this.token.length > 0;
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const headers = new Headers(init?.headers);
    if (this.token) {
      headers.set("Authorization", `Bearer ${this.token}`);
    }
    if (init?.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const resp = await fetch(path, { ...init, headers });
    if (resp.status === 204) {
      return undefined as T;
    }
    const text = await resp.text();
    const parsed = text ? (JSON.parse(text) as Record<string, unknown>) : {};
    if (!resp.ok) {
      const errObj = parsed.error as { code?: string; message?: string } | undefined;
      const detailObj =
        typeof parsed.detail === "object" && parsed.detail !== null
          ? (parsed.detail as { code?: string; message?: string })
          : undefined;
      throw new RobotOpsApiError(
        resp.status,
        errObj?.code ?? detailObj?.code ?? `HTTP_${resp.status}`,
        errObj?.message ??
          detailObj?.message ??
          (typeof parsed.detail === "string" ? parsed.detail : resp.statusText)
      );
    }
    return parsed as T;
  }

  async bootstrapSandbox(
    role: "owner" | "operator" | "reviewer" | "viewer" = "owner",
    orgId = "org-alpha"
  ): Promise<{
    access_token: string;
    org_id: string;
    workspace_id: string;
  }> {
    const res = await this.request<{
      access_token: string;
      org_id: string;
      workspace_id: string;
    }>(
      `/api/v1/dev/sandbox-token?role=${encodeURIComponent(role)}&org_id=${encodeURIComponent(orgId)}`
    );
    this.setToken(res.access_token);
    return res;
  }

  async loginWithOidcPassword(params: {
    tokenEndpoint: string;
    clientId: string;
    username: string;
    password: string;
  }): Promise<string> {
    const body = new URLSearchParams({
      grant_type: "password",
      client_id: params.clientId,
      username: params.username,
      password: params.password,
    });
    const resp = await fetch(params.tokenEndpoint, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString(),
    });
    const data = (await resp.json()) as { access_token?: string; error_description?: string };
    if (!resp.ok || !data.access_token) {
      throw new RobotOpsApiError(
        resp.status,
        "OIDC_LOGIN_FAILED",
        data.error_description ?? "OIDC authentication failed"
      );
    }
    this.setToken(data.access_token);
    return data.access_token;
  }

  /** Browser sign-in: the server owns the session (HttpOnly cookie); no token in the page. */
  getAuthConfig() {
    return this.request<AuthConfig>("/api/v1/auth/config");
  }

  getMe() {
    return this.request<AuthMe>("/api/v1/auth/me");
  }

  async logout(): Promise<string | null> {
    const res = await this.request<{ logged_out: boolean; end_session_url: string | null }>(
      "/api/v1/auth/logout",
      { method: "POST" }
    );
    return res.end_session_url;
  }

  getSubscription(orgId: string, refresh = false) {
    return this.request<SubscriptionInfo>(
      `/api/v1/orgs/${orgId}/subscription${refresh ? "?refresh=true" : ""}`
    );
  }

  setBillingOwner(orgId: string, userId: string) {
    return this.request<SubscriptionInfo>(`/api/v1/orgs/${orgId}/subscription/billing-owner`, {
      method: "PUT",
      body: JSON.stringify({ user_id: userId }),
    });
  }

  getEditionMeta() {
    return this.request<EditionMeta>("/api/v1/meta/edition");
  }

  listOrgs() {
    return this.request<OrgSummary[]>("/api/v1/orgs");
  }

  createOrg(body: {
    org_id: string;
    slug: string;
    display_name: string;
    owner_user_id: string;
    owner_email: string;
  }) {
    return this.request<OrgSummary>("/api/v1/orgs", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  getOrg(orgId: string) {
    return this.request<OrgSummary>(`/api/v1/orgs/${orgId}`);
  }

  listWorkspaces(orgId: string) {
    return this.request<WorkspaceSummary[]>(`/api/v1/orgs/${orgId}/workspaces`);
  }

  createWorkspace(
    orgId: string,
    body: { workspace_id: string; slug: string; kind: "prod" | "stg" | "sim"; display_name: string }
  ) {
    return this.request<WorkspaceSummary>(`/api/v1/orgs/${orgId}/workspaces`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  listSites(orgId: string, workspaceId?: string) {
    const q = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    return this.request<SiteSummary[]>(`/api/v1/orgs/${orgId}/sites${q}`);
  }

  createSite(orgId: string, body: { site_id: string; workspace_id: string; name: string }) {
    return this.request<SiteSummary>(`/api/v1/orgs/${orgId}/sites`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  listMembers(orgId: string) {
    return this.request<OrgMemberSummary[]>(`/api/v1/orgs/${orgId}/members`);
  }

  addMember(orgId: string, body: { user_id?: string; email: string; role: string; invite?: boolean }) {
    return this.request<OrgMemberSummary>(`/api/v1/orgs/${orgId}/members`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  updateMemberRole(orgId: string, userId: string, role: string) {
    return this.request<OrgMemberSummary>(`/api/v1/orgs/${orgId}/members/${userId}`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    });
  }

  removeMember(orgId: string, userId: string) {
    return this.request<void>(`/api/v1/orgs/${orgId}/members/${userId}`, {
      method: "DELETE",
    });
  }

  listTeams(orgId: string) {
    return this.request<TeamSummary[]>(`/api/v1/orgs/${orgId}/teams`);
  }

  createTeam(orgId: string, body: { team_id: string; name: string; description: string }) {
    return this.request<TeamSummary>(`/api/v1/orgs/${orgId}/teams`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  addTeamMember(orgId: string, teamId: string, userId: string) {
    return this.request<{ team_id: string; org_id: string; user_id: string }>(
      `/api/v1/orgs/${orgId}/teams/${teamId}/members`,
      {
        method: "POST",
        body: JSON.stringify({ user_id: userId }),
      }
    );
  }

  listAgents(orgId: string) {
    return this.request<AgentSummary[]>(`/api/v1/orgs/${orgId}/agents`);
  }

  registerAgent(
    orgId: string,
    body: {
      agent_id: string;
      delegated_user_id: string;
      display_name: string;
      role_scope: string;
      allowed_workspace_ids: string[];
      allowed_site_ids: string[];
      allowed_capabilities: string[];
      max_risk_class: RiskClass;
    }
  ) {
    return this.request<AgentSummary>(`/api/v1/orgs/${orgId}/agents`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  revokeAgent(orgId: string, agentId: string) {
    return this.request<AgentSummary>(`/api/v1/orgs/${orgId}/agents/${agentId}/revoke`, {
      method: "POST",
    });
  }

  listRobots(orgId: string, workspaceId?: string) {
    const q = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    return this.request<CanonicalRobot[]>(`/api/v1/orgs/${orgId}/robots${q}`);
  }

  registerRobot(orgId: string, robot: Record<string, unknown>, adapterUrl?: string) {
    const q = adapterUrl ? `?adapter_url=${encodeURIComponent(adapterUrl)}` : "";
    return this.request<CanonicalRobot>(`/api/v1/orgs/${orgId}/robots${q}`, {
      method: "POST",
      body: JSON.stringify(robot),
    });
  }

  probeRobot(orgId: string, robotId: string) {
    return this.request<{
      reachable: boolean;
      error?: string;
      robot: CanonicalRobot;
      health: Record<string, unknown>;
    }>(`/api/v1/orgs/${orgId}/robots/${robotId}/probe`, { method: "POST" });
  }

  updateRobotAdapterEndpoint(orgId: string, robotId: string, adapterUrl: string) {
    return this.request<{ robot_id: string; adapter_url: string }>(
      `/api/v1/orgs/${orgId}/robots/${robotId}/adapter-endpoint`,
      {
        method: "PUT",
        body: JSON.stringify({ adapter_url: adapterUrl }),
      }
    );
  }

  estopRobot(orgId: string, robotId: string) {
    return this.request<CanonicalRobot>(`/api/v1/orgs/${orgId}/robots/${robotId}/estop`, {
      method: "POST",
    });
  }

  clearEstopRobot(orgId: string, robotId: string) {
    return this.request<CanonicalRobot>(
      `/api/v1/orgs/${orgId}/robots/${robotId}/estop/clear`,
      { method: "POST" }
    );
  }

  listMissions(orgId: string, workspaceId?: string) {
    const q = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
    return this.request<MissionApiRecord[]>(`/api/v1/orgs/${orgId}/missions${q}`);
  }

  createMission(
    orgId: string,
    payload: {
      missionId: string;
      robotId: string;
      workspaceId: string;
      siteId: string;
      linearMps: number;
      riskClass: RiskClass;
      requireFourEyes?: boolean;
    }
  ) {
    return this.request<MissionApiRecord>(`/api/v1/orgs/${orgId}/missions`, {
      method: "POST",
      body: JSON.stringify({
        risk_class: payload.riskClass,
        require_four_eyes: payload.requireFourEyes ?? false,
        spec: {
          mission_id: payload.missionId,
          idempotency_key: `ui-${payload.missionId}`,
          org_id: orgId,
          workspace_id: payload.workspaceId,
          site_id: payload.siteId,
          robot_id: payload.robotId,
          steps: [
            {
              step_id: "s1",
              capability_id: "nav.navigate_to_pose@1.0.0",
              params: { linear_mps: payload.linearMps, x_m: 1.5 },
              idempotent: false,
              mux_cmd_topic: "/kb_teleop/cmd_vel",
            },
          ],
        },
      }),
    });
  }

  approveMission(orgId: string, missionId: string, decision: "approve" | "reject") {
    return this.request<MissionApiRecord>(
      `/api/v1/orgs/${orgId}/missions/${missionId}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ decision }),
      }
    );
  }

  dispatchMission(orgId: string, missionId: string) {
    return this.request<MissionApiRecord>(
      `/api/v1/orgs/${orgId}/missions/${missionId}/dispatch`,
      { method: "POST" }
    );
  }

  cancelMission(orgId: string, missionId: string, reason: string) {
    return this.request<MissionApiRecord>(
      `/api/v1/orgs/${orgId}/missions/${missionId}/cancel`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      }
    );
  }

  reconcileMission(
    orgId: string,
    missionId: string,
    resolution: "succeeded" | "failed" | "cancelled",
    note: string
  ) {
    return this.request<MissionApiRecord>(
      `/api/v1/orgs/${orgId}/missions/${missionId}/reconcile`,
      {
        method: "POST",
        body: JSON.stringify({ resolution, note }),
      }
    );
  }

  getMissionEvidence(orgId: string, missionId: string) {
    return this.request<{
      mission_id: string;
      state: MissionState;
      evidence: MissionApiRecord["evidence"];
      telemetry_artifacts: TelemetryArtifactSummary[];
      mcap_frames: Record<string, unknown>[];
    }>(`/api/v1/orgs/${orgId}/missions/${missionId}/evidence`);
  }

  listTelemetry(orgId: string) {
    return this.request<TelemetryArtifactSummary[]>(`/api/v1/orgs/${orgId}/telemetry`);
  }

  recordTelemetry(
    orgId: string,
    body: {
      workspace_id: string;
      site_id: string;
      robot_id: string;
      topic: string;
      records: Record<string, unknown>[];
    }
  ) {
    return this.request<TelemetryArtifactSummary>(`/api/v1/orgs/${orgId}/telemetry/record`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  readTelemetryMessages(orgId: string, artifactId: string) {
    return this.request<{
      artifact: TelemetryArtifactSummary;
      messages: Record<string, unknown>[];
    }>(`/api/v1/orgs/${orgId}/telemetry/${artifactId}/messages`);
  }

  listSimRuns(orgId: string) {
    return this.request<SimRunSummary[]>(`/api/v1/orgs/${orgId}/sim/runs`);
  }

  runSimScenario(
    orgId: string,
    body: {
      scenario_id: string;
      robot_id: string;
      workspace_id: string;
      site_id: string;
      target_x_m: number;
      target_y_m: number;
      linear_speed_mps: number;
    }
  ) {
    return this.request<SimRunSummary>(`/api/v1/orgs/${orgId}/sim/runs`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  validateWeights(orgId: string, filename: string, contentBase64: string) {
    return this.request<{ valid: boolean; filename: string; header_keys: string[] }>(
      `/api/v1/orgs/${orgId}/sim/validate-weights`,
      {
        method: "POST",
        body: JSON.stringify({ filename, content_base64: contentBase64 }),
      }
    );
  }

  listGateways(orgId: string) {
    return this.request<GatewaySummary[]>(`/api/v1/orgs/${orgId}/edge/gateways`);
  }

  getDiagnostics(orgId: string) {
    return this.request<DiagnosticsSummary>(`/api/v1/orgs/${orgId}/diagnostics`);
  }

  listAudit(orgId: string) {
    return this.request<AuditEntrySummary[]>(`/api/v1/orgs/${orgId}/audit`);
  }

  verifyAudit(orgId: string) {
    return this.request<{ org_id: string; chain_valid: boolean; count: number }>(
      `/api/v1/orgs/${orgId}/audit/verify`
    );
  }

  getEnterpriseStatus(orgId: string) {
    return this.request<{
      org_id: string;
      edition: string;
      installation_id: string;
      four_eyes_enforced: boolean;
      billing_state: string;
      offline_license: Record<string, unknown> | null;
    }>(`/api/v1/orgs/${orgId}/enterprise/status`);
  }

  getEntitlements(orgId: string) {
    return this.request<EntitlementSummary>(`/api/v1/orgs/${orgId}/entitlements`);
  }

  installEnterpriseLicense(orgId: string, licenseJws: string) {
    return this.request<Record<string, unknown>>(`/api/v1/orgs/${orgId}/enterprise/license`, {
      method: "POST",
      body: JSON.stringify({ license_jws: licenseJws }),
    });
  }
}

export const apiClient = new RobotOpsClient();
