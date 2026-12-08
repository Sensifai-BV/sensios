import { useEffect, useState } from "react";
import {
  AffectBadge,
  AffectButton,
  AffectCard,
  AffectStatTile,
} from "../components/affect/AffectPrimitives";
import type {
  CanonicalRobot,
  MiddlewareKind,
  MissionApiRecord,
  RiskClass,
  SiteSummary,
  TelemetryArtifactSummary,
  WorkspaceSummary,
} from "../lib/api";

function middlewareBadge(mw: string) {
  if (mw === "ros2_lyrical" || mw === "ros2_jazzy") return "accent" as const;
  if (mw === "ros1_noetic") return "warning" as const;
  return "neutral" as const;
}

export function SitesAndRobotsPage({
  orgId,
  hasOrgRecord = true,
  workspaces,
  activeWorkspaceId,
  sites,
  robots,
  onCreateOrg,
  onCreateWorkspace,
  onCreateSite,
  onRegisterRobot,
  onSetAdapterUrl,
  onProbeRobot,
  onEstop,
  onClearEstop,
  onRefresh,
  mode,
}: {
  orgId: string;
  hasOrgRecord?: boolean;
  workspaces: WorkspaceSummary[];
  activeWorkspaceId: string;
  sites: SiteSummary[];
  robots: CanonicalRobot[];
  onCreateOrg?: (p: { org_id: string; slug: string; display_name: string }) => Promise<void>;
  onCreateWorkspace: (p: {
    workspace_id: string;
    slug: string;
    kind: "prod" | "stg" | "sim";
    display_name: string;
  }) => Promise<void>;
  onCreateSite: (p: { site_id: string; workspace_id: string; name: string }) => Promise<void>;
  onRegisterRobot: (p: {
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
  }) => Promise<void>;
  onSetAdapterUrl?: (robotId: string, adapterUrl: string) => Promise<void>;
  onProbeRobot: (robotId: string) => Promise<{ reachable: boolean; error?: string }>;
  onEstop: (robotId: string) => Promise<void>;
  onClearEstop: (robotId: string) => Promise<void>;
  onRefresh: () => Promise<void>;
  mode: "sites" | "robots";
}) {
  const [showAllWorkspaces, setShowAllWorkspaces] = useState(false);
  const [selectedFleetFilter, setSelectedFleetFilter] = useState("ALL");
  const [showAddOrg, setShowAddOrg] = useState(false);
  const [showAddSite, setShowAddSite] = useState(false);
  const [showAddWs, setShowAddWs] = useState(false);
  const [showAddRobot, setShowAddRobot] = useState(false);

  const [newOrgId, setNewOrgId] = useState(orgId);
  const [newOrgSlug, setNewOrgSlug] = useState(orgId);
  const [newOrgName, setNewOrgName] = useState(`${orgId} Robotics`);

  const [wsId, setWsId] = useState("ws-stg");
  const [wsSlug, setWsSlug] = useState("stg");
  const [wsKind, setWsKind] = useState<"prod" | "stg" | "sim">("stg");
  const [wsName, setWsName] = useState("Staging Floor");

  const [siteId, setSiteId] = useState("");
  const [siteName, setSiteName] = useState("");

  const [robId, setRobId] = useState("");
  const [robSiteId, setRobSiteId] = useState(sites[0]?.site_id ?? "site-munich-1");
  const [robFleetId, setRobFleetId] = useState("fleet-1");
  const [robMw, setRobMw] = useState<MiddlewareKind>("ros2_lyrical");
  const [robDomain, setRobDomain] = useState("45");
  const [robOem, setRobOem] = useState("Clearpath");
  const [robModel, setRobModel] = useState("Husky-V2");
  const [robGateway, setRobGateway] = useState("gw-munich-01");
  const [robUrl, setRobUrl] = useState("");
  const [editingUrlRobotId, setEditingUrlRobotId] = useState<string | null>(null);
  const [editAdapterUrl, setEditAdapterUrl] = useState("");
  const [probeBanner, setProbeBanner] = useState<string | null>(null);

  useEffect(() => {
    const match = sites.find((s) => s.workspace_id === activeWorkspaceId) ?? sites[0];
    if (match) {
      setRobSiteId(match.site_id);
    }
  }, [sites, activeWorkspaceId]);

  const scopedSites = showAllWorkspaces
    ? sites
    : sites.filter((s) => s.workspace_id === activeWorkspaceId);
  const wsRobots = showAllWorkspaces
    ? robots
    : robots.filter((r) => r.workspace_id === activeWorkspaceId);
  const fleetIds = Array.from(new Set(wsRobots.map((r) => r.fleet_id))).sort();
  const scopedRobots =
    selectedFleetFilter === "ALL"
      ? wsRobots
      : wsRobots.filter((r) => r.fleet_id === selectedFleetFilter);

  const onlineCount = scopedRobots.filter((r) => r.active_health_ping_ok).length;
  const staleCount = scopedRobots.filter(
    (r) => !r.active_health_ping_ok || r.telemetry_freshness_ms > 2000
  ).length;
  const estopCount = scopedRobots.filter((r) => r.estop_asserted !== "false").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">
            {mode === "sites" ? "Sites & Operational Readiness" : "Robots & Middleware Fleets"}
          </h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Org: <code>{orgId}</code> • Workspaces: {workspaces.length} • Active short-deadline RPC
            health pings + freshness SLAs
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs">
            <input
              type="checkbox"
              checked={showAllWorkspaces}
              onChange={(e) => setShowAllWorkspaces(e.target.checked)}
            />
            <span>All Workspaces</span>
          </label>
          {mode === "sites" && (
            <>
              {onCreateOrg && (
                <AffectButton size="sm" onClick={() => setShowAddOrg((v) => !v)}>
                  {showAddOrg ? "Close Org Form" : "New Organization"}
                </AffectButton>
              )}
              <AffectButton size="sm" onClick={() => setShowAddWs((v) => !v)}>
                {showAddWs ? "Close Workspace Form" : "New Workspace"}
              </AffectButton>
              <AffectButton size="sm" onClick={() => setShowAddSite((v) => !v)}>
                {showAddSite ? "Close Site Form" : "Create Site"}
              </AffectButton>
            </>
          )}
          <AffectButton size="sm" variant="primary" onClick={() => setShowAddRobot((v) => !v)}>
            {showAddRobot ? "Close Robot Form" : "Register Robot"}
          </AffectButton>
          <AffectButton size="sm" onClick={() => void onRefresh()}>
            Refresh Telemetry
          </AffectButton>
        </div>
      </div>

      {probeBanner && (
        <div
          role="status"
          className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] px-3 py-2 text-xs"
        >
          {probeBanner}
        </div>
      )}

      {(showAddOrg || !hasOrgRecord) && onCreateOrg && (
        <AffectCard
          title={!hasOrgRecord ? "Initialize Organization Tenant" : "Create Organization Tenant"}
          subtitle="Creates PostgreSQL tenant row with active RLS scope"
        >
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void onCreateOrg({
                org_id: newOrgId.trim(),
                slug: newOrgSlug.trim(),
                display_name: newOrgName.trim(),
              }).then(() => setShowAddOrg(false));
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Org ID</span>
              <input
                aria-label="New Organization ID"
                value={newOrgId}
                onChange={(e) => setNewOrgId(e.target.value)}
                required
                className="w-36 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Org Slug</span>
              <input
                aria-label="New Organization Slug"
                value={newOrgSlug}
                onChange={(e) => setNewOrgSlug(e.target.value)}
                required
                className="w-36 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Display Name</span>
              <input
                aria-label="New Organization Name"
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                required
                className="w-48 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <AffectButton type="submit" size="sm" variant="primary">
              Save Organization
            </AffectButton>
          </form>
        </AffectCard>
      )}

      {showAddWs && (
        <AffectCard title="Create Workspace" subtitle="Isolated sim / staging / production scope">
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void onCreateWorkspace({
                workspace_id: wsId.trim(),
                slug: wsSlug.trim(),
                kind: wsKind,
                display_name: wsName.trim(),
              }).then(() => setShowAddWs(false));
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Workspace ID</span>
              <input
                aria-label="Workspace ID"
                value={wsId}
                onChange={(e) => setWsId(e.target.value)}
                required
                className="w-36 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Slug</span>
              <input
                aria-label="Workspace Slug"
                value={wsSlug}
                onChange={(e) => setWsSlug(e.target.value)}
                required
                className="w-28 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Kind</span>
              <select
                aria-label="Workspace Kind"
                value={wsKind}
                onChange={(e) => setWsKind(e.target.value as "prod" | "stg" | "sim")}
                className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              >
                <option value="sim">sim</option>
                <option value="stg">stg</option>
                <option value="prod">prod</option>
              </select>
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Display Name</span>
              <input
                aria-label="Workspace Display Name"
                value={wsName}
                onChange={(e) => setWsName(e.target.value)}
                required
                className="w-44 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <AffectButton type="submit" size="sm" variant="primary">
              Save Workspace
            </AffectButton>
          </form>
        </AffectCard>
      )}

      {showAddSite && (
        <AffectCard
          title="Create Physical or Simulation Site"
          subtitle={`Workspace: ${activeWorkspaceId}`}
        >
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void onCreateSite({
                site_id: siteId.trim() || `site-${Date.now().toString().slice(-4)}`,
                workspace_id: activeWorkspaceId,
                name: siteName.trim() || "New Site",
              }).then(() => {
                setSiteId("");
                setSiteName("");
                setShowAddSite(false);
              });
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Site ID</span>
              <input
                aria-label="New Site ID"
                placeholder="site-bay-2"
                value={siteId}
                onChange={(e) => setSiteId(e.target.value)}
                required
                className="w-40 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Site Name</span>
              <input
                aria-label="New Site Name"
                placeholder="Munich Bay 2"
                value={siteName}
                onChange={(e) => setSiteName(e.target.value)}
                required
                className="w-52 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <AffectButton type="submit" size="sm" variant="primary">
              Save Site
            </AffectButton>
          </form>
        </AffectCard>
      )}

      {showAddRobot && (
        <AffectCard
          title="Register Canonical Robot"
          subtitle="Supports direct adapter URL or outbound-only Edge Gateway pull queue"
        >
          <form
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
            onSubmit={(e) => {
              e.preventDefault();
              void onRegisterRobot({
                robot_id: robId.trim(),
                workspace_id: activeWorkspaceId,
                site_id: robSiteId,
                fleet_id: robFleetId.trim() || "fleet-1",
                middleware: robMw,
                ros_domain_id: Number(robDomain) || 42,
                oem: robOem.trim() || "Generic",
                model: robModel.trim() || "AMR-1",
                gateway_id: robGateway.trim() || undefined,
                adapter_url: robUrl.trim() || undefined,
              }).then(() => {
                setRobId("");
                setRobUrl("");
                setShowAddRobot(false);
              });
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Robot ID</span>
              <input
                aria-label="Register Robot ID"
                placeholder="rob-lyrical-99"
                value={robId}
                onChange={(e) => setRobId(e.target.value)}
                required
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Site ID</span>
              <select
                aria-label="Register Robot Site"
                value={robSiteId}
                onChange={(e) => setRobSiteId(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              >
                {(scopedSites.length > 0 ? scopedSites : sites).map((s) => (
                  <option key={s.site_id} value={s.site_id}>
                    {s.site_id} ({s.name})
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Middleware</span>
              <select
                aria-label="Register Robot Middleware"
                value={robMw}
                onChange={(e) => setRobMw(e.target.value as MiddlewareKind)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              >
                <option value="ros2_lyrical">ros2_lyrical</option>
                <option value="ros2_jazzy">ros2_jazzy</option>
                <option value="ros2_humble">ros2_humble</option>
                <option value="ros1_noetic">ros1_noetic</option>
                <option value="vda5050_v3">vda5050_v3</option>
              </select>
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">ROS Domain ID</span>
              <input
                aria-label="Register Robot Domain ID"
                type="number"
                value={robDomain}
                onChange={(e) => setRobDomain(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">OEM</span>
              <input
                aria-label="Robot OEM"
                value={robOem}
                onChange={(e) => setRobOem(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Model</span>
              <input
                aria-label="Robot Model"
                value={robModel}
                onChange={(e) => setRobModel(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Edge Gateway ID</span>
              <input
                aria-label="Robot Gateway ID"
                value={robGateway}
                onChange={(e) => setRobGateway(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Fleet ID</span>
              <input
                aria-label="Register Robot Fleet"
                placeholder="fleet-1"
                value={robFleetId}
                onChange={(e) => setRobFleetId(e.target.value)}
                required
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Direct Adapter URL (optional)</span>
              <input
                aria-label="Adapter Endpoint URL"
                placeholder="http://127.0.0.1:29220"
                value={robUrl}
                onChange={(e) => setRobUrl(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <div className="sm:col-span-2 lg:col-span-4">
              <AffectButton type="submit" size="sm" variant="primary">
                Save Robot Registration
              </AffectButton>
            </div>
          </form>
        </AffectCard>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <AffectStatTile label="Active Sites" value={scopedSites.length} hint="Tenant-isolated" />
        <AffectStatTile label="Healthy Robots" value={onlineCount} hint="Active health RPC OK" />
        <AffectStatTile
          label="Stale / Unpinged"
          value={staleCount}
          hint="Blocked from unsafe actuation"
        />
        <AffectStatTile label="E-Stop Asserted" value={estopCount} hint="Safety-exempt state" />
      </div>

      {mode === "sites" && (
        <AffectCard title="Registered Sites" subtitle="Scoped to active organization workspace">
          {scopedSites.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">
              No sites registered in workspace <code>{activeWorkspaceId}</code> yet.
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {scopedSites.map((s) => (
                <div
                  key={s.site_id}
                  className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
                >
                  <div className="flex items-center justify-between">
                    <strong className="text-sm">{s.name}</strong>
                    <AffectBadge tone="success">{s.timezone}</AffectBadge>
                  </div>
                  <div className="mt-1 text-xs text-[var(--aui-ink-muted)]">
                    ID: <code>{s.site_id}</code> • Workspace: <code>{s.workspace_id}</code>
                  </div>
                </div>
              ))}
            </div>
          )}
        </AffectCard>
      )}

      <AffectCard
        title="Fleet Inventory & Truthful Health"
        subtitle="ROS 2 Lyrical/Jazzy primary, isolated ROS 1 Noetic bridge, VDA 5050 interop"
        action={
          <label className="flex items-center gap-1.5 text-xs">
            <span className="text-[var(--aui-ink-muted)]">Fleet:</span>
            <select
              aria-label="Filter by Fleet"
              value={selectedFleetFilter}
              onChange={(e) => setSelectedFleetFilter(e.target.value)}
              className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
            >
              <option value="ALL">All Fleets</option>
              {fleetIds.map((fid) => (
                <option key={fid} value={fid}>
                  {fid}
                </option>
              ))}
            </select>
          </label>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--aui-border)] text-xs text-[var(--aui-ink-muted)]">
                <th className="py-2 pr-3">Robot ID</th>
                <th className="py-2 pr-3">Fleet</th>
                <th className="py-2 pr-3">Middleware</th>
                <th className="py-2 pr-3">Domain</th>
                <th className="py-2 pr-3">Freshness</th>
                <th className="py-2 pr-3">Health Ping</th>
                <th className="py-2 pr-3">E-Stop</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--aui-border)]">
              {scopedRobots.map((r) => {
                const stale = !r.active_health_ping_ok || r.telemetry_freshness_ms > 2000;
                return (
                  <tr key={r.robot_id}>
                    <td className="py-2.5 pr-3 font-medium">
                      <code>{r.robot_id}</code>
                    </td>
                    <td className="py-2.5 pr-3">
                      <AffectBadge tone="neutral">{r.fleet_id}</AffectBadge>
                    </td>
                    <td className="py-2.5 pr-3">
                      <AffectBadge tone={middlewareBadge(r.middleware)}>{r.middleware}</AffectBadge>
                    </td>
                    <td className="tabular-nums py-2.5 pr-3">{r.ros_domain_id ?? "N/A"}</td>
                    <td className="tabular-nums py-2.5 pr-3">
                      <AffectBadge tone={stale ? "warning" : "success"}>
                        {r.telemetry_freshness_ms} ms
                      </AffectBadge>
                    </td>
                    <td className="py-2.5 pr-3">
                      <AffectBadge tone={r.active_health_ping_ok ? "success" : "danger"}>
                        {r.active_health_ping_ok ? "AVAILABLE" : "UNAVAILABLE"}
                      </AffectBadge>
                    </td>
                    <td className="py-2.5 pr-3">
                      <AffectBadge tone={r.estop_asserted === "false" ? "neutral" : "danger"}>
                        {r.estop_asserted}
                      </AffectBadge>
                    </td>
                    <td className="flex flex-wrap gap-2 py-2.5">
                      <AffectButton
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          void onProbeRobot(r.robot_id).then((res) => {
                            setProbeBanner(
                              res.reachable
                                ? `Live probe succeeded for ${r.robot_id}`
                                : `Probe for ${r.robot_id}: unavailable (${res.error ?? "stale/offline"})`
                            );
                          });
                        }}
                      >
                        Probe Health
                      </AffectButton>
                      {onSetAdapterUrl && (
                        editingUrlRobotId === r.robot_id ? (
                          <form
                            className="flex items-center gap-1"
                            onSubmit={(e) => {
                              e.preventDefault();
                              if (!editAdapterUrl.trim()) return;
                              void onSetAdapterUrl(r.robot_id, editAdapterUrl.trim()).then(() => {
                                setProbeBanner(
                                  `Updated adapter endpoint for ${r.robot_id} to ${editAdapterUrl.trim()}`
                                );
                                setEditingUrlRobotId(null);
                                setEditAdapterUrl("");
                              });
                            }}
                          >
                            <input
                              aria-label={`Adapter URL for ${r.robot_id}`}
                              placeholder="http://127.0.0.1:29220"
                              value={editAdapterUrl}
                              onChange={(e) => setEditAdapterUrl(e.target.value)}
                              className="w-44 rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-0.5 text-xs"
                            />
                            <AffectButton type="submit" size="sm" variant="primary">
                              Save URL
                            </AffectButton>
                          </form>
                        ) : (
                          <AffectButton
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setEditingUrlRobotId(r.robot_id);
                              setEditAdapterUrl("");
                            }}
                          >
                            Set Endpoint
                          </AffectButton>
                        )
                      )}
                      {r.estop_asserted === "false" ? (
                        <AffectButton
                          size="sm"
                          variant="danger"
                          onClick={() => void onEstop(r.robot_id)}
                        >
                          Assert E-Stop
                        </AffectButton>
                      ) : (
                        <AffectButton
                          size="sm"
                          variant="secondary"
                          onClick={() => void onClearEstop(r.robot_id)}
                        >
                          Clear E-Stop
                        </AffectButton>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </AffectCard>
    </div>
  );
}

export function MissionsAndApprovalsPage({
  robots,
  missions,
  onCreateMission,
  onApprove,
  onDispatch,
  onCancel,
  onReconcile,
  onInspectEvidence,
  onRefresh,
  mode,
}: {
  robots: CanonicalRobot[];
  missions: MissionApiRecord[];
  onCreateMission: (p: {
    robotId: string;
    linearMps: number;
    riskClass: RiskClass;
  }) => Promise<void>;
  onApprove: (missionId: string, decision: "approve" | "reject") => Promise<void>;
  onDispatch: (missionId: string) => Promise<void>;
  onCancel: (missionId: string) => Promise<void>;
  onReconcile: (
    missionId: string,
    resolution: "succeeded" | "failed" | "cancelled",
    note: string
  ) => Promise<void>;
  onInspectEvidence: (missionId: string) => Promise<{
    mission_id: string;
    state: string;
    evidence: MissionApiRecord["evidence"];
    telemetry_artifacts: TelemetryArtifactSummary[];
    mcap_frames: Record<string, unknown>[];
  }>;
  onRefresh?: () => Promise<void>;
  mode: "missions" | "approvals";
}) {
  const [selectedRobot, setSelectedRobot] = useState(robots[0]?.robot_id ?? "rob-lyrical-01");
  const [linearMps, setLinearMps] = useState("0.6");
  const [riskClass, setRiskClass] = useState<RiskClass>("high_risk_actuation");
  const [reconcileRes, setReconcileRes] = useState<"succeeded" | "failed" | "cancelled">("succeeded");
  const [reconcileNote, setReconcileNote] = useState("Verified via operator console");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [evidenceDetail, setEvidenceDetail] = useState<{
    mission_id: string;
    evidence: MissionApiRecord["evidence"];
    telemetry_artifacts: TelemetryArtifactSummary[];
    mcap_frames: Record<string, unknown>[];
  } | null>(null);

  useEffect(() => {
    if (robots.length > 0 && !robots.some((r) => r.robot_id === selectedRobot)) {
      setSelectedRobot(robots[0].robot_id);
    }
  }, [robots, selectedRobot]);

  const filteredMissions =
    mode === "approvals"
      ? missions.filter((m) => m.state === "PENDING_APPROVAL" || m.reconciliation_required)
      : missions;
  const visibleMissions = [...filteredMissions].sort((a, b) =>
    b.updated_at.localeCompare(a.updated_at)
  );

  const stateTone = (st: string) => {
    if (st === "SUCCEEDED") return "success" as const;
    if (st === "PENDING_APPROVAL" || st === "RECONCILIATION_REQUIRED" || st === "OUTCOME_UNKNOWN")
      return "warning" as const;
    if (st === "FAILED" || st === "REJECTED" || st === "TIMED_OUT") return "danger" as const;
    return "accent" as const;
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">
          {mode === "missions"
            ? "16-State Mission Control"
            : "Human Approval Inbox & Reconciliation"}
        </h1>
        <p className="text-xs text-[var(--aui-ink-muted)]">
          SHA-256 bound single-use approvals, fencing tokens, MCAP flight evidence &amp;
          OUTCOME_UNKNOWN reconciliation
        </p>
      </div>

      {mode === "missions" && (
        <AffectCard title="Propose Bounded Mission" subtitle="Validated against robot envelope">
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void onCreateMission({
                robotId: selectedRobot || (robots[0]?.robot_id ?? "rob-lyrical-01"),
                linearMps: Number(linearMps) || 0.5,
                riskClass,
              });
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Target Robot</span>
              <select
                aria-label="Target Robot"
                value={selectedRobot}
                onChange={(e) => setSelectedRobot(e.target.value)}
                className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              >
                {robots.map((r) => (
                  <option key={r.robot_id} value={r.robot_id}>
                    {r.robot_id} ({r.middleware})
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Velocity (m/s)</span>
              <input
                aria-label="Linear velocity meters per second"
                type="number"
                step="0.1"
                min="0.1"
                max="10"
                value={linearMps}
                onChange={(e) => setLinearMps(e.target.value)}
                className="w-28 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Risk Class</span>
              <select
                aria-label="Risk Class"
                value={riskClass}
                onChange={(e) => setRiskClass(e.target.value as RiskClass)}
                className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              >
                <option value="low_motion">low_motion</option>
                <option value="high_risk_actuation">high_risk_actuation</option>
                <option value="destructive">destructive</option>
              </select>
            </label>
            <AffectButton type="submit" variant="primary">
              Create Mission
            </AffectButton>
          </form>
        </AffectCard>
      )}

      {evidenceDetail && (
        <AffectCard
          title={`Mission Evidence & MCAP Trace (${evidenceDetail.mission_id})`}
          subtitle="Immutable execution postconditions + stored MCAP flight records"
          action={
            <AffectButton size="sm" onClick={() => setEvidenceDetail(null)}>
              Close Evidence
            </AffectButton>
          }
        >
          <div className="space-y-2 text-xs">
            <div>
              Postcondition Verified:{" "}
              <strong>{String(evidenceDetail.evidence?.postcondition_verified ?? false)}</strong>{" "}
              • Fencing Token: <code>{evidenceDetail.evidence?.fencing_token ?? "N/A"}</code>
            </div>
            {evidenceDetail.evidence?.observed_pose && (
              <div>
                Observed Pose:{" "}
                <code>{JSON.stringify(evidenceDetail.evidence.observed_pose)}</code>
              </div>
            )}
            {evidenceDetail.evidence?.mcap_artifact_uri && (
              <div>
                MCAP Artifact URI: <code>{evidenceDetail.evidence.mcap_artifact_uri}</code> • SHA-256:{" "}
                <code>{evidenceDetail.evidence.mcap_sha256?.slice(0, 16)}…</code>
              </div>
            )}
            <div>Decoded MCAP Frames ({evidenceDetail.mcap_frames.length}):</div>
            <pre
              tabIndex={0}
              aria-label={`Decoded MCAP frames for ${evidenceDetail.mission_id}`}
              className="max-h-40 overflow-auto rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-2 font-mono text-[11px]"
            >
              {JSON.stringify(evidenceDetail.mcap_frames, null, 2)}
            </pre>
          </div>
        </AffectCard>
      )}

      <AffectCard
        title="Mission Queue"
        subtitle={`${visibleMissions.length} mission(s)`}
        action={
          onRefresh && (
            <AffectButton size="sm" onClick={() => void onRefresh()}>
              Refresh Queue
            </AffectButton>
          )
        }
      >
        <div className="space-y-3">
          {visibleMissions.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">No missions matching this view.</p>
          ) : (
            visibleMissions.map((m) => (
              <div
                key={m.mission_id}
                data-robot-id={m.robot_id}
                data-mission-state={m.state}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <strong className="text-sm">
                      <code>{m.mission_id}</code>
                    </strong>
                    <AffectBadge tone={stateTone(m.state)}>{m.state}</AffectBadge>
                    <AffectBadge tone="neutral">{m.robot_id}</AffectBadge>
                    {m.fencing_token !== null && (
                      <span className="tabular-nums text-xs text-[var(--aui-ink-muted)]">
                        Fence #{m.fencing_token}
                      </span>
                    )}
                  </div>
                  {m.approval && (
                    <div className="text-xs text-[var(--aui-ink-muted)]">
                      SHA-256 Digest: <code>{m.approval.payload_sha256.slice(0, 16)}…</code> (
                      {m.approval.status})
                    </div>
                  )}
                  {m.evidence?.mcap_sha256 && (
                    <div className="text-xs text-[var(--aui-ink-muted)]">
                      MCAP Recorded: <code>{m.evidence.mcap_sha256.slice(0, 16)}…</code>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {m.state === "PENDING_APPROVAL" && (
                    <>
                      <AffectButton
                        size="sm"
                        variant="primary"
                        disabled={busyId === m.mission_id}
                        onClick={() => {
                          setBusyId(m.mission_id);
                          void onApprove(m.mission_id, "approve").finally(() => setBusyId(null));
                        }}
                      >
                        Approve (SHA-256)
                      </AffectButton>
                      <AffectButton
                        size="sm"
                        variant="secondary"
                        disabled={busyId === m.mission_id}
                        onClick={() => {
                          setBusyId(m.mission_id);
                          void onApprove(m.mission_id, "reject").finally(() => setBusyId(null));
                        }}
                      >
                        Reject
                      </AffectButton>
                    </>
                  )}
                  {m.state === "APPROVED" && (
                    <AffectButton
                      size="sm"
                      variant="primary"
                      disabled={busyId === m.mission_id}
                      onClick={() => {
                        setBusyId(m.mission_id);
                        void onDispatch(m.mission_id).finally(() => setBusyId(null));
                      }}
                    >
                      Dispatch Step
                    </AffectButton>
                  )}
                  {m.evidence && (
                    <AffectButton
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        void onInspectEvidence(m.mission_id).then((ev) => setEvidenceDetail(ev));
                      }}
                    >
                      Inspect Evidence
                    </AffectButton>
                  )}
                  {m.reconciliation_required && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <select
                        aria-label={`Reconcile resolution for ${m.mission_id}`}
                        value={reconcileRes}
                        onChange={(e) =>
                          setReconcileRes(e.target.value as "succeeded" | "failed" | "cancelled")
                        }
                        className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
                      >
                        <option value="succeeded">succeeded</option>
                        <option value="failed">failed</option>
                        <option value="cancelled">cancelled</option>
                      </select>
                      <input
                        aria-label={`Reconcile note for ${m.mission_id}`}
                        value={reconcileNote}
                        onChange={(e) => setReconcileNote(e.target.value)}
                        className="w-40 rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
                      />
                      <AffectButton
                        size="sm"
                        variant="primary"
                        onClick={() =>
                          void onReconcile(
                            m.mission_id,
                            reconcileRes,
                            reconcileNote.trim() || "Verified via console"
                          )
                        }
                      >
                        Reconcile Postcondition
                      </AffectButton>
                    </div>
                  )}
                  {(m.state === "APPROVED" || m.state === "RUNNING") && (
                    <AffectButton
                      size="sm"
                      variant="danger"
                      onClick={() => void onCancel(m.mission_id)}
                    >
                      Abort
                    </AffectButton>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </AffectCard>
    </div>
  );
}
