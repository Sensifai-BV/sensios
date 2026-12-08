import { Link } from "react-router-dom";
import { AffectBadge, AffectCard, affectButtonClass } from "../components/affect/AffectPrimitives";

export function DocsPage() {
  return (
    <div className="min-h-screen bg-[var(--aui-bg)] text-[var(--aui-ink)]">
      <header className="border-b border-[var(--aui-border)] bg-[var(--aui-surface)]">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5">
          <Link to="/" className="font-semibold">
            Sensifai RobotOps Docs
          </Link>
          <Link to="/app/sites" className={affectButtonClass("primary", "sm")}>
            Open Control Console
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-5xl space-y-5 px-4 py-8">
        <div className="flex items-center gap-2">
          <AffectBadge tone="accent">V1 Architecture Reference</AffectBadge>
          <AffectBadge tone="warning">ISO 21423 / VDA 5050 = Interop Only</AffectBadge>
        </div>
        <h1 className="text-2xl font-bold">Platform Operations & Safety Baseline</h1>

        <AffectCard title="1. Truthful Readiness & Ghost-Topic Prevention">
          <p className="text-sm text-[var(--aui-ink-muted)]">
            A robot capability NEVER reports AVAILABLE solely from passive DDS discovery or topic
            presence. Active short-deadline Trigger RPC health pings and bounded telemetry
            freshness SLAs are enforced end-to-end across ROS 2 Lyrical/Jazzy and ROS 1 Noetic.
          </p>
        </AffectCard>

        <AffectCard title="2. Complete 16-State Mission FSM & Reconciliation">
          <p className="text-sm text-[var(--aui-ink-muted)]">
            Every physical actuation flows through DRAFT → VALIDATING → PENDING_APPROVAL → APPROVED →
            QUEUED → RUNNING. Any mid-flight drop transitions to OUTCOME_UNKNOWN →
            RECONCILIATION_REQUIRED, permanently locking blind auto-retry until an operator verifies
            physical postconditions and advances the robot fencing token.
          </p>
        </AffectCard>

        <AffectCard title="3. Multi-Tenant Isolation & Safety-Preserving Quotas">
          <p className="text-sm text-[var(--aui-ink-muted)]">
            PostgreSQL 17 FORCE ROW LEVEL SECURITY runs under a NOSUPERUSER NOBYPASSRLS runtime role
            with Last-Owner 409 trigger protection. Emergency Stop, mission cancellation, and
            reconciliation bypass all commercial quota or billing locks.
          </p>
        </AffectCard>
      </main>
    </div>
  );
}
