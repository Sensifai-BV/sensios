import { ArrowDown, ArrowRight, Bot, Cloud, Cpu, Lock } from "lucide-react";
import type { ReactNode } from "react";
import type { MissionState } from "../lib/api";

/* ------------------------------------------------------------------ */
/* Mission lifecycle (mirrors packages/contracts fsm.py)               */
/* ------------------------------------------------------------------ */

const HAPPY_PATH: { state: MissionState; label: string; note: string }[] = [
  { state: "DRAFT", label: "Draft", note: "Mission proposed" },
  { state: "VALIDATING", label: "Validating", note: "Envelope, health & policy" },
  { state: "PENDING_APPROVAL", label: "Pending approval", note: "Human gate (risky actions)" },
  { state: "APPROVED", label: "Approved", note: "Single-use SHA-256 approval" },
  { state: "QUEUED", label: "Queued", note: "Lease + fencing token" },
  { state: "RUNNING", label: "Running", note: "Executing on the robot" },
  { state: "SUCCEEDED", label: "Succeeded", note: "Postcondition verified" },
];

const BRANCHES: { title: string; tone: "neutral" | "warning" | "danger"; states: { state: MissionState; label: string }[]; note: string }[] = [
  {
    title: "Stopped early",
    tone: "neutral",
    states: [
      { state: "REJECTED", label: "Rejected" },
      { state: "CANCEL_REQUESTED", label: "Cancel requested" },
      { state: "CANCELLED", label: "Cancelled" },
      { state: "FAILED", label: "Failed" },
    ],
    note: "Validation or a reviewer rejects; an operator aborts; or the robot reports failure.",
  },
  {
    title: "Paused",
    tone: "neutral",
    states: [
      { state: "PAUSE_REQUESTED", label: "Pause requested" },
      { state: "PAUSED", label: "Paused" },
    ],
    note: "A running mission can be paused and resumed, or cancelled while paused.",
  },
  {
    title: "Safety lock",
    tone: "warning",
    states: [
      { state: "TIMED_OUT", label: "Timed out" },
      { state: "OUTCOME_UNKNOWN", label: "Outcome unknown" },
      { state: "RECONCILIATION_REQUIRED", label: "Reconciliation required" },
    ],
    note: "If the link drops mid-step, the platform never retries blindly. A person checks the robot and records the real outcome.",
  },
];

function chipClass(active: boolean, tone: "accent" | "neutral" | "warning" | "danger" = "accent") {
  if (active) {
    const t = {
      accent: "border-accent bg-accent text-accent-ink",
      neutral: "border-ink bg-ink text-bg",
      warning: "border-warn bg-warn text-white",
      danger: "border-bad bg-bad text-white",
    }[tone];
    return `${t} shadow-[var(--aui-shadow)]`;
  }
  return "border-line bg-surface text-ink";
}

