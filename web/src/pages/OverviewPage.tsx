import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  OctagonAlert,
  Server,
  ShieldCheck,
  Timer,
} from "lucide-react";
import type { ReactNode } from "react";
import {
  AffectBadge,
  AffectCard,
  AffectStatTile,
  EmptyState,
  Meter,
  PageHeader,
  StatusDot,
  relativeTime,
} from "../components/affect/AffectPrimitives";
import { MissionProgress } from "../components/Diagrams";
import type {
  AuditEntrySummary,
  CanonicalRobot,
  DiagnosticsSummary,
  EntitlementSummary,
  GatewaySummary,
  MissionApiRecord,
  SiteSummary,
} from "../lib/api";

function isStale(r: CanonicalRobot) {
  return !r.active_health_ping_ok || r.telemetry_freshness_ms > 2000;
}

function AttentionRow({
  icon,
  tone,
  title,
  detail,
  to,
  cta,
}: {
  icon: ReactNode;
  tone: "danger" | "warning" | "accent";
  title: string;
  detail: string;
  to: string;
  cta: string;
}) {
  const bg = tone === "danger" ? "bg-bad-bg text-bad" : tone === "warning" ? "bg-warn-bg text-warn" : "bg-accent-soft text-accent-soft-ink";
  return (
    <li className="flex items-center gap-3 py-3">
      <span className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[9px] ${bg}`}>{icon}</span>
      <div className="min-w-0 flex-1">
        <div className="text-sm font-semibold text-ink">{title}</div>
        <div className="truncate text-[13px] text-muted">{detail}</div>
      </div>
      <Link to={to} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-semibold text-accent hover:underline">
        {cta}
        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
      </Link>
    </li>
  );
}

export function OverviewPage({
  activeWorkspaceId,
  workspaceKind,
  sites,
  robots,
  missions,
  gateways,
  auditEntries,
  diagnostics,
  entitlements,
}: {
  activeWorkspaceId: string;
  workspaceKind: "sim" | "stg" | "prod";
  sites: SiteSummary[];
  robots: CanonicalRobot[];
  missions: MissionApiRecord[];
  gateways: GatewaySummary[];
  auditEntries: AuditEntrySummary[];
  diagnostics: DiagnosticsSummary | null;
  entitlements: EntitlementSummary | null;
}) {
  const wsRobots = robots.filter((r) => r.workspace_id === activeWorkspaceId);
  const wsSites = sites.filter((s) => s.workspace_id === activeWorkspaceId);
  const wsMissions = missions.filter((m) => m.workspace_id === activeWorkspaceId);
  const healthy = wsRobots.filter((r) => !isStale(r) && r.estop_asserted === "false");
  const stale = wsRobots.filter(isStale);
  const stopped = wsRobots.filter((r) => r.estop_asserted !== "false");
  const pending = missions.filter((m) => m.state === "PENDING_APPROVAL");
  const locked = missions.filter((m) => m.reconciliation_required);
  const active = wsMissions.filter((m) => ["APPROVED", "QUEUED", "RUNNING", "PAUSED", "PAUSE_REQUESTED", "CANCEL_REQUESTED"].includes(m.state));
  const recent = [...wsMissions].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 5);
  const offlineGw = gateways.filter((g) => g.status !== "online");

  const attention = [
    ...stopped.map((r) => ({
      key: `estop-${r.robot_id}`,
      icon: <OctagonAlert className="h-4 w-4" aria-hidden="true" />,
      tone: "danger" as const,
      title: `${r.robot_id} is emergency-stopped`,
      detail: "Missions on this robot are blocked until the stop is cleared.",
      to: "/app/robots",
      cta: "Review",
    })),
    ...locked.map((m) => ({
      key: `lock-${m.mission_id}`,
      icon: <AlertTriangle className="h-4 w-4" aria-hidden="true" />,
      tone: "warning" as const,
      title: `${m.mission_id} needs reconciliation`,
      detail: `Outcome unknown on ${m.robot_id}. Check the robot and record what happened.`,
      to: "/app/approvals",
      cta: "Reconcile",
    })),
    ...pending.map((m) => ({
      key: `pend-${m.mission_id}`,
      icon: <ShieldCheck className="h-4 w-4" aria-hidden="true" />,
      tone: "accent" as const,
      title: `${m.mission_id} is waiting for approval`,
      detail: `${m.risk_class.replace(/_/g, " ")} on ${m.robot_id}, requested by ${m.created_by}`,
      to: "/app/approvals",
      cta: "Open",
    })),
    ...stale.map((r) => ({
      key: `stale-${r.robot_id}`,
      icon: <Timer className="h-4 w-4" aria-hidden="true" />,
      tone: "warning" as const,
      title: `${r.robot_id} is not reporting health`,
      detail: r.active_health_ping_ok ? `Telemetry is ${r.telemetry_freshness_ms} ms old (limit 2000 ms).` : "Health check failing — blocked from actuation.",
      to: "/app/robots",
      cta: "Probe",
    })),
    ...offlineGw.map((g) => ({
      key: `gw-${g.gateway_id}`,
      icon: <Server className="h-4 w-4" aria-hidden="true" />,
      tone: "warning" as const,
      title: `Gateway ${g.gateway_id} is ${g.status}`,
      detail: `Last sync ${relativeTime(g.last_sync_at)}.`,
      to: "/app/deployment",
      cta: "View",
    })),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description={`What needs attention in the ${workspaceKind === "prod" ? "production" : workspaceKind === "stg" ? "staging" : "simulation"} workspace right now.`}
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <AffectStatTile
          label="Robots ready"
          value={`${healthy.length} / ${wsRobots.length}`}
          hint="Health check passing, not stopped"
          tone={wsRobots.length > 0 && healthy.length === wsRobots.length ? "success" : undefined}
          icon={<Bot className="h-4 w-4" aria-hidden="true" />}
        />
        <AffectStatTile
          label="Awaiting approval"
          value={pending.length}
          hint={pending.length ? "Reviewer action needed" : "Inbox is clear"}
          tone={pending.length ? "warning" : undefined}
          icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
        />
        <AffectStatTile
          label="Locked missions"
          value={locked.length}
          hint="Outcome unknown — no blind retries"
          tone={locked.length ? "danger" : undefined}
          icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
        />
        <AffectStatTile
          label="Active missions"
          value={active.length}
          hint="Approved, queued or running"
          icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <AffectCard title="Needs attention" subtitle={attention.length ? `${attention.length} item(s)` : undefined}>
          {attention.length === 0 ? (
            <EmptyState icon={<CheckCircle2 className="h-8 w-8" aria-hidden="true" />} title="All clear">
              No stopped or stale robots, pending approvals or locked missions.
            </EmptyState>
          ) : (
            <ul className="-my-3 divide-y divide-line">
              {attention.slice(0, 8).map(({ key, ...a }) => (
                <AttentionRow key={key} {...a} />
              ))}
            </ul>
          )}
        </AffectCard>

        <AffectCard
          title="Fleet health"
          subtitle={`${wsSites.length} site(s) in this workspace`}
          action={
            <Link to="/app/robots" className="text-[13px] font-semibold text-accent hover:underline">
              All robots
            </Link>
          }
        >
          {wsRobots.length === 0 ? (
            <EmptyState icon={<Bot className="h-8 w-8" aria-hidden="true" />} title="No robots yet">
              Register a robot or switch workspace.
            </EmptyState>
          ) : (
            <ul className="space-y-2.5">
              {wsRobots.slice(0, 8).map((r) => {
                const tone = r.estop_asserted !== "false" ? "danger" : isStale(r) ? "warning" : "success";
                return (
                  <li key={r.robot_id} className="flex items-center justify-between gap-3 text-sm">
                    <span className="flex min-w-0 items-center gap-2.5">
                      <StatusDot tone={tone} live={tone === "success"} />
                      <span className="truncate font-mono text-[13px]">{r.robot_id}</span>
                    </span>
                    <span className="tabular-nums shrink-0 text-xs text-muted">
                      {r.estop_asserted !== "false" ? "E-stopped" : isStale(r) ? "stale" : `${r.telemetry_freshness_ms} ms`}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </AffectCard>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <AffectCard
          title="Recent missions"
          action={
            <Link to="/app/missions" className="text-[13px] font-semibold text-accent hover:underline">
              All missions
            </Link>
          }
          padded={recent.length === 0}
        >
          {recent.length === 0 ? (
            <EmptyState title="No missions in this workspace yet" />
          ) : (
            <ul className="divide-y divide-line">
              {recent.map((m) => (
                <li key={m.mission_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                  <div className="min-w-0">
                    <div className="font-mono text-[13px] font-semibold">{m.mission_id}</div>
                    <div className="text-xs text-muted">
                      {m.robot_id} · {relativeTime(m.updated_at)}
                    </div>
                  </div>
                  <MissionProgress state={m.state} />
                </li>
              ))}
            </ul>
          )}
        </AffectCard>

        <div className="space-y-6">
          <AffectCard title="Platform">
            <ul className="space-y-3 text-sm">
              <li className="flex items-center justify-between gap-2">
                <span className="text-muted">Edge gateways</span>
                <span className="font-medium">
                  {gateways.filter((g) => g.status === "online").length} online / {gateways.length}
                </span>
              </li>
              <li className="flex items-center justify-between gap-2">
                <span className="text-muted">Tenant isolation</span>
                <AffectBadge tone={diagnostics?.persistence.rls_enforced ? "success" : "warning"} dot>
                  {diagnostics?.persistence.rls_enforced ? "RLS enforced" : diagnostics?.persistence.mode ?? "unknown"}
                </AffectBadge>
              </li>
              <li className="flex items-center justify-between gap-2">
                <span className="text-muted">Audit chain</span>
                <AffectBadge tone={diagnostics?.audit_chain_valid ? "success" : "warning"} dot>
                  {diagnostics?.audit_chain_valid ? "Intact" : "Not verified"} · {auditEntries.length}
                </AffectBadge>
              </li>
            </ul>
          </AffectCard>
          {entitlements && (
            <Meter
              label="Robots in organization"
              used={entitlements.quotas.robots.used}
              limit={entitlements.quotas.robots.limit}
              hint={entitlements.edition === "community" ? "Community soft limit. Safety actions are never limited." : "Enterprise licence"}
            />
          )}
        </div>
      </div>
    </div>
  );
}
