import { useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Activity,
  Bot,
  CheckCircle2,
  CreditCard,
  FileCode2,
  KeyRound,
  Layers,
  LogOut,
  MapPin,
  Menu,
  Moon,
  OctagonAlert,
  PlayCircle,
  Server,
  ShieldCheck,
  Sun,
  Users,
  X,
} from "lucide-react";
import type { OrgSummary, WorkspaceSummary } from "../lib/api";
import { AffectBadge, AffectButton } from "./affect/AffectPrimitives";

const NAV_GROUPS = [
  {
    label: "Operations",
    items: [
      { to: "/app/sites", label: "Sites & Health", icon: MapPin },
      { to: "/app/robots", label: "Robots & Fleets", icon: Bot },
      { to: "/app/missions", label: "Missions (16-FSM)", icon: PlayCircle },
      { to: "/app/approvals", label: "Approvals & Reconcile", icon: CheckCircle2 },
    ],
  },
  {
    label: "Observability & Sim",
    items: [
      { to: "/app/diagnostics", label: "ROS Diagnostics", icon: Activity },
      { to: "/app/telemetry", label: "MCAP Telemetry", icon: Layers },
      { to: "/app/sim", label: "Sim & Weights", icon: FileCode2 },
      { to: "/app/agents", label: "MCP Agents", icon: KeyRound },
    ],
  },
  {
    label: "Organization & Governance",
    items: [
      { to: "/app/team", label: "Org & Team IAM", icon: Users },
      { to: "/app/audit", label: "Audit Hash Chain", icon: ShieldCheck },
      { to: "/app/billing", label: "Edition & Billing", icon: CreditCard },
      { to: "/app/deployment", label: "Edge & Self-Host", icon: Server },
    ],
  },
];

export function AppShell({
  orgId,
  orgs,
  workspaces,
  activeWorkspaceId,
  workspaceKind,
  principalLabel,
  edition,
  theme,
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
  theme: "light" | "dark";
  onSelectOrg: (orgId: string) => void;
  onSelectWorkspace: (workspaceId: string) => void;
  onToggleTheme: () => void;
  onQuickEstop: () => void;
  onSignOut: () => void;
  children: ReactNode;
}) {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const envTone =
    workspaceKind === "prod" ? "danger" : workspaceKind === "stg" ? "warning" : "sim";
  const envLabel =
    workspaceKind === "prod" ? "PRODUCTION" : workspaceKind === "stg" ? "STAGING" : "SIMULATION";

  const navContent = (
    <nav aria-label="Primary Console Navigation" className="space-y-5 p-3">
      {NAV_GROUPS.map((group) => (
        <div key={group.label}>
          <div className="mb-1.5 px-2.5 text-[11px] font-semibold tracking-wider text-[var(--aui-ink-muted)] uppercase">
            {group.label}
          </div>
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.to;
              return (
                <li key={item.to}>
                  <Link
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center gap-2.5 rounded-[8px] px-2.5 py-2 text-sm font-medium ${
                      active
                        ? "bg-[var(--aui-accent)] text-[var(--aui-accent-ink)]"
                        : "text-[var(--aui-ink)] hover:bg-[var(--aui-surface-subtle)]"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
      <div className="border-t border-[var(--aui-border)] pt-3 text-xs">
        <Link
          to="/docs"
          className="block rounded-[8px] px-2.5 py-1.5 text-[var(--aui-ink-muted)] hover:bg-[var(--aui-surface-subtle)]"
        >
          Platform Architecture Docs
        </Link>
        <Link
          to="/"
          className="block rounded-[8px] px-2.5 py-1.5 text-[var(--aui-ink-muted)] hover:bg-[var(--aui-surface-subtle)]"
        >
          Sensifai Home
        </Link>
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen bg-[var(--aui-bg)] text-[var(--aui-ink)]">
      <header className="sticky top-0 z-30 border-b border-[var(--aui-border)] bg-[var(--aui-surface)] px-4 py-2.5">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-[8px] border border-[var(--aui-border)] p-1.5 text-[var(--aui-ink)] lg:hidden"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <Link to="/app/sites" className="flex items-center gap-2 font-semibold tracking-tight">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-[7px] bg-[var(--aui-accent)] text-xs font-bold text-[var(--aui-accent-ink)]">
                SR
              </span>
              <span>Sensifai RobotOps</span>
            </Link>
            <AffectBadge tone={envTone}>{envLabel}</AffectBadge>
            <AffectBadge tone="neutral">{edition.toUpperCase()}</AffectBadge>
            <label className="hidden items-center gap-1 text-xs sm:inline-flex">
              <span className="text-[var(--aui-ink-muted)]">Org:</span>
              <select
                aria-label="Active Organization"
                value={orgId}
                onChange={(e) => onSelectOrg(e.target.value)}
                className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-0.5 text-xs font-medium text-[var(--aui-ink)]"
              >
                {!orgs.some((o) => o.org_id === orgId) && (
                  <option value={orgId}>{orgId}</option>
                )}
                {orgs.map((o) => (
                  <option key={o.org_id} value={o.org_id}>
                    {o.display_name} ({o.org_id})
                  </option>
                ))}
              </select>
            </label>
            {workspaces.length > 0 && (
              <label className="hidden items-center gap-1 text-xs md:inline-flex">
                <span className="text-[var(--aui-ink-muted)]">Workspace:</span>
                <select
                  aria-label="Active Workspace"
                  value={activeWorkspaceId}
                  onChange={(e) => onSelectWorkspace(e.target.value)}
                  className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-0.5 text-xs"
                >
                  {workspaces.map((w) => (
                    <option key={w.workspace_id} value={w.workspace_id}>
                      {w.slug} ({w.kind})
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="hidden text-xs text-[var(--aui-ink-muted)] xl:inline">
              {principalLabel}
            </span>
            <AffectButton
              size="sm"
              variant="secondary"
              aria-label={
                theme === "light" ? "Dark — Toggle color theme" : "Light — Toggle color theme"
              }
              onClick={onToggleTheme}
            >
              {theme === "light" ? (
                <>
                  <Moon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Dark</span>
                </>
              ) : (
                <>
                  <Sun className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Light</span>
                </>
              )}
            </AffectButton>
            <AffectButton
              size="sm"
              variant="secondary"
              aria-label="Sign out"
              onClick={onSignOut}
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Sign Out</span>
            </AffectButton>
            <AffectButton size="sm" variant="danger" onClick={onQuickEstop}>
              <OctagonAlert className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Emergency Stop</span>
            </AffectButton>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-[1440px]">
        <aside className="hidden w-60 shrink-0 border-r border-[var(--aui-border)] bg-[var(--aui-surface)] lg:block">
          {navContent}
        </aside>

        {mobileOpen && (
          <div className="fixed inset-0 top-[53px] z-20 bg-black/40 lg:hidden">
            <aside className="h-full w-64 overflow-y-auto border-r border-[var(--aui-border)] bg-[var(--aui-surface)]">
              {navContent}
            </aside>
          </div>
        )}

        <main className="min-w-0 flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
