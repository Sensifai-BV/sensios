import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, Info } from "lucide-react";
import { ArchitectureDiagram, MissionLifecycleDiagram } from "../components/Diagrams";
import { MarketingFooter, MarketingHeader } from "../components/MarketingChrome";
import { ProductVideo } from "../components/ProductVideo";
import type { Theme } from "../lib/theme";

const SECTIONS: { id: string; title: string; group: string }[] = [
  { id: "overview", title: "Overview", group: "Start here" },
  { id: "concepts", title: "Core concepts", group: "Start here" },
  { id: "architecture", title: "Architecture", group: "Start here" },
  { id: "first-run", title: "Your first mission", group: "Start here" },
  { id: "robots", title: "Connecting robots", group: "Operate" },
  { id: "gateways", title: "Edge gateways", group: "Operate" },
  { id: "missions", title: "Mission lifecycle", group: "Operate" },
  { id: "approvals", title: "Approvals", group: "Operate" },
  { id: "reconciliation", title: "Reconciliation", group: "Operate" },
  { id: "estop", title: "Emergency stop", group: "Operate" },
  { id: "telemetry", title: "Telemetry & evidence", group: "Data" },
  { id: "simulation", title: "Simulation & model weights", group: "Data" },
  { id: "agents", title: "AI agents (MCP)", group: "Govern" },
  { id: "roles", title: "Roles & permissions", group: "Govern" },
  { id: "audit", title: "Audit log", group: "Govern" },
  { id: "editions", title: "Editions & licensing", group: "Govern" },
  { id: "deploy", title: "Deploy & operate", group: "Reference" },
  { id: "console", title: "Console tour", group: "Reference" },
  { id: "troubleshooting", title: "Troubleshooting", group: "Reference" },
  { id: "glossary", title: "Glossary", group: "Reference" },
];

function useActiveSection() {
  const [active, setActive] = useState(SECTIONS[0].id);
  useEffect(() => {
    const els = SECTIONS.map((s) => document.getElementById(s.id)).filter(Boolean) as HTMLElement[];
    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id);
      },
      { rootMargin: "-90px 0px -65% 0px" }
    );
    els.forEach((el) => obs.observe(el));
    return () => obs.disconnect();
  }, []);
  return active;
}

function Section({ id, title, lead, children }: { id: string; title: string; lead?: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-24 border-t border-line pt-10 first:border-t-0 first:pt-0">
      <h2 className="text-2xl font-semibold tracking-tight text-ink">
        <a href={`#${id}`} className="hover:underline">
          {title}
        </a>
      </h2>
      {lead && <p className="mt-2 text-[17px] leading-relaxed text-muted">{lead}</p>}
      <div className="prose-code mt-5 space-y-4 text-[15px] leading-relaxed text-ink">{children}</div>
    </section>
  );
}

function H3({ children }: { children: ReactNode }) {
  return <h3 className="pt-2 text-[17px] font-semibold text-ink">{children}</h3>;
}

