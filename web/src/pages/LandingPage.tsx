import { Link } from "react-router-dom";
import { ArrowRight, Bot, Cpu, Lock, ShieldCheck } from "lucide-react";
import {
  AffectBadge,
  AffectCard,
  affectButtonClass,
} from "../components/affect/AffectPrimitives";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--aui-bg)] text-[var(--aui-ink)]">
      <header className="border-b border-[var(--aui-border)] bg-[var(--aui-surface)]">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5">
          <div className="flex items-center gap-2 font-semibold">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-[7px] bg-[var(--aui-accent)] text-xs font-bold text-[var(--aui-accent-ink)]">
              SR
            </span>
            <span>Sensifai RobotOps</span>
          </div>
          <nav aria-label="Landing Navigation" className="flex items-center gap-3">
            <Link to="/docs" className="text-sm font-medium text-[var(--aui-ink-muted)] hover:text-[var(--aui-ink)]">
              Documentation
            </Link>
            <Link to="/app/sites" className={affectButtonClass("primary", "sm")}>
              <span>Open Console</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-12">
        <section className="mb-10 max-w-3xl space-y-4">
          <AffectBadge tone="accent">Universal Robotics Operating Platform • V1.0</AffectBadge>
          <h1 className="text-3xl font-bold tracking-tight sm:text-5xl">
            Deterministic Safety, Governance & Fleet Control Across ROS 2, ROS 1 & Edge Gateways
          </h1>
          <p className="text-base leading-relaxed text-[var(--aui-ink-muted)] sm:text-lg">
            Unify ROS 2 Lyrical & Jazzy primary fleets, isolated ROS 1 Noetic hardware, outbound
            mTLS factory gateways, 16-state mission reconciliation, and MCP 2026-07-28 AI agent
            governance under one multi-tenant control plane.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link to="/app/sites" className={affectButtonClass("primary")}>
              Launch Control Console
            </Link>
            <Link to="/docs" className={affectButtonClass("secondary")}>
              Read Operator Architecture
            </Link>
          </div>
        </section>

        <section aria-label="Platform Capabilities" className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <AffectCard
            title="ROS 2 + Isolated ROS 1"
            action={<Bot className="h-4 w-4 text-[var(--aui-accent)]" aria-hidden="true" />}
          >
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Primary support for ROS 2 Lyrical & Jazzy, Humble compatibility profile, and isolated
              ROS 1 Noetic bridge keeping host Python 3.13 clean.
            </p>
          </AffectCard>
          <AffectCard
            title="16-State Mission FSM"
            action={<ShieldCheck className="h-4 w-4 text-[var(--aui-success)]" aria-hidden="true" />}
          >
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Enforces SHA-256 human approvals, monotonic fencing tokens, and explicit
              OUTCOME_UNKNOWN reconciliation blocking blind retries.
            </p>
          </AffectCard>
          <AffectCard
            title="Outbound-Only Edge"
            action={<Cpu className="h-4 w-4 text-[var(--aui-accent)]" aria-hidden="true" />}
          >
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Zone 2 gateway maintains SQLite WAL crash recovery, TLS 1.3 SPIFFE SAN mTLS, and zero
              inbound listening ports.
            </p>
          </AffectCard>
          <AffectCard
            title="Open-Core & Self-Host"
            action={<Lock className="h-4 w-4 text-[var(--aui-warning)]" aria-hidden="true" />}
          >
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Genuine Apache-2.0 Community Core with clean hexagonal ports for Enterprise 4-eyes,
              SCIM 2.0, Air-Gap Helm, and Ed25519 offline licenses.
            </p>
          </AffectCard>
        </section>
      </main>
    </div>
  );
}
