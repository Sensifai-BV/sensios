import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import {
  AffectBadge,
  AffectButton,
  AffectCard,
} from "./components/affect/AffectPrimitives";
import {
  apiClient,
  type AgentSummary,
  type AuditEntrySummary,
  type CanonicalRobot,
  type DiagnosticsSummary,
  type EditionMeta,
  type EntitlementSummary,
  type GatewaySummary,
  type MiddlewareKind,
  type MissionApiRecord,
  type OrgMemberSummary,
  type OrgSummary,
  type RiskClass,
  type SimRunSummary,
  type SiteSummary,
  type TeamSummary,
  type TelemetryArtifactSummary,
  type WorkspaceSummary,
} from "./lib/api";
import { DocsPage } from "./pages/DocsPage";
import { LandingPage } from "./pages/LandingPage";
import { MissionsAndApprovalsPage, SitesAndRobotsPage } from "./pages/OperationalPages";
import {
  AgentsDiagnosticsBillingDeploymentPage,
  TeamAndAuditPage,
  TelemetryAndSimPage,
} from "./pages/PlatformAdminPages";

const STORAGE_KEY = "robotops_console_session_v1";

interface SavedSession {
  token: string;
  orgId: string;
  principalLabel: string;
  sandboxRole?: "owner" | "operator" | "reviewer" | "viewer";
}