function Callout({ tone = "info", title, children }: { tone?: "info" | "warning"; title: string; children: ReactNode }) {
  const warn = tone === "warning";
  return (
    <div className={`flex gap-3 rounded-[var(--aui-radius-sm)] border p-4 ${warn ? "border-warn/30 bg-warn-bg" : "border-accent/20 bg-accent-soft"}`}>
      {warn ? (
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
      ) : (
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent-soft-ink" aria-hidden="true" />
      )}
      <div className="text-sm">
        <div className={`font-semibold ${warn ? "text-warn" : "text-accent-soft-ink"}`}>{title}</div>
        <div className="mt-1 text-ink">{children}</div>
      </div>
    </div>
  );
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-[var(--aui-radius-sm)] border border-line">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h} className="border-b border-line bg-subtle px-3.5 py-2.5 text-xs font-semibold text-muted">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line last:border-b-0">
              {r.map((c, j) => (
                <td key={j} className="px-3.5 py-2.5 align-top">
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Code({ children, label }: { children: string; label: string }) {
  return (
    <pre tabIndex={0} aria-label={label} className="overflow-x-auto rounded-[var(--aui-radius-sm)] bg-navy p-4 font-mono text-[13px] leading-relaxed text-white/85">
      {children}
    </pre>
  );
}

function Steps({ items }: { items: { t: string; d: ReactNode }[] }) {
  return (
    <ol className="space-y-3">
      {items.map((it, i) => (
        <li key={it.t} className="flex gap-3">
          <span className="tabular-nums mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-semibold text-accent-ink">
            {i + 1}
          </span>
          <div>
            <div className="font-semibold">{it.t}</div>
            <div className="text-[14px] text-muted">{it.d}</div>
          </div>
        </li>
      ))}
    </ol>
  );
}

const Y = <span className="font-semibold text-ok">✓</span>;
const N = <span className="text-faint">—</span>;

export function DocsPage({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  const active = useActiveSection();
  const groups = Array.from(new Set(SECTIONS.map((s) => s.group)));

  return (
    <div className="min-h-screen bg-bg text-ink">
      <MarketingHeader theme={theme} onToggleTheme={onToggleTheme} />

      <div className="border-b border-line bg-surface">
        <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
          <div className="text-[13px] font-semibold tracking-wide text-accent uppercase">Documentation</div>
          <h1 className="mt-2 text-4xl font-semibold tracking-tight">How SensiOS RobotOps works</h1>
          <p className="mt-3 max-w-2xl text-lg text-muted">
            A guide to the concepts, safety model and day-to-day workflows of the platform — from
            connecting your first robot to proving what it did.
          </p>
          <p className="mt-3 text-xs text-faint">Applies to release 1.0.0-rc.1 · Community and Enterprise editions</p>
          <div className="mt-10">
            <h2 className="mb-3 text-[13px] font-semibold text-ink">
              Video walkthrough <span className="font-normal text-faint">· 3:45, narrated, captions available</span>
            </h2>
            <ProductVideo name="sensios-walkthrough-v2" title="SensiOS RobotOps walkthrough" chapters />
          </div>
        </div>
      </div>

      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[220px_1fr]">
        <nav aria-label="On this page" className="hidden lg:block">
          <div className="sticky top-24 max-h-[calc(100vh-7rem)] space-y-5 overflow-y-auto pb-6">
            {groups.map((g) => (
              <div key={g}>
                <div className="mb-1.5 text-[11px] font-semibold tracking-wider text-faint uppercase">{g}</div>
                <ul className="space-y-0.5 border-l border-line">
                  {SECTIONS.filter((s) => s.group === g).map((s) => (
                    <li key={s.id}>
                      <a
                        href={`#${s.id}`}
                        aria-current={active === s.id ? "location" : undefined}
                        className={`-ml-px block border-l-2 py-1 pl-3 text-[13px] ${
                          active === s.id
                            ? "border-accent font-semibold text-accent"
                            : "border-transparent text-muted hover:border-line-strong hover:text-ink"
                        }`}
                      >
                        {s.title}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </nav>

        <main className="min-w-0 max-w-3xl space-y-12">
          <Section
            id="overview"
            title="Overview"
            lead="SensiOS RobotOps is a vendor-neutral control plane for robot fleets. It sits between your people, your software (including AI agents) and your robots, and makes sure every command is allowed, checked and recorded."
          >
            <p>It does four jobs:</p>
            <ul className="list-disc space-y-1.5 pl-5">
              <li><strong>Connects</strong> robots running ROS 2, ROS 1 Noetic or fleet protocols such as VDA 5050 through small adapters.</li>
              <li><strong>Governs</strong> who and what may act on each robot, with roles, workspaces and human approvals.</li>
              <li><strong>Runs missions</strong> through a strict lifecycle that never guesses after a lost connection.</li>
              <li><strong>Proves</strong> what happened with a tamper-evident audit log and recorded telemetry.</li>
            </ul>
            <Callout tone="warning" title="What it is not">
              RobotOps is not a safety PLC, a certified safety controller or a real-time motion
              controller. Keep your hardware E-stops and safety-rated systems. RobotOps adds
              governance and evidence on top of them.
            </Callout>
          </Section>

          <Section id="concepts" title="Core concepts" lead="Everything in RobotOps belongs to exactly one organization, and is scoped further down this hierarchy.">
            <div className="rounded-[var(--aui-radius)] border border-line bg-surface p-4">
              {[
                { n: "Organization", d: "Your company or tenant. Data never crosses organizations — PostgreSQL row-level security enforces it in the database itself." },
                { n: "Workspace", d: "An environment: simulation, staging or production. The console shows a coloured banner for the active one." },
                { n: "Site", d: "A physical location (or simulated one) with its own time zone and gateways." },
                { n: "Fleet", d: "A group of robots at a site, e.g. “AMRs hall 2”." },
                { n: "Robot", d: "One machine, described in a canonical model: middleware, vendor, operating envelope, capabilities." },
                { n: "Capability", d: "Something a robot can do, such as nav.navigate_to_pose@1.0.0, with a risk class and a health check." },
              ].map((c, i) => (
                <div key={c.n} className="flex gap-3 py-2" style={{ paddingLeft: `${i * 14}px` }}>
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-accent" aria-hidden="true" />
                  <div>
                    <span className="font-semibold">{c.n}</span>
                    <span className="text-muted"> — {c.d}</span>
                  </div>
                </div>
              ))}
            </div>
            <p>
              <strong>Teams</strong> group members inside an organization. <strong>Agents</strong> are
              AI principals that act on behalf of a member with a narrower scope.
            </p>
          </Section>

          <Section id="architecture" title="Architecture" lead="The platform is split into three zones, and trust flows in one direction: from the site out to the control plane.">
            <ArchitectureDiagram />
            <H3>Zone 1 — robots and adapters</H3>
            <p>
              An adapter runs next to each robot (or robot type) and translates its native interface
              into the canonical robot model. ROS 1 Noetic adapters run in their own Python 3.8
              container, so the rest of the platform never imports ROS 1 code.
            </p>
            <H3>Zone 2 — edge gateway</H3>
            <p>
              One gateway per site. It opens outbound TLS 1.3 connections with mutual
              authentication and keeps a crash-safe local queue, so commands and events survive
              restarts and network outages.
            </p>
            <H3>Zone 3 — control plane</H3>
            <p>
              The API, mission engine, policy engine, audit log, telemetry archive, simulation runner
              and MCP gateway. It runs as a managed service or fully self-hosted, including
              air-gapped.
            </p>
          </Section>

          <Section id="first-run" title="Your first mission" lead="The fastest way to understand RobotOps is to run one mission end-to-end in a simulation workspace.">
            <Steps
              items={[
                { t: "Sign in", d: "Use your organization’s single sign-on (OIDC). Local developer installs can enable a sandbox sign-in." },
                { t: "Pick the simulation workspace", d: "Use the workspace switcher in the sidebar. The blue banner confirms nothing physical will move." },
                { t: "Check your robots", d: <>Open <em>Robots</em> and press <em>Probe health</em>. Only robots that answer are available for missions.</> },
                { t: "Create a mission", d: <>In <em>Missions</em>, choose a robot, a speed and a risk class. High-risk missions wait for approval.</> },
                { t: "Approve it", d: <>A reviewer opens <em>Approvals</em>, checks the details and approves the exact payload.</> },
                { t: "Dispatch and inspect", d: <>Dispatch the mission, then open <em>Inspect evidence</em> to see the verified postcondition and the recorded MCAP frames.</> },
              ]}
            />
          </Section>

          <Section id="robots" title="Connecting robots" lead="A robot appears in RobotOps when its adapter registers it. It becomes usable only when it proves it is healthy.">
            <Table
              head={["Middleware", "Support level", "How it connects"]}
              rows={[
                ["ROS 2 Lyrical, Jazzy", "Primary", "ROS 2 adapter (actions, services, topics)"],
                ["ROS 2 Humble", "Compatibility profile", "Same adapter, Humble image"],
                ["ROS 1 Noetic", "Isolated bridge", "Separate Python 3.8 container"],
                ["VDA 5050 v3.0.0, ISO 21423, Open-RMF", "Interoperability only", "Fleet adapter / bridge"],
              ]}
            />
            <H3>Health you can trust</H3>
            <p>
              Seeing a ROS topic does not mean a robot works. A capability is marked
              <code>AVAILABLE</code> only after a short-deadline health call succeeds, and telemetry must
              be fresher than <strong>2 seconds</strong>. Otherwise the robot is shown as stale and the
              policy engine refuses to actuate it.
            </p>
            <H3>Registering a robot in the console</H3>
            <p>
              Go to <em>Robots → Register robot</em>. Choose the site, middleware and ROS domain, and
              either point to the adapter directly (useful in development) or name the edge gateway
              that will pull its commands (recommended in production).
            </p>
          </Section>

          <Section id="gateways" title="Edge gateways" lead="The gateway is the only RobotOps component inside the factory network that talks to the outside world — and it only ever dials out.">
            <ul className="list-disc space-y-1.5 pl-5">
              <li><strong>Outbound only:</strong> no inbound firewall rules. The gateway polls <code>/api/v1/edge/sync</code>.</li>
              <li><strong>Strong identity:</strong> mutual TLS with a SPIFFE ID such as <code>spiffe://robotops.sensifai/org/…/site/…/gw/…</code>.</li>
              <li><strong>Crash-safe:</strong> a local SQLite queue (write-ahead log, full sync) replays pending events after a restart without running anything twice.</li>
              <li><strong>Offline tolerant:</strong> events are buffered while the link is down and replayed when it returns.</li>
            </ul>
            <p>Connected gateways, their last sync and event counts are listed under <em>Edge gateways</em> in the console.</p>
          </Section>

          <Section id="missions" title="Mission lifecycle" lead="Every action that can move a robot is a mission, and every mission follows the same 16-state lifecycle.">
            <div className="rounded-[var(--aui-radius)] border border-line bg-surface p-4">
              <MissionLifecycleDiagram />
            </div>
            <H3>Risk classes</H3>
            <Table
              head={["Risk class", "Example", "Needs human approval"]}
              rows={[
                [<code>read</code>, "Read status or topics", "No"],
                [<code>low_motion</code>, "Slow repositioning inside a safe zone", "No"],
                [<code>high_risk_actuation</code>, "Navigation at speed, arm motion", <strong>Yes</strong>],
                [<code>destructive</code>, "Irreversible or tool-using actions", <strong>Yes</strong>],
              ]}
            />
            <p>
              Before a mission is queued, the robot takes a <strong>lease</strong> with a
              monotonically increasing <strong>fencing token</strong>. Any command carrying an older
              token is rejected, so a late or duplicated command can never act on the robot.
            </p>
          </Section>

          <Section id="approvals" title="Approvals" lead="Approvals put a person between intent and motion — and make sure they approve exactly what will run.">
            <ul className="list-disc space-y-1.5 pl-5">
              <li>The approval covers a <strong>SHA-256 digest</strong> of the mission payload, the robot, a one-time nonce and an expiry time.</li>
              <li>Each approval can be used <strong>once</strong>. Changing any parameter requires a new approval.</li>
              <li>Approvals <strong>expire</strong>; an expired request must be re-submitted.</li>
              <li>AI agents can never approve. Approval is a human-only permission.</li>
              <li>In Enterprise, <strong>4-eyes</strong> is enforced: the approver must be a different person from the requester.</li>
            </ul>
            <p>Reviewers work from the <em>Approvals</em> inbox, which shows the robot, site, risk class, requester and expiry next to the digest.</p>
          </Section>

          <Section id="reconciliation" title="Reconciliation" lead="When the platform cannot know whether a command ran, it stops and asks a person.">
            <p>
              If the link to the robot drops mid-step or a step times out, the mission moves to
              <code>OUTCOME_UNKNOWN</code> and then <code>RECONCILIATION_REQUIRED</code>. Automatic retry is
              blocked — retrying a physical action that may already have happened is how accidents
              happen.
            </p>
            <Steps
              items={[
                { t: "Check the robot", d: "Look at the robot, its pose and recent telemetry." },
                { t: "Record the outcome", d: <>In <em>Approvals</em>, choose succeeded, failed or cancelled and add a short note.</> },
                { t: "Continue safely", d: "The fencing token advances, so any stale command still in flight is rejected." },
              ]}
            />
          </Section>

          <Section id="estop" title="Emergency stop" lead="Safety actions are never blocked by quotas, billing state or rate limits.">
            <p>
              The <em>Emergency stop</em> button in the console header asserts a stop on every robot in the
              active workspace. Individual robots can be stopped from the <em>Robots</em> page.
              Clearing a stop always asks for confirmation.
            </p>
            <p>These actions are exempt from every commercial limit:</p>
            <div className="flex flex-wrap gap-2">
              {["robot.estop", "mission.cancel", "mission.reconcile", "health.probe", "audit.read", "telemetry.safety_read", "auth.login"].map((a) => (
                <code key={a} className="rounded-full border border-line bg-surface px-2.5 py-0.5 text-xs">
                  {a}
                </code>
              ))}
            </div>
            <Callout tone="warning" title="Software stop is not a hardware E-stop">
              The console stop sends a stop command through the platform. It complements, and never
              replaces, the physical emergency stops on your machines.
            </Callout>
          </Section>

          <Section id="telemetry" title="Telemetry & evidence" lead="Runs are recorded in MCAP, the open format used across the robotics ecosystem.">
            <ul className="list-disc space-y-1.5 pl-5">
              <li>Recordings are checksummed (CRC and SHA-256) and stored per organization in S3-compatible storage or on disk.</li>
              <li>A local spool with a disk cap keeps recording when storage is temporarily unreachable.</li>
              <li>Each finished mission keeps an <strong>evidence record</strong>: terminal state, fencing token, whether the postcondition was verified, observed pose, and the MCAP file and its hash.</li>
            </ul>
            <p>Open <em>Telemetry</em> to browse recordings and decode their frames in the browser.</p>
          </Section>

          <Section id="simulation" title="Simulation & model weights" lead="Test missions in a deterministic simulator before anything moves, and keep unsafe model files out.">
            <p>
              The simulator runs kinematic scenarios (and headless Gazebo where available), stores each
              run and its MCAP trace, and reports pass or fail. Use the simulation workspace for this.
            </p>
            <p>
              Model weights must be in <code>.safetensors</code> format. Files containing Python pickle
              data or ZIP archives — including PyTorch <code>.pt</code> files renamed to
              <code>.safetensors</code> — are rejected by inspecting their bytes, not their name.
            </p>
          </Section>

          <Section id="agents" title="AI agents (MCP)" lead="AI agents reach your fleet through a governed Model Context Protocol server, never directly.">
            <ul className="list-disc space-y-1.5 pl-5">
              <li>Every agent acts on behalf of a named member, with at most that member’s permissions.</li>
              <li>You choose the workspaces, sites and capabilities it may use, and its maximum risk class.</li>
              <li>Agents can never manage the organization, teams, billing, deployment or approve missions.</li>
              <li>Risky missions an agent proposes stop at <code>PENDING_APPROVAL</code> for a person to decide.</li>
              <li>Revoking an agent takes effect immediately.</li>
            </ul>
            <p>Supported transports: Streamable HTTP with OAuth (protocol version 2026-07-28) and local STDIO.</p>
          </Section>

          <Section id="roles" title="Roles & permissions" lead="Six built-in roles. A member has one role per organization.">
            <Table
              head={["Permission", "Owner", "Admin", "Operator", "Reviewer", "Auditor", "Viewer"]}
              rows={[
                ["View sites, robots, telemetry", Y, Y, Y, Y, Y, Y],
                ["Emergency stop", Y, Y, Y, Y, N, N],
                ["Create & dispatch missions", Y, Y, Y, N, N, N],
                ["Approve missions", Y, Y, N, Y, N, N],
                ["Cancel & reconcile missions", Y, Y, Y, Y, N, N],
                ["Run simulations", Y, Y, Y, N, N, N],
                ["Read audit log", Y, Y, N, Y, Y, N],
                ["Manage sites", Y, Y, N, N, N, N],
                ["Manage organization & teams", Y, Y, N, N, N, N],
                ["Billing & deployment", Y, Y, N, N, N, N],
              ]}
            />
            <p>
              An organization must always keep at least one active owner. Removing or demoting the last
              owner is refused (HTTP 409) by both the application and a database trigger.
            </p>
          </Section>

          <Section id="audit" title="Audit log" lead="Every policy decision — allowed or denied — is written to an append-only, hash-chained log.">
            <p>
              Each entry stores the SHA-256 hash of the previous entry for the same organization. Editing
              or deleting any entry breaks the chain. In <em>Audit log</em>, <em>Verify hash chain</em>
              recomputes the whole chain and reports whether it is intact.
            </p>
          </Section>

          <Section id="editions" title="Editions & licensing" lead="Community and Enterprise share the same core. Nothing that affects safety is Enterprise-only.">
            <Table
              head={["", "Community", "Enterprise"]}
              rows={[
                ["Licence", "Apache-2.0", "Sensifai commercial"],
                ["Control plane, adapters, gateway, console", Y, Y],
                ["Missions, approvals, reconciliation, E-stop", Y, Y],
                ["Audit chain, MCAP telemetry, simulation, MCP", Y, Y],
                ["Limits", "1 org · 3 workspaces · 25 robots · 25 users", "Unlimited or per signed licence"],
                ["Mandatory 4-eyes approval", N, Y],
                ["SCIM 2.0 directory sync", N, Y],
                ["Offline Ed25519 licences (air-gap)", N, Y],
                ["Marketplace billing with safe degradation", N, Y],
                ["Backup / restore / support-bundle CLI, Helm chart", N, Y],
              ]}
            />
            <p>
              If an Enterprise subscription lapses, the platform degrades to read-only for non-safety
              actions. E-stop, cancel and reconciliation keep working.
            </p>
          </Section>

          <Section id="deploy" title="Deploy & operate" lead="Both editions ship as Docker Compose stacks; Enterprise also ships a Helm chart.">
            <H3>Community</H3>
            <Code label="Community deployment commands">{`cp deploy/community/.env.example deploy/community/.env
# edit .env and set real passwords
docker compose --env-file deploy/community/.env \\
  -f deploy/community/compose.yaml up -d --build`}</Code>
            <H3>Enterprise (self-hosted)</H3>
            <p>
              Licensed customers receive the Enterprise images, Compose and Helm manifests, an offline
              Ed25519 licence and its verification key from the private SensiOS Enterprise
              distribution. The steps mirror Community: copy the example environment, set database
              credentials and <code>ROBOTOPS_LICENSE_PUBKEY_PEM</code>, then start the stack.
            </p>
            <H3>Enterprise (hosted by Sensifai)</H3>
            <p>
              Nothing to install for the control plane: subscribe on the Sensifai Marketplace, sign in
              with your Sensifai account and connect each site through the edge gateway.
            </p>
            <H3>Backup & restore</H3>
            <Code label="Backup and restore commands">{`./deploy/scripts/backup-stack.sh  <project> deploy/community/compose.yaml /var/backups/robotops/snap-1
./deploy/scripts/restore-stack.sh <project> deploy/community/compose.yaml /var/backups/robotops/snap-1`}</Code>
            <p>
              Detailed guides live in the repository under <code>docs/</code>: guides, operations
              runbooks (migrations, backup and restore, troubleshooting), configuration reference and
              security notes.
            </p>
          </Section>

          <Section id="console" title="Console tour" lead="Where to find things in the web console.">
            <Table
              head={["Page", "Use it to"]}
              rows={[
                [<strong>Overview</strong>, "See what needs attention: approvals, locked missions, stale or stopped robots, gateways."],
                [<strong>Sites</strong>, "Create organizations, workspaces and sites."],
                [<strong>Robots</strong>, "Register robots, probe health, set adapter endpoints, stop or release robots."],
                [<strong>Missions</strong>, "Create, dispatch, abort and inspect missions."],
                [<strong>Approvals</strong>, "Approve or reject pending missions and reconcile locked ones."],
                [<strong>Telemetry</strong>, "Browse and decode MCAP recordings."],
                [<strong>Simulation</strong>, "Run scenarios and check model weight files."],
                [<strong>Diagnostics</strong>, "Check database isolation, storage and fleet health."],
                [<strong>AI agents</strong>, "Register and revoke MCP agent principals."],
                [<strong>Team & access</strong>, "Invite members, set roles, build teams."],
                [<strong>Audit log</strong>, "Read and verify the decision hash chain."],
                [<strong>Edge gateways</strong>, "See connected site gateways and their sync status."],
                [<strong>Edition & billing</strong>, "See edition, quotas and features; install an offline licence."],
              ]}
            />
          </Section>

          <Section id="troubleshooting" title="Troubleshooting">
            <Table
              head={["Symptom", "Likely cause", "What to do"]}
              rows={[
                ["Dispatch refused: readiness denied (403)", "Health call failed or telemetry older than 2 s", "Restore the adapter link, then Probe health."],
                ["Mission stuck in Reconciliation required", "Link dropped mid-step; retry is blocked on purpose", "Check the robot and record the outcome in Approvals."],
                ["Sign-in rejected (401)", "Token issuer or audience does not match the API settings", "Compare the token’s iss/aud with ROBOTOPS_OIDC_ISSUER and the API audience."],
                ["Gateway rejected (403)", "Gateway SPIFFE ID does not match the organization", "Re-issue the gateway identity for the right org/site."],
                ["Model file rejected", "File contains pickle or ZIP data", "Export the weights with safetensors."],
                ["“Community quota reached”", "Soft limit of the Community edition", "Remove unused items or move to Enterprise. Safety actions still work."],
              ]}
            />
          </Section>

          <Section id="glossary" title="Glossary">
            <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[160px_1fr]">
              {[
                ["Adapter", "Process that translates a robot’s native interface to the canonical model."],
                ["Fencing token", "Increasing number attached to a robot lease; older tokens are rejected."],
                ["MCAP", "Open container format for robotics logs and telemetry."],
                ["MCP", "Model Context Protocol — the standard way AI agents call tools."],
                ["OUTCOME_UNKNOWN", "Mission state when the platform cannot know whether a step ran."],
                ["RLS", "PostgreSQL row-level security, used to isolate organizations."],
                ["SPIFFE", "Standard for workload identities used in gateway mTLS certificates."],
                ["4-eyes", "Rule that the approver must be a different person from the requester."],
              ].map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="font-semibold">{k}</dt>
                  <dd className="text-muted">{v}</dd>
                </div>
              ))}
            </dl>
          </Section>

          <div className="flex flex-wrap items-center justify-between gap-4 rounded-[var(--aui-radius)] border border-line bg-surface p-6">
            <div>
              <div className="font-semibold">Ready to try it?</div>
              <div className="text-sm text-muted">Start in a simulation workspace — nothing physical moves.</div>
            </div>
            <Link to="/app/overview" className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent hover:underline">
              Go to the console
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </main>
      </div>

      <MarketingFooter />
    </div>
  );
}
