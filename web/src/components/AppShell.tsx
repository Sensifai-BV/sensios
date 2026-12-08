import { Select } from "./ui/select";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Activity,
  BookOpen,
  Bot,
  CheckCircle2,
  CreditCard,
  FileCode2,
  KeyRound,
  LayoutDashboard,
  Layers,
  LogOut,
  MapPin,
  Menu,
  OctagonAlert,
  PlayCircle,
  Server,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import type { OrgSummary, WorkspaceSummary } from "../lib/api";
import type { Theme } from "../lib/theme";
import { BrandLockup, ThemeToggle } from "./Brand";

export const NAV_GROUPS = [
  {
    label: "Operations",
    items: [
      { to: "/app/overview", label: "Overview", icon: LayoutDashboard },
      { to: "/app/sites", label: "Sites", icon: MapPin },
      { to: "/app/robots", label: "Robots", icon: Bot },
      { to: "/app/missions", label: "Missions", icon: PlayCircle },
      { to: "/app/approvals", label: "Approvals", icon: CheckCircle2, badgeKey: "approvals" as const },
    ],
  },
  {
    label: "Data & simulation",
    items: [
      { to: "/app/telemetry", label: "Telemetry", icon: Layers },
      { to: "/app/sim", label: "Simulation", icon: FileCode2 },
      { to: "/app/diagnostics", label: "Diagnostics", icon: Activity },
    ],
  },
  {
    label: "Governance",
    items: [
      { to: "/app/agents", label: "AI agents", icon: KeyRound },
      { to: "/app/team", label: "Team & access", icon: Users },
      { to: "/app/audit", label: "Audit log", icon: ShieldCheck },
      { to: "/app/deployment", label: "Edge gateways", icon: Server },
      { to: "/app/billing", label: "Edition & billing", icon: CreditCard },
    ],
  },
];

const ENV = {
  sim: {
    label: "SIMULATION",
    text: "Simulation workspace — commands run against simulated robots only.",
    cls: "bg-env-sim",
  },
  stg: {
    label: "STAGING",
    text: "Staging workspace — test robots. Confirm the area is clear before dispatching.",
    cls: "bg-env-stg",
  },
  prod: {
    label: "PRODUCTION",
    text: "Production workspace — missions move real robots.",
    cls: "bg-env-prod",
  },
} as const;


