import { Select } from "../components/ui/select";
import { Checkbox, Segmented, Sheet } from "../components/ui/primitives";
import { useEffect, useState } from "react";
import {
  Bot,
  Building2,
  ChevronDown,
  Clock,
  FileSearch,
  Inbox,
  MapPin,
  Plus,
  RefreshCw,
} from "lucide-react";
import {
  AffectBadge,
  AffectButton,
  AffectCard,
  AffectStatTile,
  CodeBlock,
  ConfirmAction,
  EmptyState,
  Field,
  KeyValue,
  Notice,
  PageHeader,
  StatusDot,
  inputClass,
  relativeTime,
  shortHash,
  tableClass,
  tdClass,
  thClass,
  type BadgeTone,
} from "../components/affect/AffectPrimitives";
import { MissionLifecycleDiagram, MissionProgress } from "../components/Diagrams";
import type {
  CanonicalRobot,
  MiddlewareKind,
  MissionApiRecord,
  MissionState,
  RiskClass,
  SiteSummary,
  TelemetryArtifactSummary,
  WorkspaceSummary,
} from "../lib/api";

const MW_LABEL: Record<string, string> = {
  ros2_lyrical: "ROS 2 Lyrical",
  ros2_jazzy: "ROS 2 Jazzy",
  ros2_humble: "ROS 2 Humble",
  ros1_noetic: "ROS 1 Noetic",
  vda5050_v3: "VDA 5050 v3",
};

function middlewareTone(mw: string): BadgeTone {
  if (mw === "ros2_lyrical" || mw === "ros2_jazzy") return "accent";
  if (mw === "ros1_noetic") return "warning";
  return "neutral";
}

function isStale(r: CanonicalRobot) {
  return !r.active_health_ping_ok || r.telemetry_freshness_ms > 2000;
}

const KIND_TONE: Record<string, BadgeTone> = { sim: "sim", stg: "warning", prod: "danger" };

