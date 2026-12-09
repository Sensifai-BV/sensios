import { ArrowRight, Bot, Cloud, Cpu } from "lucide-react";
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

type LaneProps = { dir: "fwd" | "back" | "both"; tone: "up" | "down" | "local"; label: string };

function Lane({ dir, tone, label }: LaneProps) {
  return (
    <div className="arch-lane" data-dir={dir} data-tone={tone}>
      <span className="arch-line" aria-hidden="true">
        {dir === "both" ? null : <i className="arch-dot" />}
      </span>
      <span className="arch-lane-label">{label}</span>
    </div>
  );
}

function Node({ className, kicker, title, icon }: { className: string; kicker: string; title: string; icon: ReactNode }) {
  return (
    <div className={`arch-node ${className}`}>
      <span className="arch-icon" aria-hidden="true">
        {icon}
      </span>
      <div>
        <div className="arch-kicker">{kicker}</div>
        <div className="arch-title">{title}</div>
      </div>
    </div>
  );
}

export function ArchitectureDiagram({ dark = false }: { dark?: boolean }) {
  return (
    <figure className="arch" data-dark={dark} aria-label="SensiOS RobotOps architecture: robots, site gateway and control plane">
      <div className="arch-grid">
        <Node className="arch-n1" kicker="Zone 1" title="Robots" icon={<Bot className="h-[18px] w-[18px]" />} />
        <div className="arch-details arch-d1">
          <p className="arch-lead">One adapter per robot type. Your safety controllers and E-stops stay in charge.</p>
          <ul className="arch-list">
            <li>ROS 2 Lyrical &amp; Jazzy</li>
            <li>ROS 1 Noetic, isolated</li>
            <li>VDA 5050, ISO 21423, Open-RMF</li>
          </ul>
        </div>

        <div className="arch-link arch-l1">
          <Lane dir="both" tone="local" label="Local network" />
        </div>

        <Node className="arch-n2" kicker="Zone 2" title="Site gateway" icon={<Cpu className="h-[18px] w-[18px]" />} />
        <div className="arch-details arch-d2">
          <p className="arch-lead">Checks every step on site before a robot moves.</p>
          <ul className="arch-list">
            <li>Right tenant and site</li>
            <li>Valid lease fencing token</li>
            <li>Robot healthy, no E-stop</li>
            <li>Within speed and zone limits</li>
          </ul>
          <p className="arch-lead">Offline, it logs locally and replays later.</p>
        </div>

        <div className="arch-link arch-l2" data-wall="true">
          <Lane dir="fwd" tone="up" label="Events and results" />
          <Lane dir="back" tone="down" label="Approved commands" />
          <span className="arch-wall">Firewall · outbound only</span>
        </div>

        <Node className="arch-n3" kicker="Zone 3" title="Control plane" icon={<Cloud className="h-[18px] w-[18px]" />} />
        <div className="arch-details arch-d3">
          <p className="arch-lead">In the cloud or on your servers. Operators, scripts and AI agents ask here.</p>
          <ul className="arch-list">
            <li>Validated against policy</li>
            <li>Approved by a person when risky</li>
            <li>One mission per robot at a time</li>
            <li>Recorded in a verifiable audit log</li>
          </ul>
        </div>
      </div>
    </figure>
  );
}