export function AppShell({
  orgId,
  orgs,
  workspaces,
  activeWorkspaceId,
  workspaceKind,
  principalLabel,
  edition,
  theme,
  pendingApprovals,
  onSelectOrg,
  onSelectWorkspace,
  onToggleTheme,
  onQuickEstop,
  onSignOut,
  children,
}: {
  orgId: string;
  orgs: OrgSummary[];
  workspaces: WorkspaceSummary[];
  activeWorkspaceId: string;
  workspaceKind: "sim" | "stg" | "prod";
  principalLabel: string;
  edition: "community" | "enterprise";
  theme: Theme;
  pendingApprovals: number;
  onSelectOrg: (orgId: string) => void;
  onSelectWorkspace: (workspaceId: string) => void;
  onToggleTheme: () => void;
  onQuickEstop: () => void;
  onSignOut: () => void;
  children: ReactNode;
}) {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const env = ENV[workspaceKind];
  const current = NAV_GROUPS.flatMap((g) => g.items).find((i) => i.to === pathname);

  useEffect(() => setMobileOpen(false), [pathname]);

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 shrink-0 items-center border-b border-line px-5">
        <Link to="/app/overview" aria-label="Console overview">
          <BrandLockup />
        </Link>
      </div>

      <div className="space-y-3 border-b border-line px-4 py-4">
        <label className="block">
          <span className="text-[11px] font-semibold tracking-wider text-faint uppercase">Organization</span>
          <Select
            aria-label="Active Organization"
            value={orgId}
            onValueChange={(v) => onSelectOrg(v)}
          >
            {!orgs.some((o) => o.org_id === orgId) && <option value={orgId}>{orgId}</option>}
            {orgs.map((o) => (
              <option key={o.org_id} value={o.org_id}>
                {o.display_name}
              </option>
            ))}
          </Select>
        </label>
        {workspaces.length > 0 && (
          <label className="block">
            <span className="text-[11px] font-semibold tracking-wider text-faint uppercase">Workspace</span>
            <Select
              aria-label="Active Workspace"
              value={activeWorkspaceId}
              onValueChange={(v) => onSelectWorkspace(v)}
            >
              {workspaces.map((w) => (
                <option key={w.workspace_id} value={w.workspace_id}>
                  {w.display_name || w.slug} · {w.kind}
                </option>
              ))}
            </Select>
          </label>
        )}
      </div>

      <nav aria-label="Primary Console Navigation" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="mb-1 px-2.5 text-[11px] font-semibold tracking-wider text-faint uppercase">
              {group.label}
            </div>
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.to;
                const badge = "badgeKey" in item && item.badgeKey === "approvals" ? pendingApprovals : 0;
                return (
                  <li key={item.to}>
                    <Link
                      to={item.to}
                      aria-current={active ? "page" : undefined}
                      className={`touch-target flex items-center gap-2.5 rounded-[var(--aui-radius-sm)] px-2.5 py-2 text-sm font-medium transition-colors ${
                        active ? "bg-accent-soft text-accent-soft-ink" : "text-muted hover:bg-subtle hover:text-ink"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span className="flex-1">{item.label}</span>
                      {badge > 0 && (
                        <span
                          aria-label={`${badge} waiting`}
                          className="tabular-nums rounded-full bg-warn px-1.5 py-px text-[11px] font-semibold text-white"
                        >
                          {badge}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="space-y-1 border-t border-line px-3 py-3">
        <Link
          to="/docs"
          className="flex items-center gap-2.5 rounded-[var(--aui-radius-sm)] px-2.5 py-2 text-sm text-muted hover:bg-subtle hover:text-ink"
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          How it works
        </Link>
        <div className="flex items-center justify-between gap-2 px-2.5 pt-2">
          <div className="min-w-0">
            <div className="truncate text-[13px] font-medium text-ink">{principalLabel}</div>
            <div className="text-[11px] font-semibold tracking-wide text-faint">{edition.toUpperCase()}</div>
          </div>
          <div className="flex items-center gap-1">
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
            <button
              type="button"
              aria-label="Sign out"
              title="Sign out"
              onClick={onSignOut}
              className="touch-target inline-flex h-9 w-9 items-center justify-center rounded-[var(--aui-radius-sm)] border border-line text-muted hover:bg-subtle hover:text-ink"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-bg text-ink">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-line bg-surface lg:block">{sidebar}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-[rgb(6_11_24/0.5)]" aria-hidden="true" onClick={() => setMobileOpen(false)} />
          <aside className="aui-sheet relative h-full w-72 max-w-[85vw] bg-surface shadow-[var(--aui-shadow-lg)]">
            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-3 z-10 rounded-[var(--aui-radius-sm)] p-1.5 text-muted hover:bg-subtle"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
            {sidebar}
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        <div className="sticky top-0 z-20">
          <div role="note" aria-label="Active environment" className={`${env.cls} text-white`}>
            <div className="mx-auto flex max-w-[1400px] items-center gap-3 px-4 py-1.5 text-xs sm:px-6">
              <span className="rounded-[4px] bg-black/25 px-1.5 py-px font-bold tracking-wider">{env.label}</span>
              <span className="truncate">{env.text}</span>
            </div>
          </div>
          <header className="border-b border-line bg-surface/95 backdrop-blur">
            <div className="mx-auto flex h-14 max-w-[1400px] items-center justify-between gap-3 px-4 sm:px-6">
              <div className="flex min-w-0 items-center gap-3">
                <button
                  type="button"
                  aria-label="Open navigation menu"
                  onClick={() => setMobileOpen(true)}
                  className="touch-target inline-flex h-9 w-9 items-center justify-center rounded-[var(--aui-radius-sm)] border border-line text-ink lg:hidden"
                >
                  <Menu className="h-5 w-5" aria-hidden="true" />
                </button>
                <div className="min-w-0 text-sm">
                  <span className="hidden text-faint sm:inline">
                    {orgs.find((o) => o.org_id === orgId)?.display_name ?? orgId} /{" "}
                  </span>
                  <span className="font-semibold text-ink">{current?.label ?? "Console"}</span>
                </div>
              </div>
              <button
                type="button"
                onClick={onQuickEstop}
                title="Assert emergency stop on every robot in the active workspace"
                className="touch-target inline-flex h-9 shrink-0 items-center gap-2 rounded-[var(--aui-radius-sm)] bg-stop px-3.5 text-sm font-semibold text-white shadow-[var(--aui-shadow)] hover:bg-stop-hover"
              >
                <OctagonAlert className="h-4 w-4" aria-hidden="true" />
                <span>Emergency Stop</span>
              </button>
            </div>
          </header>
        </div>

        <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 sm:py-8">{children}</main>
      </div>
    </div>
  );
}
