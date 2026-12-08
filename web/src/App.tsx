import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { CheckCircle2, KeyRound, Loader2, ShieldCheck, TerminalSquare } from "lucide-react";
import { AppShell } from "./components/AppShell";
import { BrandLockup, ThemeToggle } from "./components/Brand";
import {
  AffectButton,
  affectButtonClass,
  Field,
  Notice,
  inputClass,
  textareaClass,
} from "./components/affect/AffectPrimitives";
import {
  apiClient,
  type AgentSummary,
  type AuditEntrySummary,
  type AuthConfig,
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
import { useTheme, type Theme } from "./lib/theme";
import { SubscriptionBanner, subscriptionMessage } from "./components/Subscription";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/primitives";
import { DocsPage } from "./pages/DocsPage";
import { LandingPage } from "./pages/LandingPage";
import { OverviewPage } from "./pages/OverviewPage";
import { MissionsAndApprovalsPage, SitesAndRobotsPage } from "./pages/OperationalPages";
import {
  AgentsDiagnosticsBillingDeploymentPage,
  TeamAndAuditPage,
  TelemetryAndSimPage,
} from "./pages/PlatformAdminPages";

const STORAGE_KEY = "robotops_console_session_v1";

interface SavedSession {
  /** Empty for browser sign-in: the server keeps the session in an HttpOnly cookie. */
  token: string;
  cookie?: boolean;
  orgId: string;
  principalLabel: string;
  sandboxRole?: "owner" | "operator" | "reviewer" | "viewer";
}

export interface EnterpriseStatus {
  edition: string;
  installation_id: string;
  four_eyes_enforced: boolean;
  billing_state: string;
  offline_license: Record<string, unknown> | null;
}

/* ------------------------------------------------------------------ */
/* Sign-in                                                             */
/* ------------------------------------------------------------------ */

const SIGN_IN_ERRORS: Record<string, string> = {
  access_denied: "Sign-in was cancelled at the identity provider.",
  state_mismatch: "That sign-in link was not started from this browser. Please try again.",
  expired: "The sign-in took too long. Please try again.",
  verification_failed: "We could not verify the identity provider's answer. Please try again.",
  not_allowed: "Your account is not allowed into this installation. Ask an administrator.",
  not_configured: "Single sign-on is not configured for this installation.",
};

function SignInScreen({
  editionMeta,
  authConfig,
  signInError,
  theme,
  onToggleTheme,
  onSignedIn,
}: {
  editionMeta: EditionMeta | null;
  authConfig: AuthConfig | null;
  signInError: string | null;
  theme: Theme;
  onToggleTheme: () => void;
  onSignedIn: (sess: SavedSession) => void;
}) {
  const hosted = authConfig?.deployment_mode === "sensifai_hosted";
  const [authTab, setAuthTab] = useState<"sandbox" | "oidc" | "bearer">(hosted ? "sandbox" : "oidc");
  const [oidcUrl, setOidcUrl] = useState("/realms/robotops/protocol/openid-connect/token");
  const [clientId, setClientId] = useState("robotops-web");
  const [username, setUsername] = useState("owner");
  const [password, setPassword] = useState("");
  const [orgId, setOrgId] = useState("org-alpha");
  const [bearer, setBearer] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSandbox(role: "owner" | "operator" | "reviewer" | "viewer") {
    setBusy(true);
    setErr(null);
    try {
      const res = await apiClient.bootstrapSandbox(role, orgId.trim() || "org-alpha");
      onSignedIn({ token: res.access_token, orgId: res.org_id, principalLabel: `Sandbox (${role})`, sandboxRole: role });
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
      onSignedIn({ token: tok, orgId: orgId.trim() || "org-alpha", principalLabel: username.trim() });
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
    onSignedIn({ token: clean, orgId: orgId.trim() || "org-alpha", principalLabel: "JWT Principal" });
  }

  const allTabs: { id: typeof authTab; label: string; icon: React.ReactNode }[] = [
    { id: "oidc", label: "OIDC Sign-In", icon: <ShieldCheck className="h-4 w-4" aria-hidden="true" /> },
    { id: "bearer", label: "Bearer JWT", icon: <KeyRound className="h-4 w-4" aria-hidden="true" /> },
    { id: "sandbox", label: "Dev Sandbox", icon: <TerminalSquare className="h-4 w-4" aria-hidden="true" /> },
  ];
  // Sensifai-hosted: Sensifai accounts only (plus the local sandbox when the API allows it).
  const tabs = hosted ? allTabs.filter((t) => t.id === "sandbox" && authConfig?.dev_sandbox) : allTabs;
  const ssoUrl = authConfig?.browser_sign_in && authConfig.login_url
    ? `${authConfig.login_url}?return_to=${encodeURIComponent("/app/overview")}`
    : null;
  const ssoLabel = hosted ? "Continue with Sensifai" : `Continue with ${authConfig?.provider_name ?? "single sign-on"}`;

  return (
    <div className="grid min-h-screen bg-bg text-ink lg:grid-cols-[1fr_1.1fr]">
      <aside className="relative hidden overflow-hidden bg-navy p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div
          aria-hidden="true"
          className="absolute inset-0 opacity-30 [background-image:linear-gradient(rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.05)_1px,transparent_1px)] [background-size:44px_44px]"
        />
        <div className="relative">
          <BrandLockup inverted />
        </div>
        <div className="relative max-w-md">
          <h2 className="text-3xl font-semibold tracking-tight">Every robot. One set of rules.</h2>
          <ul className="mt-6 space-y-3 text-sm text-white/75">
            {[
              "Risky missions wait for a person to approve the exact payload",
              "Lost connections lock the mission instead of retrying blindly",
              "Emergency stop works even when billing or quotas would block",
            ].map((t) => (
              <li key={t} className="flex gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#4ee08f]" aria-hidden="true" />
                {t}
              </li>
            ))}
          </ul>
        </div>
        <div className="relative text-xs text-white/40">
          Edition: {(editionMeta?.edition ?? "community").toUpperCase()} · Persistence:{" "}
          {editionMeta?.persistence ?? "connecting"}
        </div>
      </aside>

      <main className="flex flex-col">
        <div className="flex items-center justify-between px-6 py-5">
          <span className="lg:invisible">
            <BrandLockup />
          </span>
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
        </div>
        <div className="flex flex-1 items-start justify-center px-6 pb-12 sm:items-center">
          <div className="w-full max-w-md">
            <h1 className="text-2xl font-semibold tracking-tight">Sign in to the RobotOps console</h1>
            <p className="mt-1.5 text-sm text-muted">
              {hosted
                ? "Use your Sensifai account. New accounts get their own organization."
                : "Use your organization’s identity provider, or a token issued by it."}
            </p>

            {signInError && (
              <div className="mt-4">
                <Notice tone="danger" role="alert" title="Sign-in failed">
                  {SIGN_IN_ERRORS[signInError] ?? "Sign-in did not complete. Please try again."}
                </Notice>
              </div>
            )}

            {ssoUrl && (
              <div className="mt-6">
                <a href={ssoUrl} className={affectButtonClass("primary", "lg", "w-full")}>
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  {ssoLabel}
                </a>
                <p className="mt-2 text-xs text-faint">
                  {hosted
                    ? "Signs you in at auth.sensifai.com. Your password never reaches RobotOps."
                    : "Signs you in with your identity provider. Your password never reaches RobotOps."}
                </p>
                {tabs.length > 0 && (
                  <div className="mt-6 flex items-center gap-3 text-xs text-faint" aria-hidden="true">
                    <span className="h-px flex-1 bg-line" />
                    or
                    <span className="h-px flex-1 bg-line" />
                  </div>
                )}
              </div>
            )}

            {tabs.length > 0 && (
            <Tabs
              value={authTab}
              onValueChange={(v) => {
                setAuthTab(v as typeof authTab);
                setErr(null);
              }}
              className="mt-6"
            >
              <TabsList aria-label="Sign-in method">
                {tabs.map((t) => (
                  <TabsTrigger key={t.id} value={t.id}>
                    {t.icon}
                    {t.label}
                  </TabsTrigger>
                ))}
              </TabsList>

            {err && (
              <div className="mt-4">
                <Notice tone="danger" role="alert">
                  {err}
                </Notice>
              </div>
            )}

            <div className="mt-5">
              <TabsContent value="oidc">
                <form className="space-y-4" onSubmit={(e) => void handleOidcSubmit(e)}>
                  <Field label="Organization ID">
                    <input aria-label="OIDC Organization ID" value={orgId} onChange={(e) => setOrgId(e.target.value)} required className={inputClass} />
                  </Field>
                  <Field label="Username">
                    <input aria-label="OIDC Username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required className={inputClass} />
                  </Field>
                  <Field label="Password">
                    <input aria-label="OIDC Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required className={inputClass} />
                  </Field>
                  <button
                    type="button"
                    aria-expanded={showAdvanced}
                    onClick={() => setShowAdvanced((v) => !v)}
                    className="text-[13px] font-medium text-accent hover:underline"
                  >
                    {showAdvanced ? "Hide" : "Show"} identity provider settings
                  </button>
                  <div className={showAdvanced ? "space-y-4" : "hidden"}>
                    <Field label="OIDC token URL">
                      <input aria-label="OIDC Token Endpoint" value={oidcUrl} onChange={(e) => setOidcUrl(e.target.value)} required className={inputClass} />
                    </Field>
                    <Field label="Client ID">
                      <input aria-label="OIDC Client ID" value={clientId} onChange={(e) => setClientId(e.target.value)} required className={inputClass} />
                    </Field>
                  </div>
                  <AffectButton type="submit" variant="primary" size="lg" className="w-full" disabled={busy}>
                    {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                    Sign In via OIDC
                  </AffectButton>
                </form>
              </TabsContent>

              <TabsContent value="bearer">
                <form className="space-y-4" onSubmit={handleBearerSubmit}>
                  <Field label="Organization ID">
                    <input aria-label="JWT Organization ID" value={orgId} onChange={(e) => setOrgId(e.target.value)} required className={inputClass} />
                  </Field>
                  <Field label="Bearer access token" hint="Asymmetric (RS256 / ES256 / EdDSA) tokens from your IdP.">
                    <textarea aria-label="Bearer Access Token" rows={4} value={bearer} onChange={(e) => setBearer(e.target.value)} required className={textareaClass} />
                  </Field>
                  <AffectButton type="submit" variant="primary" size="lg" className="w-full">
                    Authenticate with Token
                  </AffectButton>
                </form>
              </TabsContent>

              <TabsContent value="sandbox">
                <div className="space-y-4">
                  <Notice tone="warning" title="Local development only">
                    Works only when the API runs with <code>--sandbox-seed</code>. It is disabled in production.
                  </Notice>
                  <Field label="Organization ID">
                    <input aria-label="Sandbox Organization ID" value={orgId} onChange={(e) => setOrgId(e.target.value)} className={inputClass} />
                  </Field>
                  <AffectButton variant="primary" size="lg" className="w-full" disabled={busy} onClick={() => void handleSandbox("owner")}>
                    Sign In with Local Sandbox (Owner)
                  </AffectButton>
                  <div className="grid grid-cols-3 gap-2">
                    {(["operator", "reviewer", "viewer"] as const).map((r) => (
                      <AffectButton key={r} disabled={busy} onClick={() => void handleSandbox(r)} aria-label={`Sign In as ${r[0].toUpperCase()}${r.slice(1)}`}>
                        {r[0].toUpperCase() + r.slice(1)}
                      </AffectButton>
                    ))}
                  </div>
                </div>
              </TabsContent>
            </div>
            </Tabs>
            )}

            <p className="mt-8 text-xs text-faint">
              Identity provider:{" "}
              <span className="font-mono">
                {authConfig?.browser_sign_in
                  ? authConfig.provider_name ?? "Sensifai"
                  : editionMeta?.oidc_issuer ?? "OIDC"}
              </span>
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Console                                                             */
/* ------------------------------------------------------------------ */

function ConsoleRoutes({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  const [editionMeta, setEditionMeta] = useState<EditionMeta | null>(null);
  const [session, setSession] = useState<SavedSession | null>(() => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw) as SavedSession;
      if (parsed.cookie) {
        return parsed;
      }
      if (parsed.token) {
        apiClient.setToken(parsed.token);
        return parsed;
      }
    } catch {
      return null;
    }
    return null;
  });

  const [loaded, setLoaded] = useState(false);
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
  const [enterpriseStatus, setEnterpriseStatus] = useState<EnterpriseStatus | null>(null);
  const [auditEntries, setAuditEntries] = useState<AuditEntrySummary[]>([]);
  const [auditValid, setAuditValid] = useState<{ chain_valid: boolean; count: number } | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [sessionChecked, setSessionChecked] = useState(false);
  const [signInError] = useState<string | null>(() => {
    const code = new URLSearchParams(window.location.search).get("sign_in_error");
    if (code) window.history.replaceState(null, "", window.location.pathname);
    return code;
  });

  useEffect(() => {
    void apiClient.getEditionMeta().then(setEditionMeta).catch(() => {});
  }, []);

  // Browser sign-in: the server may already hold a session for this browser (HttpOnly cookie).
  useEffect(() => {
    let cancelled = false;
    apiClient
      .getMe()
      .then((me) => {
        if (cancelled) return;
        setAuthConfig(me.sign_in);
        if (me.authenticated && me.active_org_id && (!session || session.cookie)) {
          const keepOrg =
            session?.cookie && me.organizations?.some((o) => o.org_id === session.orgId) ? session.orgId : me.active_org_id;
          const label = me.user?.name || me.user?.email || "Signed in";
          const next: SavedSession = { token: "", cookie: true, orgId: keepOrg, principalLabel: label };
          sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
          setSession(next);
        } else if (!me.authenticated && session?.cookie) {
          sessionStorage.removeItem(STORAGE_KEY);
          setSession(null);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setSessionChecked(true);
      });
    return () => {
      cancelled = true;
    };
    // Only on mount: later changes come from explicit sign-in/out.
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
        setEnterpriseStatus(await apiClient.getEnterpriseStatus(session.orgId).catch(() => null));
      } else {
        setEnterpriseStatus(null);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load control plane state");
    } finally {
      setLoaded(true);
    }
  }, [session, activeWorkspaceId]);

  useEffect(() => {
    if (session) void refresh();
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

  const persistSession = (s: SavedSession | null) => {
    if (s) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(s));
    else sessionStorage.removeItem(STORAGE_KEY);
    setSession(s);
  };

  if (!session) {
    if (!sessionChecked) {
      return (
        <div className="flex min-h-screen items-center justify-center gap-2 bg-bg text-sm text-muted" role="status">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Checking your session…
        </div>
      );
    }
    return (
      <SignInScreen
        editionMeta={editionMeta}
        authConfig={authConfig}
        signInError={signInError}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onSignedIn={persistSession}
      />
    );
  }

  const activeWs = workspaces.find((w) => w.workspace_id === activeWorkspaceId);
  const workspaceKind: "sim" | "stg" | "prod" = activeWs?.kind ?? "sim";
  const activeSiteForWs =
    sites.find((s) => s.workspace_id === activeWorkspaceId)?.site_id ?? sites[0]?.site_id ?? "site-munich-1";
  const pendingApprovals = missions.filter((m) => m.state === "PENDING_APPROVAL" || m.reconciliation_required).length;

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
    vendor_metadata: { oem: p.oem, model: p.model, serial: `SN-${p.robot_id}` },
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
    setErrorBanner(null);
    try {
      if (session.sandboxRole) {
        const res = await apiClient.bootstrapSandbox(session.sandboxRole, targetOrgId);
        persistSession({ token: res.access_token, orgId: targetOrgId, principalLabel: session.principalLabel, sandboxRole: session.sandboxRole });
      } else {
        persistSession({ ...session, orgId: targetOrgId });
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to switch organization");
    }
  };

  const createOrganizationHandler = async (p: { org_id: string; slug: string; display_name: string }) => {
    let ownerSub = "usr-owner";
    let ownerEmail = `${session.principalLabel.toLowerCase().replace(/[^a-z0-9]/g, "") || "owner"}@robotops.local`;
    try {
      const payload = JSON.parse(atob(session.token.split(".")[1] ?? "")) as { sub?: string; email?: string };
      if (payload.sub) ownerSub = payload.sub;
      if (payload.email) ownerEmail = payload.email;
    } catch {
      // keep safe defaults for malformed custom tokens
    }
    const body = { org_id: p.org_id, slug: p.slug, display_name: p.display_name, owner_user_id: ownerSub, owner_email: ownerEmail };
    if (session.sandboxRole && p.org_id !== orgId) {
      const res = await apiClient.bootstrapSandbox(session.sandboxRole, p.org_id);
      try {
        await apiClient.createOrg(body);
      } catch (err) {
        apiClient.setToken(session.token);
        throw err;
      }
      persistSession({ token: res.access_token, orgId: p.org_id, principalLabel: session.principalLabel, sandboxRole: session.sandboxRole });
      return;
    }
    await apiClient.createOrg(body);
  };

  /** Fleet-wide stop: every robot in the active workspace, in parallel. */
  const quickEstop = async () => {
    setErrorBanner(null);
    const targets = robots.filter((r) => r.workspace_id === activeWorkspaceId);
    const list = targets.length > 0 ? targets : robots;
    if (list.length === 0) {
      setStatusBanner("No robots in this workspace to stop.");
      return;
    }
    const results = await Promise.allSettled(list.map((r) => apiClient.estopRobot(orgId, r.robot_id)));
    const failed = results
      .map((r, i) => (r.status === "rejected" ? list[i].robot_id : null))
      .filter(Boolean) as string[];
    await refresh();
    if (failed.length > 0) {
      setErrorBanner(`Emergency stop failed for ${failed.join(", ")}. Use the hardware E-stop.`);
    } else {
      setStatusBanner(`Emergency stop asserted on ${list.length} robot${list.length === 1 ? "" : "s"}.`);
    }
  };

  const robotsPageProps = {
    orgId,
    hasOrgRecord: orgs.some((o) => o.org_id === orgId),
    workspaces,
    activeWorkspaceId,
    sites,
    robots,
    onCreateOrg: (p: { org_id: string; slug: string; display_name: string }) => runAction(() => createOrganizationHandler(p)),
    onCreateWorkspace: (p: { workspace_id: string; slug: string; kind: "prod" | "stg" | "sim"; display_name: string }) =>
      runAction(() => apiClient.createWorkspace(orgId, p)),
    onCreateSite: (p: { site_id: string; workspace_id: string; name: string }) => runAction(() => apiClient.createSite(orgId, p)),
    onRegisterRobot: (p: Parameters<typeof buildRobotPayload>[0]) =>
      runAction(() => apiClient.registerRobot(orgId, buildRobotPayload(p), p.adapter_url)),
    onSetAdapterUrl: (id: string, url: string) => runAction(() => apiClient.updateRobotAdapterEndpoint(orgId, id, url)),
    onProbeRobot: async (id: string) => {
      const res = await apiClient.probeRobot(orgId, id);
      await refresh();
      return res;
    },
    onEstop: (id: string) => runAction(() => apiClient.estopRobot(orgId, id)),
    onClearEstop: (id: string) => runAction(() => apiClient.clearEstopRobot(orgId, id)),
    onRefresh: refresh,
  };

  const missionPageProps = {
    robots,
    activeWorkspaceId,
    missions,
    sites,
    onCreateMission: (p: { robotId: string; linearMps: number; riskClass: RiskClass }) =>
      runAction(() =>
        apiClient.createMission(orgId, {
          missionId: `msn-${Date.now().toString().slice(-6)}`,
          robotId: p.robotId,
          workspaceId: activeWorkspaceId,
          siteId: activeSiteForWs,
          linearMps: p.linearMps,
          riskClass: p.riskClass,
        })
      ),
    onApprove: (id: string, dec: "approve" | "reject") => runAction(() => apiClient.approveMission(orgId, id, dec)),
    onDispatch: (id: string) => runAction(() => apiClient.dispatchMission(orgId, id)),
    onCancel: (id: string) => runAction(() => apiClient.cancelMission(orgId, id, "Operator console abort")),
    onReconcile: (id: string, res: "succeeded" | "failed" | "cancelled", note: string) =>
      runAction(() => apiClient.reconcileMission(orgId, id, res, note)),
    onInspectEvidence: (id: string) => apiClient.getMissionEvidence(orgId, id),
    onRefresh: refresh,
  };

  const teamProps = {
    orgId,
    members,
    teams,
    auditEntries,
    auditValid,
    onAddMember: (p: { user_id?: string; email: string; role: string }) => runAction(() => apiClient.addMember(orgId, p)),
    onChangeMemberRole: (uid: string, r: string) => runAction(() => apiClient.updateMemberRole(orgId, uid, r)),
    onRemoveMember: (uid: string) => runAction(() => apiClient.removeMember(orgId, uid)),
    onCreateTeam: (p: { team_id: string; name: string; description: string }) => runAction(() => apiClient.createTeam(orgId, p)),
    onAddTeamMember: (tid: string, uid: string) => runAction(() => apiClient.addTeamMember(orgId, tid, uid)),
    onVerifyAudit: async () => setAuditValid(await apiClient.verifyAudit(orgId)),
  };

  const telemetryProps = {
    robots,
    activeWorkspaceId,
    sites,
    telemetryArtifacts,
    simRuns,
    onRecordTelemetry: (p: { workspace_id: string; site_id: string; robot_id: string; topic: string; records: Record<string, unknown>[] }) =>
      runAction(() => apiClient.recordTelemetry(orgId, p)),
    onReadTelemetryMessages: (id: string) => apiClient.readTelemetryMessages(orgId, id),
    onRunSim: (p: {
      scenario_id: string;
      robot_id: string;
      workspace_id: string;
      site_id: string;
      target_x_m: number;
      target_y_m: number;
      linear_speed_mps: number;
    }) => runAction(() => apiClient.runSimScenario(orgId, p)),
    onValidateWeights: (f: string, b: string) => apiClient.validateWeights(orgId, f, b),
  };

  const adminProps = {
    orgId,
    editionMeta,
    entitlements,
    diagnostics,
    agents,
    gateways,
    enterpriseStatus,
    workspaces,
    sites,
    members,
    onRegisterAgent: (p: Parameters<typeof apiClient.registerAgent>[1]) => runAction(() => apiClient.registerAgent(orgId, p)),
    onRevokeAgent: (id: string) => runAction(() => apiClient.revokeAgent(orgId, id)),
    onInstallLicense: (jws: string) => runAction(() => apiClient.installEnterpriseLicense(orgId, jws)),
    onRefresh: refresh,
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
      pendingApprovals={pendingApprovals}
      onSelectOrg={(id) => void switchOrganization(id)}
      onSelectWorkspace={setActiveWorkspaceId}
      onToggleTheme={onToggleTheme}
      onQuickEstop={() => void quickEstop()}
      onSignOut={() => {
        if (session.cookie) {
          void apiClient
            .logout()
            .catch(() => null)
            .then((endSessionUrl) => {
              persistSession(null);
              // Also end the identity provider's session, or the next sign-in is silent.
              if (endSessionUrl) window.location.assign(endSessionUrl);
            });
          return;
        }
        apiClient.setToken("");
        persistSession(null);
      }}
    >
      {entitlements?.subscription && subscriptionMessage(entitlements.subscription) && (
        <div className="mb-5">
          <SubscriptionBanner info={entitlements.subscription} />
        </div>
      )}
      {errorBanner && (
        <div className="mb-5">
          <Notice
            tone="danger"
            role="alert"
            action={
              <AffectButton size="sm" variant="ghost" onClick={() => setErrorBanner(null)}>
                Dismiss
              </AffectButton>
            }
          >
            {errorBanner}
          </Notice>
        </div>
      )}
      {statusBanner && (
        <div className="mb-5">
          <Notice
            tone="warning"
            action={
              <AffectButton size="sm" variant="ghost" onClick={() => setStatusBanner(null)}>
                Dismiss
              </AffectButton>
            }
          >
            {statusBanner}
          </Notice>
        </div>
      )}

      {!loaded ? (
        <div className="flex items-center gap-2 py-16 text-sm text-muted" role="status">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading control plane state…
        </div>
      ) : (
        <Routes>
          <Route
            path="overview"
            element={
              <OverviewPage
                activeWorkspaceId={activeWorkspaceId}
                workspaceKind={workspaceKind}
                sites={sites}
                robots={robots}
                missions={missions}
                gateways={gateways}
                auditEntries={auditEntries}
                diagnostics={diagnostics}
                entitlements={entitlements}
              />
            }
          />
          <Route path="sites" element={<SitesAndRobotsPage {...robotsPageProps} mode="sites" />} />
          <Route path="robots" element={<SitesAndRobotsPage {...robotsPageProps} mode="robots" />} />
          <Route path="missions" element={<MissionsAndApprovalsPage {...missionPageProps} mode="missions" />} />
          <Route path="approvals" element={<MissionsAndApprovalsPage {...missionPageProps} mode="approvals" />} />
          <Route path="team" element={<TeamAndAuditPage {...teamProps} mode="team" />} />
          <Route path="audit" element={<TeamAndAuditPage {...teamProps} mode="audit" />} />
          <Route path="telemetry" element={<TelemetryAndSimPage {...telemetryProps} mode="telemetry" />} />
          <Route path="sim" element={<TelemetryAndSimPage {...telemetryProps} mode="sim" />} />
          <Route path="diagnostics" element={<AgentsDiagnosticsBillingDeploymentPage {...adminProps} page="diagnostics" />} />
          <Route path="agents" element={<AgentsDiagnosticsBillingDeploymentPage {...adminProps} page="agents" />} />
          <Route path="billing" element={<AgentsDiagnosticsBillingDeploymentPage {...adminProps} page="billing" />} />
          <Route path="deployment" element={<AgentsDiagnosticsBillingDeploymentPage {...adminProps} page="deployment" />} />
          <Route path="*" element={<Navigate to="/app/overview" replace />} />
        </Routes>
      )}
    </AppShell>
  );
}

/** Scroll to #hash targets after client-side navigation. */
function ScrollToHash() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      const el = document.getElementById(decodeURIComponent(hash.slice(1)));
      if (el) {
        requestAnimationFrame(() => el.scrollIntoView());
        return;
      }
    }
    window.scrollTo(0, 0);
  }, [pathname, hash]);
  return null;
}

export function App() {
  const { theme, toggle } = useTheme();
  return (
    <>
      <ScrollToHash />
      <Routes>
        <Route path="/" element={<LandingPage theme={theme} onToggleTheme={toggle} />} />
        <Route path="/docs" element={<DocsPage theme={theme} onToggleTheme={toggle} />} />
        <Route path="/app/*" element={<ConsoleRoutes theme={theme} onToggleTheme={toggle} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