export function MissionLifecycleDiagram({ highlight }: { highlight?: MissionState }) {
  return (
    <div className="space-y-5">
      <div>
        <div className="mb-2 text-xs font-medium tracking-wide text-muted uppercase">Normal path</div>
        <ol className="flex flex-wrap items-stretch gap-y-3">
          {HAPPY_PATH.map((s, i) => (
            <li key={s.state} className="flex items-center">
              <div
                className={`min-w-[118px] rounded-[var(--aui-radius-sm)] border px-3 py-2 ${chipClass(highlight === s.state)}`}
              >
                <div className="text-[13px] font-semibold">{s.label}</div>
                <div className={`mt-0.5 text-[11px] ${highlight === s.state ? "opacity-85" : "text-muted"}`}>
                  {s.note}
                </div>
              </div>
              {i < HAPPY_PATH.length - 1 && (
                <ArrowRight className="mx-1.5 h-4 w-4 shrink-0 text-faint" aria-hidden="true" />
              )}
            </li>
          ))}
        </ol>
        <p className="mt-2 text-xs text-muted">
          Low-risk missions skip “Pending approval” and go straight from Validating to Approved.
        </p>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        {BRANCHES.map((b) => (
          <div
            key={b.title}
            className={`rounded-[var(--aui-radius-sm)] border p-3 ${
              b.tone === "warning" ? "border-warn/40 bg-warn-bg" : "border-line bg-subtle"
            }`}
          >
            <div className={`text-[13px] font-semibold ${b.tone === "warning" ? "text-warn" : "text-ink"}`}>
              {b.title}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {b.states.map((s) => (
                <span
                  key={s.state}
                  className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${chipClass(
                    highlight === s.state,
                    b.tone === "warning" ? "warning" : s.state === "FAILED" || s.state === "REJECTED" ? "danger" : "neutral"
                  )}`}
                >
                  {s.label}
                </span>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted">{b.note}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

const PROGRESS_STEPS: { label: string; states: MissionState[] }[] = [
  { label: "Validate", states: ["DRAFT", "VALIDATING"] },
  { label: "Approve", states: ["PENDING_APPROVAL", "APPROVED"] },
  { label: "Queue", states: ["QUEUED"] },
  { label: "Run", states: ["RUNNING", "PAUSE_REQUESTED", "PAUSED", "CANCEL_REQUESTED"] },
  { label: "Done", states: ["SUCCEEDED", "FAILED", "CANCELLED", "REJECTED"] },
];

/** Compact 5-step progress for a mission row. */
export function MissionProgress({ state }: { state: MissionState }) {
  const locked = state === "TIMED_OUT" || state === "OUTCOME_UNKNOWN" || state === "RECONCILIATION_REQUIRED";
  const idx = locked ? 3 : PROGRESS_STEPS.findIndex((s) => s.states.includes(state));
  const bad = state === "FAILED" || state === "REJECTED" || state === "CANCELLED";
  return (
    <ol aria-label={`Mission progress: ${state}`} className="flex items-center gap-1">
      {PROGRESS_STEPS.map((s, i) => {
        const done = i < idx || (i === idx && i === PROGRESS_STEPS.length - 1);
        const current = i === idx;
        let bar = "bg-sunken";
        if (done) bar = bad && i === PROGRESS_STEPS.length - 1 ? "bg-bad" : "bg-ok";
        if (current && !done) bar = locked ? "bg-warn" : "bg-accent";
        return (
          <li key={s.label} className="flex flex-col items-start gap-1">
            <span className={`h-1.5 w-10 rounded-full ${bar}`} />
            <span className={`text-[10px] ${current ? "font-semibold text-ink" : "text-faint"}`}>{s.label}</span>
          </li>
        );
      })}
    </ol>
  );
}

/* ------------------------------------------------------------------ */
/* Architecture: three zones                                           */
/* ------------------------------------------------------------------ */

function ZoneCard({
  zone,
  title,
  icon,
  items,
  footer,
  dark,
}: {
  zone: string;
  title: string;
  icon: ReactNode;
  items: string[];
  footer: string;
  dark?: boolean;
}) {
  return (
    <div
      className={`flex h-full flex-col rounded-[var(--aui-radius)] border p-4 ${
        dark ? "border-white/10 bg-white/[0.04] text-white" : "border-line bg-surface"
      }`}
    >
      <div className="flex items-center gap-2">
        <span
          className={`inline-flex h-8 w-8 items-center justify-center rounded-[8px] ${
            dark ? "bg-[#1463f3]/25 text-[#8bb8ff]" : "bg-accent-soft text-accent-soft-ink"
          }`}
        >
          {icon}
        </span>
        <div>
          <div className={`text-[11px] font-medium tracking-wide uppercase ${dark ? "text-white/50" : "text-faint"}`}>
            {zone}
          </div>
          <div className="text-sm font-semibold">{title}</div>
        </div>
      </div>
      <ul className="mt-3 flex-1 space-y-1.5">
        {items.map((it) => (
          <li
            key={it}
            className={`rounded-[6px] border px-2.5 py-1.5 text-xs ${
              dark ? "border-white/10 bg-white/[0.03] text-white/85" : "border-line bg-subtle text-ink"
            }`}
          >
            {it}
          </li>
        ))}
      </ul>
      <p className={`mt-3 text-xs ${dark ? "text-white/55" : "text-muted"}`}>{footer}</p>
    </div>
  );
}

function Connector({ label, dark, oneWay }: { label: string; dark?: boolean; oneWay?: boolean }) {
  return (
    <div className="flex items-center justify-center py-1 lg:px-1 lg:py-0">
      <div className={`flex flex-col items-center gap-1 text-center ${dark ? "text-white/60" : "text-muted"}`}>
        <ArrowRight className="hidden h-5 w-5 lg:block" aria-hidden="true" />
        <ArrowDown className="h-5 w-5 lg:hidden" aria-hidden="true" />
        <span className="max-w-[110px] text-[10px] leading-tight font-medium">
          {oneWay && <Lock className="mr-0.5 inline h-3 w-3 align-[-2px]" aria-hidden="true" />}
          {label}
        </span>
      </div>
    </div>
  );
}

export function ArchitectureDiagram({ dark = false }: { dark?: boolean }) {
  return (
    <figure aria-label="SensiOS RobotOps architecture: robots, edge gateway, control plane">
      <div className="grid items-stretch gap-2 lg:grid-cols-[1fr_auto_1fr_auto_1fr]">
        <ZoneCard
          dark={dark}
          zone="Zone 1 · On the robot"
          title="Robots & adapters"
          icon={<Bot className="h-4 w-4" aria-hidden="true" />}
          items={[
            "ROS 2 Lyrical / Jazzy (Humble compatible)",
            "ROS 1 Noetic in an isolated container",
            "VDA 5050 · ISO 21423 · Open-RMF bridges",
            "Active health pings, not topic presence",
          ]}
          footer="Adapters translate each robot into one canonical model."
        />
        <Connector dark={dark} label="Local network" />
        <ZoneCard
          dark={dark}
          zone="Zone 2 · On the site"
          title="Edge gateway"
          icon={<Cpu className="h-4 w-4" aria-hidden="true" />}
          items={[
            "Outbound-only TLS 1.3 mTLS (SPIFFE IDs)",
            "Crash-safe local queue (SQLite WAL)",
            "Keeps buffering while offline, replays later",
            "Lease fencing tokens per robot",
          ]}
          footer="No inbound ports are opened in the factory firewall."
        />
        <Connector dark={dark} label="Outbound only" oneWay />
        <ZoneCard
          dark={dark}
          zone="Zone 3 · Cloud or self-hosted"
          title="Control plane"
          icon={<Cloud className="h-4 w-4" aria-hidden="true" />}
          items={[
            "Mission engine & human approvals",
            "Policy decisions + hash-chained audit log",
            "MCAP telemetry archive & simulation",
            "Governed MCP gateway for AI agents",
          ]}
          footer="PostgreSQL row-level security keeps every organization isolated."
        />
      </div>
    </figure>
  );
}