/* ================================================================== */
/* Sites & Robots                                                      */
/* ================================================================== */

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
  onCreateWorkspace: (p: { workspace_id: string; slug: string; kind: "prod" | "stg" | "sim"; display_name: string }) => Promise<void>;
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
  const [sheet, setSheet] = useState<null | "org" | "ws" | "site" | "robot">(null);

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
  const [probing, setProbing] = useState<string | null>(null);

  useEffect(() => {
    const match = sites.find((s) => s.workspace_id === activeWorkspaceId) ?? sites[0];
    if (match) setRobSiteId(match.site_id);
  }, [sites, activeWorkspaceId]);

  const scopedSites = showAllWorkspaces ? sites : sites.filter((s) => s.workspace_id === activeWorkspaceId);
  const wsRobots = showAllWorkspaces ? robots : robots.filter((r) => r.workspace_id === activeWorkspaceId);
  const fleetIds = Array.from(new Set(wsRobots.map((r) => r.fleet_id))).sort();
  const scopedRobots = selectedFleetFilter === "ALL" ? wsRobots : wsRobots.filter((r) => r.fleet_id === selectedFleetFilter);

  const onlineCount = scopedRobots.filter((r) => r.active_health_ping_ok).length;
  const staleCount = scopedRobots.filter(isStale).length;
  const estopCount = scopedRobots.filter((r) => r.estop_asserted !== "false").length;
  const wsName_ = (id: string) => workspaces.find((w) => w.workspace_id === id)?.display_name ?? id;

  const close = () => setSheet(null);

  const scopeToggle = (
    <Checkbox checked={showAllWorkspaces} onCheckedChange={setShowAllWorkspaces} label="All Workspaces" />
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={mode === "sites" ? "Sites" : "Robots"}
        description={
          mode === "sites"
            ? "Organizations, workspaces and the physical or simulated sites your robots belong to."
            : "Every robot, its health and its safety state. Only robots with a passing health check can run missions."
        }
        actions={
          <>
            {mode === "sites" && (
              <>
                {onCreateOrg && (
                  <AffectButton size="sm" onClick={() => setSheet("org")}>
                    <Building2 className="h-4 w-4" aria-hidden="true" />
                    New Organization
                  </AffectButton>
                )}
                <AffectButton size="sm" onClick={() => setSheet("ws")}>
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  New Workspace
                </AffectButton>
                <AffectButton size="sm" onClick={() => setSheet("site")}>
                  <MapPin className="h-4 w-4" aria-hidden="true" />
                  Create Site
                </AffectButton>
              </>
            )}
            <AffectButton size="sm" variant="primary" onClick={() => setSheet("robot")}>
              <Bot className="h-4 w-4" aria-hidden="true" />
              Register Robot
            </AffectButton>
            <AffectButton size="sm" variant="ghost" aria-label="Refresh Telemetry" title="Refresh" onClick={() => void onRefresh()}>
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
            </AffectButton>
          </>
        }
      />

      {probeBanner && (
        <Notice role="status" tone={probeBanner.startsWith("Live probe succeeded") || probeBanner.startsWith("Updated") ? "success" : "warning"}
          action={<AffectButton size="sm" variant="ghost" onClick={() => setProbeBanner(null)}>Dismiss</AffectButton>}>
          {probeBanner}
        </Notice>
      )}

      {!hasOrgRecord && onCreateOrg && (
        <AffectCard title="Initialize Organization Tenant" subtitle="This organization has no tenant record yet. Create it to start adding workspaces, sites and robots.">
          <form
            className="grid gap-4 sm:grid-cols-[1fr_1fr_1.4fr_auto] sm:items-end"
            onSubmit={(e) => {
              e.preventDefault();
              void onCreateOrg({ org_id: newOrgId.trim(), slug: newOrgSlug.trim(), display_name: newOrgName.trim() });
            }}
          >
            <Field label="Org ID">
              <input aria-label="New Organization ID" value={newOrgId} onChange={(e) => setNewOrgId(e.target.value)} required className={inputClass} />
            </Field>
            <Field label="Slug">
              <input aria-label="New Organization Slug" value={newOrgSlug} onChange={(e) => setNewOrgSlug(e.target.value)} required className={inputClass} />
            </Field>
            <Field label="Display name">
              <input aria-label="New Organization Name" value={newOrgName} onChange={(e) => setNewOrgName(e.target.value)} required className={inputClass} />
            </Field>
            <AffectButton type="submit" variant="primary">
              Save Organization
            </AffectButton>
          </form>
        </AffectCard>
      )}

      {mode === "sites" ? (
        <>
          <section aria-label="Workspaces" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {workspaces.map((w) => {
              const n = robots.filter((r) => r.workspace_id === w.workspace_id).length;
              const sN = sites.filter((s) => s.workspace_id === w.workspace_id).length;
              const isActive = w.workspace_id === activeWorkspaceId;
              return (
                <div
                  key={w.workspace_id}
                  className={`rounded-[var(--aui-radius)] border bg-surface p-4 ${isActive ? "border-accent ring-2 ring-[var(--aui-accent-soft)]" : "border-line"}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-semibold">{w.display_name}</div>
                    <AffectBadge tone={KIND_TONE[w.kind]}>{w.kind}</AffectBadge>
                  </div>
                  <div className="mt-1 font-mono text-xs text-faint">{w.workspace_id}</div>
                  <div className="mt-3 flex gap-4 text-[13px] text-muted">
                    <span>{sN} site(s)</span>
                    <span>{n} robot(s)</span>
                    {isActive && <span className="font-semibold text-accent">Active</span>}
                  </div>
                </div>
              );
            })}
          </section>

          <AffectCard title="Registered Sites" subtitle={showAllWorkspaces ? "All workspaces" : `Workspace: ${wsName_(activeWorkspaceId)}`} action={scopeToggle}>
            {scopedSites.length === 0 ? (
              <EmptyState
                icon={<MapPin className="h-8 w-8" aria-hidden="true" />}
                title="No sites in this workspace yet"
                action={<AffectButton size="sm" variant="primary" onClick={() => setSheet("site")}>Create Site</AffectButton>}
              >
                Sites group robots by location and time zone.
              </EmptyState>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {scopedSites.map((s) => {
                  const siteRobots = robots.filter((r) => r.site_id === s.site_id);
                  const ok = siteRobots.filter((r) => !isStale(r) && r.estop_asserted === "false").length;
                  return (
                    <div key={s.site_id} className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-semibold">{s.name}</div>
                          <div className="mt-0.5 font-mono text-xs text-faint">{s.site_id}</div>
                        </div>
                        <AffectBadge tone="neutral">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {s.timezone}
                        </AffectBadge>
                      </div>
                      <div className="mt-3 text-[13px] text-muted">
                        {siteRobots.length === 0 ? "No robots registered" : `${ok} of ${siteRobots.length} robots ready`}
                      </div>
                      {siteRobots.length > 0 && (
                        <ul className="mt-2.5 flex flex-wrap gap-1.5">
                          {siteRobots.map((r) => (
                            <li key={r.robot_id} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-2 py-0.5 font-mono text-[11px]">
                              <StatusDot tone={r.estop_asserted !== "false" ? "danger" : isStale(r) ? "warning" : "success"} />
                              {r.robot_id}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </AffectCard>
        </>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <AffectStatTile label="Robots" value={scopedRobots.length} hint={`${scopedSites.length} site(s)`} />
            <AffectStatTile label="Healthy" value={onlineCount} hint="Active health check OK" tone={onlineCount ? "success" : undefined} />
            <AffectStatTile label="Stale / Unpinged" value={staleCount} hint="Blocked from actuation" tone={staleCount ? "warning" : undefined} />
            <AffectStatTile label="E-Stop Asserted" value={estopCount} hint="Missions blocked" tone={estopCount ? "danger" : undefined} />
          </div>

          <AffectCard
            title="Fleet Inventory"
            subtitle="Health is only “available” after an active check passes and telemetry is under 2 s old."
            padded={false}
            action={
              <>
                {scopeToggle}
                <label className="inline-flex items-center gap-2 text-[13px] text-muted">
                  <span>Fleet</span>
                  <Select
                    aria-label="Filter by Fleet"
                    value={selectedFleetFilter}
                    onValueChange={(v) => setSelectedFleetFilter(v)}
                  >
                    <option value="ALL">All Fleets</option>
                    {fleetIds.map((fid) => (
                      <option key={fid} value={fid}>
                        {fid}
                      </option>
                    ))}
                  </Select>
                </label>
              </>
            }
          >
            {scopedRobots.length === 0 ? (
              <div className="p-5">
                <EmptyState
                  icon={<Bot className="h-8 w-8" aria-hidden="true" />}
                  title="No robots in this view"
                  action={<AffectButton size="sm" variant="primary" onClick={() => setSheet("robot")}>Register Robot</AffectButton>}
                >
                  Register a robot, or tick “All Workspaces” to see robots elsewhere.
                </EmptyState>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className={tableClass}>
                  <caption className="sr-only">Robots and their health and safety state</caption>
                  <thead>
                    <tr>
                      <th className={thClass}>Robot</th>
                      <th className={thClass}>Fleet</th>
                      <th className={thClass}>Middleware</th>
                      <th className={thClass}>Health</th>
                      <th className={thClass}>E-Stop</th>
                      <th className={`${thClass} text-right`}>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scopedRobots.map((r) => {
                      const stale = isStale(r);
                      const stopped = r.estop_asserted !== "false";
                      return (
                        <tr key={r.robot_id} className="hover:bg-subtle/60">
                          <td className={tdClass}>
                            <div className="flex items-center gap-2.5">
                              <StatusDot tone={stopped ? "danger" : stale ? "warning" : "success"} live={!stopped && !stale} />
                              <div>
                                <code className="text-[13px] font-semibold">{r.robot_id}</code>
                                <div className="text-xs text-muted">
                                  {r.gateway_id} · domain {r.ros_domain_id ?? "—"}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className={tdClass}>
                            <span className="text-[13px]">{r.fleet_id}</span>
                          </td>
                          <td className={tdClass}>
                            <AffectBadge tone={middlewareTone(r.middleware)}>{MW_LABEL[r.middleware] ?? r.middleware}</AffectBadge>
                          </td>
                          <td className={tdClass}>
                            <div className="flex flex-col items-start gap-1">
                              <AffectBadge tone={r.active_health_ping_ok ? "success" : "danger"}>
                                {r.active_health_ping_ok ? "AVAILABLE" : "UNAVAILABLE"}
                              </AffectBadge>
                              <span className={`tabular-nums text-xs ${stale ? "text-warn" : "text-muted"}`}>{r.telemetry_freshness_ms} ms</span>
                            </div>
                          </td>
                          <td className={tdClass}>
                            <AffectBadge tone={stopped ? "danger" : "neutral"}>{stopped ? "Asserted" : "Clear"}</AffectBadge>
                          </td>
                          <td className={`${tdClass} text-right`}>
                            <div className="flex flex-wrap items-center justify-end gap-2">
                              <AffectButton
                                size="sm"
                                disabled={probing === r.robot_id}
                                onClick={() => {
                                  setProbing(r.robot_id);
                                  void onProbeRobot(r.robot_id)
                                    .then((res) =>
                                      setProbeBanner(
                                        res.reachable
                                          ? `Live probe succeeded for ${r.robot_id}`
                                          : `Probe for ${r.robot_id}: unavailable (${res.error ?? "stale/offline"})`
                                      )
                                    )
                                    .catch((err: Error) => setProbeBanner(`Probe for ${r.robot_id}: unavailable (${err.message})`))
                                    .finally(() => setProbing(null));
                                }}
                              >
                                Probe Health
                              </AffectButton>
                              {onSetAdapterUrl &&
                                (editingUrlRobotId === r.robot_id ? (
                                  <form
                                    className="flex items-center gap-1.5"
                                    onSubmit={(e) => {
                                      e.preventDefault();
                                      if (!editAdapterUrl.trim()) return;
                                      void onSetAdapterUrl(r.robot_id, editAdapterUrl.trim()).then(() => {
                                        setProbeBanner(`Updated adapter endpoint for ${r.robot_id} to ${editAdapterUrl.trim()}`);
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
                                      className="h-8 w-48 rounded-[var(--aui-radius-sm)] border border-line-strong bg-surface px-2 text-xs"
                                    />
                                    <AffectButton type="submit" size="sm" variant="primary">
                                      Save URL
                                    </AffectButton>
                                  </form>
                                ) : (
                                  <AffectButton size="sm" variant="ghost" onClick={() => { setEditingUrlRobotId(r.robot_id); setEditAdapterUrl(""); }}>
                                    Set Endpoint
                                  </AffectButton>
                                ))}
                              {!stopped ? (
                                <AffectButton size="sm" variant="danger" onClick={() => void onEstop(r.robot_id)}>
                                  Assert E-Stop
                                </AffectButton>
                              ) : (
                                <ConfirmAction
                                  label="Clear E-Stop"
                                  prompt={`Area around ${r.robot_id} is clear?`}
                                  confirmLabel="Confirm clear"
                                  confirmVariant="primary"
                                  onConfirm={() => void onClearEstop(r.robot_id)}
                                />
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </AffectCard>
        </>
      )}

      {/* ---------------- Sheets ---------------- */}
      <Sheet open={sheet === "org" && !!onCreateOrg} onClose={close} title="Create organization" description="Creates a new tenant with its own row-level security scope.">
        <form
          id="org-form"
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void onCreateOrg?.({ org_id: newOrgId.trim(), slug: newOrgSlug.trim(), display_name: newOrgName.trim() }).then(close);
          }}
        >
          <Field label="Organization ID" hint="Stable identifier, e.g. org-acme.">
            <input aria-label="New Organization ID" value={newOrgId} onChange={(e) => setNewOrgId(e.target.value)} required className={inputClass} />
          </Field>
          <Field label="Slug">
            <input aria-label="New Organization Slug" value={newOrgSlug} onChange={(e) => setNewOrgSlug(e.target.value)} required className={inputClass} />
          </Field>
          <Field label="Display name">
            <input aria-label="New Organization Name" value={newOrgName} onChange={(e) => setNewOrgName(e.target.value)} required className={inputClass} />
          </Field>
          <AffectButton type="submit" variant="primary">
            Save Organization
          </AffectButton>
        </form>
      </Sheet>

      <Sheet open={sheet === "ws"} onClose={close} title="Create workspace" description="Workspaces separate simulation, staging and production.">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void onCreateWorkspace({ workspace_id: wsId.trim(), slug: wsSlug.trim(), kind: wsKind, display_name: wsName.trim() }).then(close);
          }}
        >
          <Field label="Kind" hint="Production workspaces move real robots and show a red banner.">
            <Select aria-label="Workspace Kind" value={wsKind} onValueChange={(v) => setWsKind(v as "prod" | "stg" | "sim")}>
              <option value="sim">sim — simulation</option>
              <option value="stg">stg — staging</option>
              <option value="prod">prod — production</option>
            </Select>
          </Field>
          <Field label="Workspace ID">
            <input aria-label="Workspace ID" value={wsId} onChange={(e) => setWsId(e.target.value)} required className={inputClass} />
          </Field>
          <Field label="Slug">
            <input aria-label="Workspace Slug" value={wsSlug} onChange={(e) => setWsSlug(e.target.value)} required className={inputClass} />
          </Field>
          <Field label="Display name">
            <input aria-label="Workspace Display Name" value={wsName} onChange={(e) => setWsName(e.target.value)} required className={inputClass} />
          </Field>
          <AffectButton type="submit" variant="primary">
            Save Workspace
          </AffectButton>
        </form>
      </Sheet>

      <Sheet open={sheet === "site"} onClose={close} title="Create site" description={`New site in workspace ${wsName_(activeWorkspaceId)}.`}>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void onCreateSite({
              site_id: siteId.trim() || `site-${Date.now().toString().slice(-4)}`,
              workspace_id: activeWorkspaceId,
              name: siteName.trim() || "New Site",
            }).then(() => {
              setSiteId("");
              setSiteName("");
              close();
            });
          }}
        >
          <Field label="Site ID">
            <input aria-label="New Site ID" placeholder="site-bay-2" value={siteId} onChange={(e) => setSiteId(e.target.value)} required className={inputClass} />
          </Field>
          <Field label="Site name">
            <input aria-label="New Site Name" placeholder="Munich Bay 2" value={siteName} onChange={(e) => setSiteName(e.target.value)} required className={inputClass} />
          </Field>
          <AffectButton type="submit" variant="primary">
            Save Site
          </AffectButton>
        </form>
      </Sheet>

      <Sheet open={sheet === "robot"} onClose={close} title="Register robot" description={`Adds a robot to workspace ${wsName_(activeWorkspaceId)}. It stays unavailable until a health check passes.`}>
        <form
          className="space-y-5"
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
              close();
            });
          }}
        >
          <fieldset className="space-y-4">
            <legend className="mb-3 text-xs font-semibold tracking-wider text-faint uppercase">Identity</legend>
            <Field label="Robot ID">
              <input aria-label="Register Robot ID" placeholder="rob-lyrical-99" value={robId} onChange={(e) => setRobId(e.target.value)} required className={inputClass} />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="OEM">
                <input aria-label="Robot OEM" value={robOem} onChange={(e) => setRobOem(e.target.value)} className={inputClass} />
              </Field>
              <Field label="Model">
                <input aria-label="Robot Model" value={robModel} onChange={(e) => setRobModel(e.target.value)} className={inputClass} />
              </Field>
            </div>
          </fieldset>
          <fieldset className="space-y-4">
            <legend className="mb-3 text-xs font-semibold tracking-wider text-faint uppercase">Placement</legend>
            <Field label="Site">
              <Select aria-label="Register Robot Site" value={robSiteId} onValueChange={(v) => setRobSiteId(v)}>
                {(scopedSites.length > 0 ? scopedSites : sites).map((s) => (
                  <option key={s.site_id} value={s.site_id}>
                    {s.name} ({s.site_id})
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Fleet ID">
              <input aria-label="Register Robot Fleet" placeholder="fleet-1" value={robFleetId} onChange={(e) => setRobFleetId(e.target.value)} required className={inputClass} />
            </Field>
          </fieldset>
          <fieldset className="space-y-4">
            <legend className="mb-3 text-xs font-semibold tracking-wider text-faint uppercase">Connection</legend>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Middleware">
                <Select aria-label="Register Robot Middleware" value={robMw} onValueChange={(v) => setRobMw(v as MiddlewareKind)}>
                  <option value="ros2_lyrical">ROS 2 Lyrical</option>
                  <option value="ros2_jazzy">ROS 2 Jazzy</option>
                  <option value="ros2_humble">ROS 2 Humble</option>
                  <option value="ros1_noetic">ROS 1 Noetic</option>
                  <option value="vda5050_v3">VDA 5050 v3</option>
                </Select>
              </Field>
              <Field label="ROS domain ID">
                <input aria-label="Register Robot Domain ID" type="number" value={robDomain} onChange={(e) => setRobDomain(e.target.value)} className={inputClass} />
              </Field>
            </div>
            <Field label="Edge gateway ID" hint="Recommended in production: the gateway pulls commands over outbound mTLS.">
              <input aria-label="Robot Gateway ID" value={robGateway} onChange={(e) => setRobGateway(e.target.value)} className={inputClass} />
            </Field>
            <Field label="Direct adapter URL (optional)" hint="For development: the control plane calls the adapter directly.">
              <input aria-label="Adapter Endpoint URL" placeholder="http://127.0.0.1:29220" value={robUrl} onChange={(e) => setRobUrl(e.target.value)} className={inputClass} />
            </Field>
          </fieldset>
          <AffectButton type="submit" variant="primary">
            Save Robot Registration
          </AffectButton>
        </form>
      </Sheet>
    </div>
  );
}

/* ================================================================== */
/* Missions & Approvals                                                */
/* ================================================================== */

function stateTone(st: string): BadgeTone {
  if (st === "SUCCEEDED") return "success";
  if (st === "PENDING_APPROVAL" || st === "RECONCILIATION_REQUIRED" || st === "OUTCOME_UNKNOWN" || st === "TIMED_OUT") return "warning";
  if (st === "FAILED" || st === "REJECTED") return "danger";
  if (st === "CANCELLED") return "neutral";
  return "accent";
}

const ABORTABLE: MissionState[] = ["APPROVED", "QUEUED", "RUNNING", "PAUSED", "PAUSE_REQUESTED"];

function ReconcileControls({
  mission,
  onReconcile,
}: {
  mission: MissionApiRecord;
  onReconcile: (id: string, res: "succeeded" | "failed" | "cancelled", note: string) => Promise<void>;
}) {
  const [res, setRes] = useState<"succeeded" | "failed" | "cancelled">("succeeded");
  const [note, setNote] = useState("Verified via operator console");
  return (
    <div className="rounded-[var(--aui-radius-sm)] border border-warn/30 bg-warn-bg p-3">
      <div className="text-[13px] font-semibold text-warn">Outcome unknown — check the robot, then record what happened</div>
      <div className="mt-2.5 flex flex-wrap items-end gap-2">
        <label className="block">
          <span className="mb-1 block text-xs text-muted">Observed outcome</span>
          <Select
            aria-label={`Reconcile resolution for ${mission.mission_id}`}
            value={res}
            onValueChange={(v) => setRes(v as "succeeded" | "failed" | "cancelled")}
          >
            <option value="succeeded">succeeded</option>
            <option value="failed">failed</option>
            <option value="cancelled">cancelled</option>
          </Select>
        </label>
        <label className="block min-w-[200px] flex-1">
          <span className="mb-1 block text-xs text-muted">Note</span>
          <input
            aria-label={`Reconcile note for ${mission.mission_id}`}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            className="h-8 w-full rounded-[var(--aui-radius-sm)] border border-line-strong bg-surface px-2 text-[13px]"
          />
        </label>
        <AffectButton size="sm" variant="primary" onClick={() => void onReconcile(mission.mission_id, res, note.trim() || "Verified via console")}>
          Reconcile Postcondition
        </AffectButton>
      </div>
    </div>
  );
}

export function MissionsAndApprovalsPage({
  robots,
  missions,
  sites = [],
  activeWorkspaceId,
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
  sites?: SiteSummary[];
  activeWorkspaceId?: string;
  onCreateMission: (p: { robotId: string; linearMps: number; riskClass: RiskClass }) => Promise<void>;
  onApprove: (missionId: string, decision: "approve" | "reject") => Promise<void>;
  onDispatch: (missionId: string) => Promise<void>;
  onCancel: (missionId: string) => Promise<void>;
  onReconcile: (missionId: string, resolution: "succeeded" | "failed" | "cancelled", note: string) => Promise<void>;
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
  const sortedRobots = activeWorkspaceId
    ? [...robots].sort((a, b) => Number(b.workspace_id === activeWorkspaceId) - Number(a.workspace_id === activeWorkspaceId))
    : robots;
  const [selectedRobot, setSelectedRobot] = useState(sortedRobots[0]?.robot_id ?? "rob-lyrical-01");
  const [linearMps, setLinearMps] = useState("0.6");
  const [riskClass, setRiskClass] = useState<RiskClass>("high_risk_actuation");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [showLifecycle, setShowLifecycle] = useState(false);
  const [filter, setFilter] = useState<"all" | "active" | "done">("all");
  const [evidenceDetail, setEvidenceDetail] = useState<{
    mission_id: string;
    evidence: MissionApiRecord["evidence"];
    telemetry_artifacts: TelemetryArtifactSummary[];
    mcap_frames: Record<string, unknown>[];
  } | null>(null);

  useEffect(() => {
    if (robots.length > 0 && !robots.some((r) => r.robot_id === selectedRobot)) setSelectedRobot(sortedRobots[0].robot_id);
  }, [robots, selectedRobot, sortedRobots]);

  const doneStates: MissionState[] = ["SUCCEEDED", "FAILED", "CANCELLED", "REJECTED"];
  const base = mode === "approvals" ? missions.filter((m) => m.state === "PENDING_APPROVAL" || m.reconciliation_required) : missions;
  const filtered =
    mode === "approvals" || filter === "all"
      ? base
      : filter === "done"
        ? base.filter((m) => doneStates.includes(m.state))
        : base.filter((m) => !doneStates.includes(m.state));
  const visibleMissions = [...filtered].sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  const siteName = (id: string) => sites.find((s) => s.site_id === id)?.name ?? id;
  const needsApproval = riskClass === "high_risk_actuation" || riskClass === "destructive";

  const busy = (id: string, fn: () => Promise<void>) => {
    setBusyId(id);
    void fn().finally(() => setBusyId(null));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={mode === "missions" ? "Missions" : "Approvals"}
        description={
          mode === "missions"
            ? "Propose, dispatch and follow missions through their lifecycle. Risky missions wait for a reviewer."
            : "Review pending missions and resolve missions whose outcome is unknown. You approve the exact payload shown."
        }
        actions={
          onRefresh && (
            <AffectButton size="sm" onClick={() => void onRefresh()}>
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Refresh Queue
            </AffectButton>
          )
        }
      />

      {mode === "missions" && (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
          <AffectCard title="New mission" subtitle="Navigate to pose · validated against the robot’s operating envelope">
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                void onCreateMission({
                  robotId: selectedRobot || (robots[0]?.robot_id ?? "rob-lyrical-01"),
                  linearMps: Number(linearMps) || 0.5,
                  riskClass,
                });
              }}
            >
              <Field label="Target robot">
                <Select aria-label="Target Robot" value={selectedRobot} onValueChange={(v) => setSelectedRobot(v)}>
                  {sortedRobots.map((r) => (
                    <option key={r.robot_id} value={r.robot_id}>
                      {r.robot_id} ({MW_LABEL[r.middleware] ?? r.middleware})
                    </option>
                  ))}
                </Select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Velocity (m/s)">
                  <input
                    aria-label="Linear velocity meters per second"
                    type="number"
                    step="0.1"
                    min="0.1"
                    max="10"
                    value={linearMps}
                    onChange={(e) => setLinearMps(e.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field label="Risk class">
                  <Select aria-label="Risk Class" value={riskClass} onValueChange={(v) => setRiskClass(v as RiskClass)}>
                    <option value="low_motion">low_motion</option>
                    <option value="high_risk_actuation">high_risk_actuation</option>
                    <option value="destructive">destructive</option>
                  </Select>
                </Field>
              </div>
              <p className="text-xs text-muted">
                {needsApproval
                  ? "This risk class needs a reviewer’s approval before it can be dispatched."
                  : "Low-motion missions are approved automatically after validation."}
              </p>
              <AffectButton type="submit" variant="primary" className="w-full">
                Create Mission
              </AffectButton>
            </form>
          </AffectCard>

          <AffectCard
            title="Mission lifecycle"
            subtitle="Every mission follows the same 16-state machine."
            action={
              <AffectButton size="sm" variant="ghost" aria-expanded={showLifecycle} onClick={() => setShowLifecycle((v) => !v)}>
                {showLifecycle ? "Hide" : "Show"} diagram
                <ChevronDown className={`h-4 w-4 transition-transform ${showLifecycle ? "rotate-180" : ""}`} aria-hidden="true" />
              </AffectButton>
            }
          >
            {showLifecycle ? (
              <MissionLifecycleDiagram />
            ) : (
              <div className="grid gap-3 text-sm sm:grid-cols-3">
                {[
                  { t: "Validate", d: "Envelope, robot health and policy are checked." },
                  { t: "Approve", d: "Risky missions wait for a reviewer to sign the exact payload." },
                  { t: "Run & verify", d: "Postconditions are verified and the run is recorded as evidence." },
                ].map((s, i) => (
                  <div key={s.t} className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3">
                    <div className="tabular-nums text-xs font-semibold text-accent">Step {i + 1}</div>
                    <div className="mt-0.5 font-semibold">{s.t}</div>
                    <div className="mt-1 text-[13px] text-muted">{s.d}</div>
                  </div>
                ))}
              </div>
            )}
          </AffectCard>
        </div>
      )}

      <AffectCard
        title={mode === "missions" ? "Mission Queue" : "Inbox"}
        subtitle={`${visibleMissions.length} mission(s)`}
        padded={false}
        action={
          mode === "missions" && (
            <Segmented
              aria-label="Filter missions"
              value={filter}
              onValueChange={(v) => setFilter(v as "all" | "active" | "done")}
              items={[{ value: "all", label: "All" }, { value: "active", label: "Active" }, { value: "done", label: "Done" }]}
            />
          )
        }
      >
        {visibleMissions.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={<Inbox className="h-8 w-8" aria-hidden="true" />} title={mode === "approvals" ? "Nothing waiting for you" : "No missions matching this view."}>
              {mode === "approvals" ? "Pending approvals and missions that need reconciliation appear here." : undefined}
            </EmptyState>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {visibleMissions.map((m) => (
              <li key={m.mission_id} data-robot-id={m.robot_id} data-mission-state={m.state} className="space-y-3 px-5 py-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <code className="text-sm font-semibold">{m.mission_id}</code>
                      <AffectBadge tone={stateTone(m.state)}>{m.state}</AffectBadge>
                      <AffectBadge tone={m.risk_class === "low_motion" || m.risk_class === "read" ? "neutral" : "warning"}>{m.risk_class}</AffectBadge>
                    </div>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
                      <span>
                        Robot <span className="font-mono text-ink">{m.robot_id}</span>
                      </span>
                      <span>Site {siteName(m.site_id)}</span>
                      <span>Updated {relativeTime(m.updated_at)}</span>
                      {m.fencing_token !== null && <span className="tabular-nums">Fence #{m.fencing_token}</span>}
                    </div>
                  </div>
                  <MissionProgress state={m.state} />
                </div>

                {mode === "approvals" && m.state === "PENDING_APPROVAL" && m.approval && (
                  <div className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3.5">
                    <KeyValue
                      items={[
                        { k: "Requested by", v: m.created_by },
                        { k: "Robot / site", v: `${m.robot_id} at ${siteName(m.site_id)}` },
                        { k: "Workspace", v: m.workspace_id },
                        { k: "Expires", v: m.approval.expires_at ? new Date(m.approval.expires_at).toLocaleString() : "—" },
                        {
                          k: "Payload",
                          v: (
                            <span className="font-mono text-xs">
                              SHA-256 Digest: <code>{shortHash(m.approval.payload_sha256, 24)}</code> ({m.approval.status})
                            </span>
                          ),
                        },
                      ]}
                    />
                  </div>
                )}
                {mode === "missions" && m.approval && (
                  <div className="font-mono text-xs text-muted">
                    SHA-256 Digest: <code>{shortHash(m.approval.payload_sha256, 16)}</code> ({m.approval.status})
                  </div>
                )}
                {m.evidence?.mcap_sha256 && (
                  <div className="font-mono text-xs text-muted">
                    MCAP Recorded: <code>{shortHash(m.evidence.mcap_sha256, 16)}</code>
                  </div>
                )}

                {m.reconciliation_required && <ReconcileControls mission={m} onReconcile={onReconcile} />}

                <div className="flex flex-wrap gap-2">
                  {m.state === "PENDING_APPROVAL" && (
                    <>
                      <AffectButton size="sm" variant="primary" disabled={busyId === m.mission_id} onClick={() => busy(m.mission_id, () => onApprove(m.mission_id, "approve"))}>
                        Approve (SHA-256)
                      </AffectButton>
                      <AffectButton size="sm" disabled={busyId === m.mission_id} onClick={() => busy(m.mission_id, () => onApprove(m.mission_id, "reject"))}>
                        Reject
                      </AffectButton>
                    </>
                  )}
                  {m.state === "APPROVED" && (
                    <AffectButton size="sm" variant="primary" disabled={busyId === m.mission_id} onClick={() => busy(m.mission_id, () => onDispatch(m.mission_id))}>
                      Dispatch Step
                    </AffectButton>
                  )}
                  {m.evidence && (
                    <AffectButton size="sm" onClick={() => void onInspectEvidence(m.mission_id).then((ev) => setEvidenceDetail(ev))}>
                      <FileSearch className="h-4 w-4" aria-hidden="true" />
                      Inspect Evidence
                    </AffectButton>
                  )}
                  {ABORTABLE.includes(m.state) && (
                    <AffectButton size="sm" variant="danger" onClick={() => void onCancel(m.mission_id)}>
                      Abort
                    </AffectButton>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </AffectCard>

      <Sheet
        open={!!evidenceDetail}
        onClose={() => setEvidenceDetail(null)}
        title={`Evidence · ${evidenceDetail?.mission_id ?? ""}`}
        description="Execution postconditions and the stored MCAP flight record."
        footer={
          <AffectButton onClick={() => setEvidenceDetail(null)}>Close Evidence</AffectButton>
        }
      >
        {evidenceDetail && (
          <div className="space-y-5">
            <KeyValue
              items={[
                {
                  k: "Postcondition Verified:",
                  v: (
                    <AffectBadge tone={evidenceDetail.evidence?.postcondition_verified ? "success" : "warning"}>
                      {String(evidenceDetail.evidence?.postcondition_verified ?? false)}
                    </AffectBadge>
                  ),
                },
                { k: "Terminal state", v: evidenceDetail.evidence?.terminal_state ?? "—" },
                { k: "Fencing token", v: <code>{evidenceDetail.evidence?.fencing_token ?? "N/A"}</code> },
                ...(evidenceDetail.evidence?.observed_pose
                  ? [{ k: "Observed pose", v: <code>{JSON.stringify(evidenceDetail.evidence.observed_pose)}</code> }]
                  : []),
                ...(evidenceDetail.evidence?.mcap_artifact_uri
                  ? [
                      { k: "MCAP artifact", v: <code className="break-all">{evidenceDetail.evidence.mcap_artifact_uri}</code> },
                      { k: "MCAP SHA-256", v: <code>{shortHash(evidenceDetail.evidence.mcap_sha256, 24)}</code> },
                    ]
                  : []),
                { k: "Audit hash tail", v: <code>{shortHash(evidenceDetail.evidence?.audit_hash_tail, 24)}</code> },
              ]}
            />
            <div>
              <div className="mb-2 text-sm font-semibold">Decoded MCAP Frames ({evidenceDetail.mcap_frames.length})</div>
              <CodeBlock label={`Decoded MCAP frames for ${evidenceDetail.mission_id}`} maxHeight="max-h-96">
                {JSON.stringify(evidenceDetail.mcap_frames, null, 2)}
              </CodeBlock>
            </div>
          </div>
        )}
      </Sheet>
    </div>
  );
}