function SignInScreen({
  editionMeta,
  onSignedIn,
}: {
  editionMeta: EditionMeta | null;
  onSignedIn: (sess: SavedSession) => void;
}) {
  const [authTab, setAuthTab] = useState<"sandbox" | "oidc" | "bearer">("oidc");
  const [oidcUrl, setOidcUrl] = useState("/realms/robotops/protocol/openid-connect/token");
  const [clientId, setClientId] = useState("robotops-web");
  const [username, setUsername] = useState("owner");
  const [password, setPassword] = useState("");
  const [orgId, setOrgId] = useState("org-alpha");
  const [bearer, setBearer] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSandbox(role: "owner" | "operator" | "reviewer" | "viewer") {
    setBusy(true);
    setErr(null);
    try {
      const res = await apiClient.bootstrapSandbox(role, orgId.trim() || "org-alpha");
      onSignedIn({
        token: res.access_token,
        orgId: res.org_id,
        principalLabel: `Sandbox (${role})`,
        sandboxRole: role,
      });
    } catch (e) {
      setErr(
        e instanceof Error
          ? `${e.message} (Sandbox sign-in requires --sandbox-seed; use OIDC or Bearer JWT in standard deployments.)`
          : "Sandbox login unavailable"
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleOidcSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const tok = await apiClient.loginWithOidcPassword({
        tokenEndpoint: oidcUrl.trim(),
        clientId: clientId.trim(),
        username: username.trim(),
        password,
      });
      onSignedIn({
        token: tok,
        orgId: orgId.trim() || "org-alpha",
        principalLabel: username.trim(),
      });
    } catch (e) {
      setErr(e instanceof Error ? e.message : "OIDC sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  function handleBearerSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    const clean = bearer.trim();
    if (!clean) {
      setErr("Paste a valid Bearer JWT");
      return;
    }
    apiClient.setToken(clean);
    onSignedIn({
      token: clean,
      orgId: orgId.trim() || "org-alpha",
      principalLabel: "JWT Principal",
    });
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--aui-bg)] p-4 text-[var(--aui-ink)]">
      <div className="w-full max-w-md space-y-4">
        <AffectCard
          title="Sensifai RobotOps Control Console"
          subtitle={`Edition: ${(editionMeta?.edition ?? "community").toUpperCase()} • Persistence: ${editionMeta?.persistence ?? "connecting"}`}
        >
          <div className="space-y-4">
            <div className="flex gap-2 border-b border-[var(--aui-border)] pb-3">
              <AffectButton
                size="sm"
                variant={authTab === "oidc" ? "primary" : "secondary"}
                onClick={() => setAuthTab("oidc")}
              >
                OIDC Sign-In
              </AffectButton>
              <AffectButton
                size="sm"
                variant={authTab === "bearer" ? "primary" : "secondary"}
                onClick={() => setAuthTab("bearer")}
              >
                Bearer JWT
              </AffectButton>
              <AffectButton
                size="sm"
                variant={authTab === "sandbox" ? "primary" : "secondary"}
                onClick={() => setAuthTab("sandbox")}
              >
                Dev Sandbox
              </AffectButton>
            </div>

            {err && (
              <div
                role="alert"
                className="rounded-[8px] border border-[var(--aui-danger-bg)] bg-[var(--aui-danger-bg)] p-2.5 text-xs text-[var(--aui-danger)]"
              >
                {err}
              </div>
            )}

            {authTab === "oidc" && (
              <form className="space-y-3" onSubmit={(e) => void handleOidcSubmit(e)}>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Organization ID</span>
                  <input
                    aria-label="OIDC Organization ID"
                    value={orgId}
                    onChange={(e) => setOrgId(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                  />
                </label>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Username</span>
                  <input
                    aria-label="OIDC Username"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                  />
                </label>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Password</span>
                  <input
                    aria-label="OIDC Password"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                  />
                </label>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">OIDC Token URL</span>
                  <input
                    aria-label="OIDC Token Endpoint"
                    value={oidcUrl}
                    onChange={(e) => setOidcUrl(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-xs"
                  />
                </label>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Client ID</span>
                  <input
                    aria-label="OIDC Client ID"
                    value={clientId}
                    onChange={(e) => setClientId(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-xs"
                  />
                </label>
                <AffectButton type="submit" variant="primary" disabled={busy}>
                  Sign In via OIDC
                </AffectButton>
              </form>
            )}

            {authTab === "bearer" && (
              <form className="space-y-3" onSubmit={handleBearerSubmit}>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Organization ID</span>
                  <input
                    aria-label="JWT Organization ID"
                    value={orgId}
                    onChange={(e) => setOrgId(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                  />
                </label>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Bearer Access Token</span>
                  <textarea
                    aria-label="Bearer Access Token"
                    rows={3}
                    value={bearer}
                    onChange={(e) => setBearer(e.target.value)}
                    required
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] p-2 font-mono text-xs"
                  />
                </label>
                <AffectButton type="submit" variant="primary">
                  Authenticate with Token
                </AffectButton>
              </form>
            )}

            {authTab === "sandbox" && (
              <div className="space-y-3">
                <p className="text-xs text-[var(--aui-ink-muted)]">
                  Explicit opt-in local developer mode. Only works when backend runs with{" "}
                  <code>--sandbox-seed</code> (disabled in production).
                </p>
                <label className="block text-xs font-medium">
                  <span className="mb-1 block text-[var(--aui-ink-muted)]">Organization ID</span>
                  <input
                    aria-label="Sandbox Organization ID"
                    value={orgId}
                    onChange={(e) => setOrgId(e.target.value)}
                    className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                  />
                </label>
                <div className="flex flex-wrap gap-2">
                  <AffectButton
                    variant="primary"
                    disabled={busy}
                    onClick={() => void handleSandbox("owner")}
                  >
                    Sign In with Local Sandbox (Owner)
                  </AffectButton>
                  <AffectButton
                    variant="secondary"
                    disabled={busy}
                    onClick={() => void handleSandbox("operator")}
                  >
                    Sign In as Operator
                  </AffectButton>
                  <AffectButton
                    variant="secondary"
                    disabled={busy}
                    onClick={() => void handleSandbox("reviewer")}
                  >
                    Sign In as Reviewer
                  </AffectButton>
                  <AffectButton
                    variant="secondary"
                    disabled={busy}
                    onClick={() => void handleSandbox("viewer")}
                  >
                    Sign In as Viewer
                  </AffectButton>
                </div>
              </div>
            )}

            <div className="border-t border-[var(--aui-border)] pt-2 text-[11px] text-[var(--aui-ink-muted)]">
              <AffectBadge tone="neutral">{editionMeta?.oidc_issuer ?? "OIDC"}</AffectBadge>
            </div>
          </div>
        </AffectCard>
      </div>
    </div>
  );
}

function ConsoleRoutes({
  theme,
  onToggleTheme,
}: {
  theme: "light" | "dark";
  onToggleTheme: () => void;
}) {
  const [editionMeta, setEditionMeta] = useState<EditionMeta | null>(null);
  const [session, setSession] = useState<SavedSession | null>(() => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw) as SavedSession;
      if (parsed.token) {
        apiClient.setToken(parsed.token);
        return parsed;
      }
    } catch {
      return null;
    }
    return null;
  });

  const [orgs, setOrgs] = useState<OrgSummary[]>([]);
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState("ws-sim");
  const [sites, setSites] = useState<SiteSummary[]>([]);
  const [robots, setRobots] = useState<CanonicalRobot[]>([]);
  const [missions, setMissions] = useState<MissionApiRecord[]>([]);
  const [members, setMembers] = useState<OrgMemberSummary[]>([]);
  const [teams, setTeams] = useState<TeamSummary[]>([]);
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [telemetryArtifacts, setTelemetryArtifacts] = useState<TelemetryArtifactSummary[]>([]);
  const [simRuns, setSimRuns] = useState<SimRunSummary[]>([]);
  const [gateways, setGateways] = useState<GatewaySummary[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsSummary | null>(null);
  const [entitlements, setEntitlements] = useState<EntitlementSummary | null>(null);
  const [enterpriseStatus, setEnterpriseStatus] = useState<{
    edition: string;
    installation_id: string;
    four_eyes_enforced: boolean;
    billing_state: string;
    offline_license: Record<string, unknown> | null;
  } | null>(null);
  const [auditEntries, setAuditEntries] = useState<AuditEntrySummary[]>([]);
  const [auditValid, setAuditValid] = useState<{ chain_valid: boolean; count: number } | null>(
    null
  );
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  useEffect(() => {
    void apiClient.getEditionMeta().then(setEditionMeta).catch(() => {});
  }, []);

  const orgId = session?.orgId ?? "org-alpha";

  const refresh = useCallback(async () => {
    if (!session) return;
    try {
      const [oList, wsList, sList, rList, mList, memList, tList, aList, auList, telList, simList, gwList, diag, entMeta, meta] =
        await Promise.all([
          apiClient.listOrgs().catch(() => []),
          apiClient.listWorkspaces(session.orgId).catch(() => []),
          apiClient.listSites(session.orgId).catch(() => []),
          apiClient.listRobots(session.orgId).catch(() => []),
          apiClient.listMissions(session.orgId).catch(() => []),
          apiClient.listMembers(session.orgId).catch(() => []),
          apiClient.listTeams(session.orgId).catch(() => []),
          apiClient.listAgents(session.orgId).catch(() => []),
          apiClient.listAudit(session.orgId).catch(() => []),
          apiClient.listTelemetry(session.orgId).catch(() => []),
          apiClient.listSimRuns(session.orgId).catch(() => []),
          apiClient.listGateways(session.orgId).catch(() => []),
          apiClient.getDiagnostics(session.orgId).catch(() => null),
          apiClient.getEntitlements(session.orgId).catch(() => null),
          apiClient.getEditionMeta(),
        ]);
      setOrgs(oList);
      setWorkspaces(wsList);
      if (wsList.length > 0 && !wsList.some((w) => w.workspace_id === activeWorkspaceId)) {
        setActiveWorkspaceId(wsList[0].workspace_id);
      }
      setSites(sList);
      setRobots(rList);
      setMissions(mList);
      setMembers(memList);
      setTeams(tList);
      setAgents(aList);
      setAuditEntries(auList);
      setTelemetryArtifacts(telList);
      setSimRuns(simList);
      setGateways(gwList);
      setDiagnostics(diag);
      setEntitlements(entMeta);
      setEditionMeta(meta);
      if (meta.edition === "enterprise") {
        const ent = await apiClient.getEnterpriseStatus(session.orgId).catch(() => null);
        setEnterpriseStatus(ent);
      } else {
        setEnterpriseStatus(null);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load control plane state");
    }
  }, [session, activeWorkspaceId]);

  useEffect(() => {
    if (session) {
      void refresh();
    }
  }, [session, refresh]);

  const runAction = async (fn: () => Promise<unknown>) => {
    setErrorBanner(null);
    try {
      await fn();
      await refresh();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Operation failed");
    }
  };

  if (!session) {
    return (
      <SignInScreen
        editionMeta={editionMeta}
        onSignedIn={(sess) => {
          sessionStorage.setItem(STORAGE_KEY, JSON.stringify(sess));
          setSession(sess);
        }}
      />
    );
  }

  const activeWs = workspaces.find((w) => w.workspace_id === activeWorkspaceId);
  const workspaceKind: "sim" | "stg" | "prod" = activeWs?.kind ?? "sim";
  const activeSiteForWs =
    sites.find((s) => s.workspace_id === activeWorkspaceId)?.site_id ??
    sites[0]?.site_id ??
    "site-munich-1";

  const buildRobotPayload = (p: {
    robot_id: string;
    workspace_id: string;
    site_id: string;
    fleet_id?: string;
    middleware: MiddlewareKind;
    ros_domain_id: number;
    oem: string;
    model: string;
    gateway_id?: string;
    adapter_url?: string;
  }): Record<string, unknown> => ({
    robot_id: p.robot_id,
    org_id: orgId,
    workspace_id: p.workspace_id,
    site_id: p.site_id,
    fleet_id: p.fleet_id ?? "fleet-1",
    gateway_id: p.gateway_id ?? "gw-munich-01",
    adapter_id: `adp-${p.middleware}`,
    adapter_version: "1.0.0",
    middleware: p.middleware,
    vendor_metadata: {
      oem: p.oem,
      model: p.model,
      serial: `SN-${p.robot_id}`,
    },
    ros_domain_id: p.ros_domain_id,
    connection_state: "degraded",
    telemetry_freshness_ms: 0,
    active_health_ping_ok: false,
    estop_asserted: "false",
    operational_envelope: {
      max_linear_mps: 1.5,
      max_angular_rps: 2.0,
      allowed_zones: ["bay-1", "zone-a"],
      mux_cmd_topic: "/kb_teleop/cmd_vel",
      uses_sim_clock: p.workspace_id === "ws-sim",
    },
    capabilities: [
      {
        capability_id: "nav.navigate_to_pose@1.0.0",
        supported_modes: ["mission", "simulate"],
        risk_class: "high_risk_actuation",
        status: "UNAVAILABLE",
        idempotent: false,
        timeout_s: 20.0,
        native_ros_binding: {
          interface_kind: p.middleware === "ros1_noetic" ? "ros1_action" : "ros2_action",
          target_name: "/navigate_to_pose",
          health_ping_service: "/robotops/health_ping",
        },
      },
    ],
    provenance_timestamp: new Date().toISOString(),
  });

  const switchOrganization = async (targetOrgId: string) => {
    if (!session) return;
    setErrorBanner(null);
    try {
      if (session.sandboxRole) {
        const res = await apiClient.bootstrapSandbox(session.sandboxRole, targetOrgId);
        const nextSess: SavedSession = {
          token: res.access_token,
          orgId: targetOrgId,
          principalLabel: session.principalLabel,
          sandboxRole: session.sandboxRole,
        };
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(nextSess));
        setSession(nextSess);
      } else {
        const nextSess: SavedSession = { ...session, orgId: targetOrgId };
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(nextSess));
        setSession(nextSess);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to switch organization");
    }
  };

  const createOrganizationHandler = async (p: {
    org_id: string;
    slug: string;
    display_name: string;
  }) => {
    if (!session) return;
    let ownerSub = "usr-owner";
    let ownerEmail = `${session.principalLabel.toLowerCase().replace(/[^a-z0-9]/g, "") || "owner"}@robotops.local`;
    try {
      const payload = JSON.parse(atob(session.token.split(".")[1] ?? "")) as {
        sub?: string;
        email?: string;
      };
      if (payload.sub) ownerSub = payload.sub;
      if (payload.email) ownerEmail = payload.email;
    } catch {
      // Keep safe default principal sub/email for malformed custom tokens
    }
    if (session.sandboxRole && p.org_id !== orgId) {
      const res = await apiClient.bootstrapSandbox(session.sandboxRole, p.org_id);
      try {
        await apiClient.createOrg({
          org_id: p.org_id,
          slug: p.slug,
          display_name: p.display_name,
          owner_user_id: ownerSub,
          owner_email: ownerEmail,
        });
      } catch (err) {
        apiClient.setToken(session.token);
        throw err;
      }
      const nextSess: SavedSession = {
        token: res.access_token,
        orgId: p.org_id,
        principalLabel: session.principalLabel,
        sandboxRole: session.sandboxRole,
      };
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(nextSess));
      setSession(nextSess);
      return;
    }
    await apiClient.createOrg({
      org_id: p.org_id,
      slug: p.slug,
      display_name: p.display_name,
      owner_user_id: ownerSub,
      owner_email: ownerEmail,
    });
  };

  return (
    <AppShell
      orgId={orgId}
      orgs={orgs}
      workspaces={workspaces}
      activeWorkspaceId={activeWorkspaceId}
      workspaceKind={workspaceKind}
      principalLabel={session.principalLabel}
      edition={editionMeta?.edition ?? "community"}
      theme={theme}
      onSelectOrg={(id) => void switchOrganization(id)}
      onSelectWorkspace={setActiveWorkspaceId}
      onToggleTheme={onToggleTheme}
      onQuickEstop={() => {
        const firstOnline = robots.find((r) => r.estop_asserted === "false") ?? robots[0];
        if (firstOnline) {
          void runAction(() => apiClient.estopRobot(orgId, firstOnline.robot_id));
        }
      }}
      onSignOut={() => {
        sessionStorage.removeItem(STORAGE_KEY);
        apiClient.setToken("");
        setSession(null);
      }}
    >
      {errorBanner && (
        <div
          role="alert"
          className="mb-4 flex items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-danger-bg)] bg-[var(--aui-danger-bg)] px-3 py-2 text-sm text-[var(--aui-danger)]"
        >
          <span>{errorBanner}</span>
          <AffectButton size="sm" onClick={() => setErrorBanner(null)}>
            Dismiss
          </AffectButton>
        </div>
      )}

      <Routes>
        <Route
          path="sites"
          element={
            <SitesAndRobotsPage
              orgId={orgId}
              hasOrgRecord={orgs.some((o) => o.org_id === orgId)}
              workspaces={workspaces}
              activeWorkspaceId={activeWorkspaceId}
              sites={sites}
              robots={robots}
              onCreateOrg={(p) => runAction(() => createOrganizationHandler(p))}
              onCreateWorkspace={(p) => runAction(() => apiClient.createWorkspace(orgId, p))}
              onCreateSite={(p) => runAction(() => apiClient.createSite(orgId, p))}
              onRegisterRobot={(p) =>
                runAction(() => apiClient.registerRobot(orgId, buildRobotPayload(p), p.adapter_url))
              }
              onSetAdapterUrl={(id, url) =>
                runAction(() => apiClient.updateRobotAdapterEndpoint(orgId, id, url))
              }
              onProbeRobot={async (id) => {
                const res = await apiClient.probeRobot(orgId, id);
                await refresh();
                return res;
              }}
              onEstop={(id) => runAction(() => apiClient.estopRobot(orgId, id))}
              onClearEstop={(id) => runAction(() => apiClient.clearEstopRobot(orgId, id))}
              onRefresh={refresh}
              mode="sites"
            />
          }
        />
        <Route
          path="robots"
          element={
            <SitesAndRobotsPage
              orgId={orgId}
              hasOrgRecord={orgs.some((o) => o.org_id === orgId)}
              workspaces={workspaces}
              activeWorkspaceId={activeWorkspaceId}
              sites={sites}
              robots={robots}
              onCreateOrg={(p) => runAction(() => createOrganizationHandler(p))}
              onCreateWorkspace={(p) => runAction(() => apiClient.createWorkspace(orgId, p))}
              onCreateSite={(p) => runAction(() => apiClient.createSite(orgId, p))}
              onRegisterRobot={(p) =>
                runAction(() => apiClient.registerRobot(orgId, buildRobotPayload(p), p.adapter_url))
              }
              onSetAdapterUrl={(id, url) =>
                runAction(() => apiClient.updateRobotAdapterEndpoint(orgId, id, url))
              }
              onProbeRobot={async (id) => {
                const res = await apiClient.probeRobot(orgId, id);
                await refresh();
                return res;
              }}
              onEstop={(id) => runAction(() => apiClient.estopRobot(orgId, id))}
              onClearEstop={(id) => runAction(() => apiClient.clearEstopRobot(orgId, id))}
              onRefresh={refresh}
              mode="robots"
            />
          }
        />
        <Route
          path="missions"
          element={
            <MissionsAndApprovalsPage
              robots={robots}
              missions={missions}
              onCreateMission={(p: {
                robotId: string;
                linearMps: number;
                riskClass: RiskClass;
              }) =>
                runAction(() =>
                  apiClient.createMission(orgId, {
                    missionId: `msn-${Date.now().toString().slice(-6)}`,
                    robotId: p.robotId,
                    workspaceId: activeWorkspaceId,
                    siteId: activeSiteForWs,
                    linearMps: p.linearMps,
                    riskClass: p.riskClass,
                  })
                )
              }
              onApprove={(id, dec) => runAction(() => apiClient.approveMission(orgId, id, dec))}
              onDispatch={(id) => runAction(() => apiClient.dispatchMission(orgId, id))}
              onCancel={(id) =>
                runAction(() => apiClient.cancelMission(orgId, id, "Operator console abort"))
              }
              onReconcile={(id, res, note) =>
                runAction(() => apiClient.reconcileMission(orgId, id, res, note))
              }
              onInspectEvidence={(id) => apiClient.getMissionEvidence(orgId, id)}
              onRefresh={refresh}
              mode="missions"
            />
          }
        />
        <Route
          path="approvals"
          element={
            <MissionsAndApprovalsPage
              robots={robots}
              missions={missions}
              onCreateMission={async () => {}}
              onApprove={(id, dec) => runAction(() => apiClient.approveMission(orgId, id, dec))}
              onDispatch={(id) => runAction(() => apiClient.dispatchMission(orgId, id))}
              onCancel={(id) =>
                runAction(() => apiClient.cancelMission(orgId, id, "Operator console abort"))
              }
              onReconcile={(id, res, note) =>
                runAction(() => apiClient.reconcileMission(orgId, id, res, note))
              }
              onInspectEvidence={(id) => apiClient.getMissionEvidence(orgId, id)}
              onRefresh={refresh}
              mode="approvals"
            />
          }
        />
        <Route
          path="team"
          element={
            <TeamAndAuditPage
              orgId={orgId}
              members={members}
              teams={teams}
              auditEntries={auditEntries}
              auditValid={auditValid}
              onAddMember={(p) => runAction(() => apiClient.addMember(orgId, p))}
              onChangeMemberRole={(uid, r) =>
                runAction(() => apiClient.updateMemberRole(orgId, uid, r))
              }
              onRemoveMember={(uid) => runAction(() => apiClient.removeMember(orgId, uid))}
              onCreateTeam={(p) => runAction(() => apiClient.createTeam(orgId, p))}
              onAddTeamMember={(tid, uid) =>
                runAction(() => apiClient.addTeamMember(orgId, tid, uid))
              }
              onVerifyAudit={async () => {
                const res = await apiClient.verifyAudit(orgId);
                setAuditValid(res);
              }}
              mode="team"
            />
          }
        />
        <Route
          path="audit"
          element={
            <TeamAndAuditPage
              orgId={orgId}
              members={members}
              teams={teams}
              auditEntries={auditEntries}
              auditValid={auditValid}
              onAddMember={async () => {}}
              onChangeMemberRole={async () => {}}
              onRemoveMember={async () => {}}
              onCreateTeam={async () => {}}
              onVerifyAudit={async () => {
                const res = await apiClient.verifyAudit(orgId);
                setAuditValid(res);
              }}
              mode="audit"
            />
          }
        />
        <Route
          path="diagnostics"
          element={
            <AgentsDiagnosticsBillingDeploymentPage
              page="diagnostics"
              editionMeta={editionMeta}
              diagnostics={diagnostics}
              agents={agents}
              gateways={gateways}
              enterpriseStatus={enterpriseStatus}
              onRegisterAgent={async () => {}}
              onRevokeAgent={async () => {}}
              onInstallLicense={async () => {}}
              onRefresh={refresh}
            />
          }
        />
        <Route
          path="telemetry"
          element={
            <TelemetryAndSimPage
              robots={robots}
              activeWorkspaceId={activeWorkspaceId}
              sites={sites}
              telemetryArtifacts={telemetryArtifacts}
              simRuns={simRuns}
              onRecordTelemetry={(p) => runAction(() => apiClient.recordTelemetry(orgId, p))}
              onReadTelemetryMessages={(id) => apiClient.readTelemetryMessages(orgId, id)}
              onRunSim={async () => {}}
              onValidateWeights={async () => ({ valid: false, filename: "", header_keys: [] })}
              mode="telemetry"
            />
          }
        />
        <Route
          path="sim"
          element={
            <TelemetryAndSimPage
              robots={robots}
              activeWorkspaceId={activeWorkspaceId}
              sites={sites}
              telemetryArtifacts={telemetryArtifacts}
              simRuns={simRuns}
              onRecordTelemetry={async () => {}}
              onReadTelemetryMessages={async () => ({
                artifact: telemetryArtifacts[0],
                messages: [],
              })}
              onRunSim={(p) => runAction(() => apiClient.runSimScenario(orgId, p))}
              onValidateWeights={(f, b) => apiClient.validateWeights(orgId, f, b)}
              mode="sim"
            />
          }
        />
        <Route
          path="agents"
          element={
            <AgentsDiagnosticsBillingDeploymentPage
              page="agents"
              editionMeta={editionMeta}
              diagnostics={diagnostics}
              agents={agents}
              gateways={gateways}
              enterpriseStatus={enterpriseStatus}
              onRegisterAgent={(p) => runAction(() => apiClient.registerAgent(orgId, p))}
              onRevokeAgent={(id) => runAction(() => apiClient.revokeAgent(orgId, id))}
              onInstallLicense={async () => {}}
              onRefresh={refresh}
            />
          }
        />
        <Route
          path="billing"
          element={
            <AgentsDiagnosticsBillingDeploymentPage
              page="billing"
              editionMeta={editionMeta}
              entitlements={entitlements}
              diagnostics={diagnostics}
              agents={agents}
              gateways={gateways}
              enterpriseStatus={enterpriseStatus}
              onRegisterAgent={async () => {}}
              onRevokeAgent={async () => {}}
              onInstallLicense={(jws) =>
                runAction(() => apiClient.installEnterpriseLicense(orgId, jws))
              }
              onRefresh={refresh}
            />
          }
        />
        <Route
          path="deployment"
          element={
            <AgentsDiagnosticsBillingDeploymentPage
              page="deployment"
              editionMeta={editionMeta}
              diagnostics={diagnostics}
              agents={agents}
              gateways={gateways}
              enterpriseStatus={enterpriseStatus}
              onRegisterAgent={async () => {}}
              onRevokeAgent={async () => {}}
              onInstallLicense={async () => {}}
              onRefresh={refresh}
            />
          }
        />
        <Route path="*" element={<Navigate to="/app/sites" replace />} />
      </Routes>
    </AppShell>
  );
}

export function App() {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/docs" element={<DocsPage />} />
      <Route
        path="/app/*"
        element={
          <ConsoleRoutes
            theme={theme}
            onToggleTheme={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
          />
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
