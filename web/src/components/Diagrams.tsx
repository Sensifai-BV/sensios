import { ArrowRight, Bot, Cloud, Cpu, Database, ShieldCheck, Sparkles, Terminal, Users } from "lucide-react";
import type { ReactNode } from "react";
import type { MissionState } from "../lib/api";
import "../styles/architecture.css";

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
/* Architecture: three zones and the one outbound link between them    */
/* Mirrors services/edge_gateway (EdgeGatewayAgent.sync_once and       */
/* execute_local_step): the gateway POSTs /v1/edge/sync over mTLS,     */
/* events ride up in the request, commands come back in the reply,     */
/* and four gates run on site before any step reaches a robot.         */
/* ------------------------------------------------------------------ */

type LaneProps = { dir: "fwd" | "back"; tone: "up" | "down" | "local"; title: string; detail?: string };

function Lane({ dir, tone, title, detail }: LaneProps) {
  return (
    <div className="arch-lane" data-dir={dir} data-tone={tone}>
      <span className="arch-line" aria-hidden="true">
        <i className="arch-dot" />
      </span>
      <span className="arch-lane-text">
        {title}
        {detail ? <small>{detail}</small> : null}
      </span>
    </div>
  );
}

function Zone({
  kicker,
  title,
  icon,
  children,
}: {
  kicker: string;
  title: string;
  icon: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="arch-zone" aria-label={`${kicker}: ${title}`}>
      <div className="arch-zone-head">
        <span className="arch-zone-icon" aria-hidden="true">
          {icon}
        </span>
        <div>
          <div className="arch-kicker">{kicker}</div>
          <div className="arch-title">{title}</div>
        </div>
      </div>
      {children}
    </section>
  );
}

export function ArchitectureDiagram({ dark = false }: { dark?: boolean }) {
  return (
    <figure className="arch" data-dark={dark} aria-label="SensiOS RobotOps architecture: robots, site gateway and control plane">
      <div className="arch-grid">
        <Zone kicker="Zone 1 · Robots" title="Robots & adapters" icon={<Bot className="h-4 w-4" />}>
          <div>
            <div className="arch-label">Speaks to</div>
            <ul className="arch-rows">
              <li className="arch-row">
                ROS 2 Lyrical &amp; Jazzy
                <small>Humble compatible</small>
              </li>
              <li className="arch-row">
                ROS 1 Noetic
                <small>In its own isolated container</small>
              </li>
              <li className="arch-row">
                VDA 5050 · ISO 21423 · Open-RMF
                <small>Fleet interoperability bridges</small>
              </li>
            </ul>
          </div>
          <p className="arch-note">
            One adapter per robot type turns every robot into the same canonical model. Safety controllers and E-stops stay
            where they are.
          </p>
        </Zone>

        <div className="arch-link">
          <div className="arch-lanes">
            <Lane dir="back" tone="local" title="Steps" detail="local HTTP" />
            <Lane dir="fwd" tone="local" title="Health & results" detail="live probes" />
          </div>
          <div className="arch-link-caption">Local network only</div>
        </div>

        <Zone kicker="Zone 2 · On site" title="Site gateway" icon={<Cpu className="h-4 w-4" />}>
          <div>
            <div className="arch-label">Before anything moves</div>
            <ol className="arch-rows arch-gates">
              <li className="arch-row">
                Tenant &amp; site match
                <small>Commands for another site are refused</small>
              </li>
              <li className="arch-row">
                Lease fencing token
                <small>A stale holder can never drive the robot</small>
              </li>
              <li className="arch-row">
                Live health probe
                <small>The robot answers now, with no E-stop asserted</small>
              </li>
              <li className="arch-row">
                Operating envelope
                <small>Speed, turn rate and allowed zones</small>
              </li>
            </ol>
          </div>
          <div className="arch-wal">
            <Database className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Link down? Every result is written to a crash-safe local log and replayed in order when it returns.</span>
          </div>
        </Zone>

        <div className="arch-link" data-wall="true">
          <span className="arch-wall">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Site firewall · no inbound ports
          </span>
          <div className="arch-lanes">
            <Lane dir="fwd" tone="up" title="Events & results" detail="sent by the gateway" />
            <Lane dir="back" tone="down" title="Approved commands" detail="returned in the reply" />
          </div>
          <div className="arch-link-caption">
            The gateway opens every connection: <code>mTLS</code>, outbound only
          </div>
        </div>

        <Zone kicker="Zone 3 · Cloud or your servers" title="Control plane" icon={<Cloud className="h-4 w-4" />}>
          <div>
            <div className="arch-label">Who can ask</div>
            <div className="arch-actors">
              <span className="arch-actor">
                <Users className="h-4 w-4" aria-hidden="true" />
                Operators
                <small>Console</small>
              </span>
              <span className="arch-actor">
                <Terminal className="h-4 w-4" aria-hidden="true" />
                Scripts
                <small>API</small>
              </span>
              <span className="arch-actor">
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                AI agents
                <small>MCP · propose only</small>
              </span>
            </div>
          </div>
          <div>
            <div className="arch-label">Every mission</div>
            <ol className="arch-pipe">
              <li>
                Validated
                <small>Policy, envelope and robot health</small>
              </li>
              <li>
                Approved by a person
                <small>When the risk class requires it</small>
              </li>
              <li>
                Queued with a lease
                <small>One mission per robot at a time</small>
              </li>
              <li>
                Recorded
                <small>Hash-chained audit log you can verify</small>
              </li>
            </ol>
          </div>
          <p className="arch-note">PostgreSQL row-level security keeps every organization isolated.</p>
        </Zone>
      </div>
    </figure>
  );
}
