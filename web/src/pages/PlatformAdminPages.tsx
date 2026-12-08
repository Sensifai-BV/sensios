import { Select } from "../components/ui/select";
import { Segmented, Sheet } from "../components/ui/primitives";
import { useState } from "react";
import { SubscriptionCard } from "../components/Subscription";
import {
  CheckCircle2,
  Database,
  KeyRound,
  Layers,
  Play,
  RefreshCw,
  Server,
  ShieldCheck,
  Users,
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
  Meter,
  Notice,
  PageHeader,
  StatusDot,
  inputClass,
  relativeTime,
  shortHash,
  textareaClass,
} from "../components/affect/AffectPrimitives";
import type {
  AgentSummary,
  AuditEntrySummary,
  CanonicalRobot,
  DiagnosticsSummary,
  EditionMeta,
  EntitlementSummary,
  GatewaySummary,
  OrgMemberSummary,
  RiskClass,
  SimRunSummary,
  SiteSummary,
  TeamSummary,
  TelemetryArtifactSummary,
  WorkspaceSummary,
} from "../lib/api";

const ROLES = ["owner", "admin", "reviewer", "operator", "auditor", "viewer"] as const;
const ROLE_HINT: Record<string, string> = {
  owner: "Everything, including billing and deployment",
  admin: "Manage org, teams, sites; approve missions",
  reviewer: "Approve, cancel and reconcile missions",
  operator: "Create, dispatch and cancel missions",
  auditor: "Read-only, plus the audit log",
  viewer: "Read-only",
};

/* ================================================================== */
/* Team & Audit                                                        */
/* ================================================================== */

export function TeamAndAuditPage({
  orgId,
  members,
  teams,
  auditEntries,
  auditValid,
  onAddMember,
  onChangeMemberRole,
  onRemoveMember,
  onCreateTeam,
  onAddTeamMember,
  onVerifyAudit,
  mode,
}: {
  orgId: string;
  members: OrgMemberSummary[];
  teams: TeamSummary[];
  auditEntries: AuditEntrySummary[];
  auditValid: { chain_valid: boolean; count: number } | null;
  onAddMember: (p: { user_id?: string; email: string; role: string }) => Promise<void>;
  onChangeMemberRole: (userId: string, role: string) => Promise<void>;
  onRemoveMember: (userId: string) => Promise<void>;
  onCreateTeam: (p: { team_id: string; name: string; description: string }) => Promise<void>;
  onAddTeamMember?: (teamId: string, userId: string) => Promise<void>;
  onVerifyAudit: () => Promise<void>;
  mode: "team" | "audit";
}) {
  const [newUserId, setNewUserId] = useState("");
  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserRole, setNewUserRole] = useState("operator");
  const [teamId, setTeamId] = useState("");
  const [teamName, setTeamName] = useState("");
  const [teamDesc, setTeamDesc] = useState("");
  const [assignTeamId, setAssignTeamId] = useState("");
  const [assignUserId, setAssignUserId] = useState("");
  const [teamAssignMsg, setTeamAssignMsg] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [decisionFilter, setDecisionFilter] = useState<"ALL" | "ALLOW" | "DENY">("ALL");

  if (mode === "team") {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Team & access"
          description={
            <>
              Members of <code className="font-mono">{orgId}</code>, their roles and teams. An organization always keeps at least one owner.
            </>
          }
        />

        <div className="grid gap-6 lg:grid-cols-2">
          <AffectCard title="Invite member" subtitle="Invite by email, or add a known user ID from your identity provider.">
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                void onAddMember({
                  ...(newUserId.trim() ? { user_id: newUserId.trim() } : {}),
                  email: newUserEmail.trim(),
                  role: newUserRole,
                }).then(() => {
                  setNewUserId("");
                  setNewUserEmail("");
                });
              }}
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="User ID (optional)" hint="Leave empty to invite by email.">
                  <input aria-label="Member User ID" placeholder="usr-eva" value={newUserId} onChange={(e) => setNewUserId(e.target.value)} className={inputClass} />
                </Field>
                <Field label="Email">
                  <input aria-label="Member Email" type="email" placeholder="eva@alpha.local" value={newUserEmail} onChange={(e) => setNewUserEmail(e.target.value)} required className={inputClass} />
                </Field>
              </div>
              <Field label="Role" hint={ROLE_HINT[newUserRole]}>
                <Select aria-label="Member Role" value={newUserRole} onValueChange={(v) => setNewUserRole(v)}>
                  {["operator", "reviewer", "admin", "auditor", "viewer", "owner"].map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </Select>
              </Field>
              <AffectButton type="submit" variant="primary">
                Add Member
              </AffectButton>
            </form>
          </AffectCard>

          <AffectCard title="Create team" subtitle="Group members, e.g. by site or shift.">
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                void onCreateTeam({ team_id: teamId.trim(), name: teamName.trim(), description: teamDesc.trim() }).then(() => {
                  setTeamId("");
                  setTeamName("");
                  setTeamDesc("");
                });
              }}
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Team ID">
                  <input aria-label="Team ID" placeholder="team-nav" value={teamId} onChange={(e) => setTeamId(e.target.value)} required className={inputClass} />
                </Field>
                <Field label="Name">
                  <input aria-label="Team Name" placeholder="Nav2 Integration" value={teamName} onChange={(e) => setTeamName(e.target.value)} required className={inputClass} />
                </Field>
              </div>
              <Field label="Description">
                <input aria-label="Team Description" placeholder="ROS 2 motion operators" value={teamDesc} onChange={(e) => setTeamDesc(e.target.value)} className={inputClass} />
              </Field>
              <AffectButton type="submit" variant="primary">
                Create Team
              </AffectButton>
            </form>
          </AffectCard>
        </div>

        <AffectCard title="Organization Members" subtitle={`${members.length} active member(s)`} padded={false}>
          {members.length === 0 ? (
            <div className="p-5">
              <EmptyState icon={<Users className="h-8 w-8" aria-hidden="true" />} title="No members yet" />
            </div>
          ) : (
            <ul className="divide-y divide-line">
              {members.map((m) => (
                <li key={m.user_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
                  <div className="flex min-w-0 items-center gap-3">
                    <span aria-hidden="true" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent-soft text-sm font-semibold text-accent-soft-ink uppercase">
                      {m.email.slice(0, 1)}
                    </span>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-semibold">{m.email}</span>
                        {m.role === "owner" && <AffectBadge tone="accent">owner</AffectBadge>}
                        {m.status === "invited" && <AffectBadge tone="warning">invited</AffectBadge>}
                      </div>
                      <div className="font-mono text-xs text-muted">{m.user_id}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Select
                      aria-label={`Change role for ${m.email}`}
                      value={m.role}
                      onValueChange={(v) => void onChangeMemberRole(m.user_id, v)}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </Select>
                    <ConfirmAction
                      label="Remove"
                      ariaLabel={`Remove member ${m.email}`}
                      prompt={`Remove ${m.email}?`}
                      confirmLabel="Confirm remove"
                      onConfirm={() => void onRemoveMember(m.user_id)}
                      variant="ghost"
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </AffectCard>

        <AffectCard title="Teams" subtitle={`${teams.length} team(s)`}>
          {onAddTeamMember && teams.length > 0 && members.length > 0 && (
            <form
              className="mb-5 flex flex-wrap items-end gap-3 rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3.5"
              onSubmit={(e) => {
                e.preventDefault();
                const tid = assignTeamId || teams[0].team_id;
                const uid = assignUserId || members[0].user_id;
                void onAddTeamMember(tid, uid).then(() => setTeamAssignMsg(`Assigned ${uid} to team ${tid}`));
              }}
            >
              <Field label="Team" className="min-w-[160px]">
                <Select aria-label="Assign Team" value={assignTeamId || teams[0].team_id} onValueChange={(v) => setAssignTeamId(v)}>
                  {teams.map((t) => (
                    <option key={t.team_id} value={t.team_id}>
                      {t.team_id}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Member" className="min-w-[160px]">
                <Select aria-label="Assign Team Member" value={assignUserId || members[0].user_id} onValueChange={(v) => setAssignUserId(v)}>
                  {members.map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.user_id}
                    </option>
                  ))}
                </Select>
              </Field>
              <AffectButton type="submit">Assign to Team</AffectButton>
              {teamAssignMsg && (
                <span role="status" className="text-[13px] font-medium text-ok">
                  {teamAssignMsg}
                </span>
              )}
            </form>
          )}
          {teams.length === 0 ? (
            <p className="text-sm text-muted">No teams registered yet.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {teams.map((t) => (
                <div key={t.team_id} className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-4">
                  <div className="font-semibold">{t.name}</div>
                  <div className="mt-0.5 font-mono text-xs text-faint">{t.team_id}</div>
                  {t.description && <p className="mt-2 text-[13px] text-muted">{t.description}</p>}
                </div>
              ))}
            </div>
          )}
        </AffectCard>
      </div>
    );
  }

  const shown = auditEntries.filter((a) => decisionFilter === "ALL" || a.decision === decisionFilter);
  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit log"
        description="Every policy decision is hash-chained to the previous one. Editing or deleting any entry breaks the chain."
        actions={
          <AffectButton
            variant="primary"
            disabled={verifying}
            onClick={() => {
              setVerifying(true);
              void onVerifyAudit().finally(() => setVerifying(false));
            }}
          >
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            Verify SHA-256 Hash Chain
          </AffectButton>
        }
      />

      {auditValid && (
        <Notice
          tone={auditValid.chain_valid ? "success" : "danger"}
          icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
          title={auditValid.chain_valid ? "Cryptographic Hash Chain Valid" : "TAMPER DETECTED"}
        >
          <span className="tabular-nums">Verified {auditValid.count} sequential decision entry(s)</span>
        </Notice>
      )}

      <AffectCard
        title="Recent Policy Decision Logs"
        subtitle={`${auditEntries.length} recorded`}
        padded={false}
        action={
          <Segmented
            aria-label="Filter decisions"
            value={decisionFilter}
            onValueChange={(v) => setDecisionFilter(v as "ALL" | "ALLOW" | "DENY")}
            items={[{ value: "ALL", label: "All" }, { value: "ALLOW", label: "Allowed" }, { value: "DENY", label: "Denied" }]}
          />
        }
      >
        {shown.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={<ShieldCheck className="h-8 w-8" aria-hidden="true" />} title="No decisions recorded yet">
              Dispatch a mission to record policy decisions into the SHA-256 audit chain.
            </EmptyState>
          </div>
        ) : (
          <ol className="relative divide-y divide-line">
            {shown.map((a) => (
              <li key={a.decision_id} className="grid gap-1.5 px-5 py-3.5 sm:grid-cols-[auto_1fr_auto] sm:items-center sm:gap-4">
                <AffectBadge tone={a.decision === "ALLOW" ? "success" : "danger"}>{a.decision}</AffectBadge>
                <div className="min-w-0 text-sm">
                  <code className="font-semibold">{a.action.capability}</code> on <code>{a.robot_id}</code>
                  <span className="ml-2 text-xs text-muted">{a.action.risk_class}</span>
                  <div className="mt-0.5 font-mono text-[11px] text-faint">
                    hash {shortHash(a.entry_sha256, 20)} · prev {shortHash(a.prev_audit_sha256, 12)}
                  </div>
                </div>
                <time dateTime={a.occurred_at} title={a.occurred_at} className="text-xs text-muted">
                  {relativeTime(a.occurred_at)}
                </time>
              </li>
            ))}
          </ol>
        )}
      </AffectCard>
    </div>
  );
}

/* ================================================================== */
/* Telemetry & Simulation                                              */
/* ================================================================== */

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function TelemetryAndSimPage({
  robots,
  activeWorkspaceId,
  sites,
  telemetryArtifacts,
  simRuns,
  onRecordTelemetry,
  onReadTelemetryMessages,
  onRunSim,
  onValidateWeights,
  mode,
}: {
  robots: CanonicalRobot[];
  activeWorkspaceId: string;
  sites: SiteSummary[];
  telemetryArtifacts: TelemetryArtifactSummary[];
  simRuns: SimRunSummary[];
  onRecordTelemetry: (p: { workspace_id: string; site_id: string; robot_id: string; topic: string; records: Record<string, unknown>[] }) => Promise<void>;
  onReadTelemetryMessages: (artifactId: string) => Promise<{ artifact: TelemetryArtifactSummary; messages: Record<string, unknown>[] }>;
  onRunSim: (p: {
    scenario_id: string;
    robot_id: string;
    workspace_id: string;
    site_id: string;
    target_x_m: number;
    target_y_m: number;
    linear_speed_mps: number;
  }) => Promise<void>;
  onValidateWeights: (filename: string, contentBase64: string) => Promise<{ valid: boolean; filename: string; header_keys: string[] }>;
  mode: "telemetry" | "sim";
}) {
  const wsRobots = robots.filter((r) => r.workspace_id === activeWorkspaceId);
  const robotChoices = wsRobots.length > 0 ? wsRobots : robots;
  const [selectedArt, setSelectedArt] = useState<{ artifact: TelemetryArtifactSummary; messages: Record<string, unknown>[] } | null>(null);
  const [scenarioId, setScenarioId] = useState("sim-nav-check");
  const [simRobotId, setSimRobotId] = useState(robotChoices[0]?.robot_id ?? "rob-lyrical-01");
  const [targetX, setTargetX] = useState("2.4");
  const [targetY, setTargetY] = useState("1.0");
  const [speed, setSpeed] = useState("0.8");
  const [weightStatus, setWeightStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [robotFilter, setRobotFilter] = useState("ALL");

  const siteFor = (robotId: string) =>
    robots.find((r) => r.robot_id === robotId)?.site_id ?? sites.find((s) => s.workspace_id === activeWorkspaceId)?.site_id ?? sites[0]?.site_id ?? "site-munich-1";

  if (mode === "telemetry") {
    const sampleRobot = robotChoices[0]?.robot_id ?? "rob-lyrical-01";
    const arts = [...telemetryArtifacts]
      .filter((t) => robotFilter === "ALL" || t.robot_id === robotFilter)
      .sort((a, b) => b.created_at.localeCompare(a.created_at));
    const artRobots = Array.from(new Set(telemetryArtifacts.map((t) => t.robot_id))).sort();
    return (
      <div className="space-y-6">
        <PageHeader
          title="Telemetry"
          description="MCAP flight recordings, checksummed and stored per organization. Decode any recording in the browser."
          actions={
            <AffectButton
              size="sm"
              variant="primary"
              onClick={() =>
                void onRecordTelemetry({
                  workspace_id: activeWorkspaceId,
                  site_id: siteFor(sampleRobot),
                  robot_id: sampleRobot,
                  topic: "/odom",
                  records: [
                    { seq: 1, pose: [0.1, 0.0, 0.0], linear_mps: 0.4 },
                    { seq: 2, pose: [0.5, 0.1, 0.02], linear_mps: 0.4 },
                  ],
                })
              }
            >
              <Layers className="h-4 w-4" aria-hidden="true" />
              Record Sample MCAP Trace
            </AffectButton>
          }
        />

        <div className="grid gap-4 sm:grid-cols-3">
          <AffectStatTile label="Recordings" value={telemetryArtifacts.length} />
          <AffectStatTile label="Frames stored" value={telemetryArtifacts.reduce((s, t) => s + t.message_count, 0)} />
          <AffectStatTile label="Archive size" value={formatBytes(telemetryArtifacts.reduce((s, t) => s + t.size_bytes, 0))} />
        </div>

        <AffectCard
          title="Archived MCAP Recordings"
          subtitle={`${arts.length} persisted artifact(s)`}
          padded={false}
          action={
            artRobots.length > 1 && (
              <label className="inline-flex items-center gap-2 text-[13px] text-muted">
                Robot
                <Select aria-label="Filter recordings by robot" value={robotFilter} onValueChange={(v) => setRobotFilter(v)}>
                  <option value="ALL">All robots</option>
                  {artRobots.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </Select>
              </label>
            )
          }
        >
          {arts.length === 0 ? (
            <div className="p-5">
              <EmptyState icon={<Layers className="h-8 w-8" aria-hidden="true" />} title="No MCAP telemetry recordings yet">
                Dispatch a mission or record a sample trace.
              </EmptyState>
            </div>
          ) : (
            <ul className="divide-y divide-line">
              {arts.map((t) => (
                <li key={t.artifact_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <code className="text-[13px] font-semibold">{t.artifact_id}</code>
                      <AffectBadge tone="accent">{t.topic}</AffectBadge>
                    </div>
                    <div className="mt-1 flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted">
                      <span>Robot {t.robot_id}</span>
                      {t.mission_id && <span>Mission {t.mission_id}</span>}
                      <span className="tabular-nums">{t.message_count} frames · {formatBytes(t.size_bytes)}</span>
                      <span>{relativeTime(t.created_at)}</span>
                    </div>
                    <div className="mt-0.5 truncate font-mono text-[11px] text-faint">
                      sha256 {shortHash(t.sha256, 16)} · {t.storage_uri}
                    </div>
                  </div>
                  <AffectButton size="sm" onClick={() => void onReadTelemetryMessages(t.artifact_id).then(setSelectedArt)}>
                    Read MCAP Frames
                  </AffectButton>
                </li>
              ))}
            </ul>
          )}
        </AffectCard>

        <Sheet
          open={!!selectedArt}
          onClose={() => setSelectedArt(null)}
          title={`Decoded MCAP Messages (${selectedArt?.artifact.artifact_id ?? ""})`}
          description={selectedArt ? `Topic ${selectedArt.artifact.topic} · SHA-256 ${shortHash(selectedArt.artifact.sha256, 16)}` : undefined}
          footer={<AffectButton onClick={() => setSelectedArt(null)}>Close Reader</AffectButton>}
        >
          {selectedArt && (
            <CodeBlock label={`Decoded MCAP messages for ${selectedArt.artifact.artifact_id}`} maxHeight="max-h-[70vh]">
              {JSON.stringify(selectedArt.messages, null, 2)}
            </CodeBlock>
          )}
        </Sheet>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Simulation"
        description="Run deterministic kinematic scenarios before anything moves, and check model weight files before they are deployed."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <AffectCard title="Run scenario" subtitle="Drives the robot model to a target pose and records the trajectory as MCAP.">
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              const rid = simRobotId || (robotChoices[0]?.robot_id ?? "rob-lyrical-01");
              void onRunSim({
                scenario_id: `${scenarioId.trim()}-${Date.now().toString().slice(-4)}`,
                robot_id: rid,
                workspace_id: activeWorkspaceId,
                site_id: siteFor(rid),
                target_x_m: Number(targetX) || 2.0,
                target_y_m: Number(targetY) || 1.0,
                linear_speed_mps: Number(speed) || 0.8,
              });
            }}
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Scenario prefix">
                <input aria-label="Scenario Prefix" value={scenarioId} onChange={(e) => setScenarioId(e.target.value)} required className={inputClass} />
              </Field>
              <Field label="Robot">
                <Select aria-label="Sim Target Robot" value={simRobotId} onValueChange={(v) => setSimRobotId(v)}>
                  {robotChoices.map((r) => (
                    <option key={r.robot_id} value={r.robot_id}>
                      {r.robot_id}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Target X (m)">
                <input aria-label="Target X" type="number" step="0.5" value={targetX} onChange={(e) => setTargetX(e.target.value)} className={inputClass} />
              </Field>
              <Field label="Target Y (m)">
                <input aria-label="Target Y" type="number" step="0.5" value={targetY} onChange={(e) => setTargetY(e.target.value)} className={inputClass} />
              </Field>
              <Field label="Speed (m/s)">
                <input aria-label="Simulation speed" type="number" step="0.1" min="0.1" value={speed} onChange={(e) => setSpeed(e.target.value)} className={inputClass} />
              </Field>
            </div>
            <AffectButton type="submit" variant="primary">
              <Play className="h-4 w-4" aria-hidden="true" />
              Run Sim Scenario
            </AffectButton>
          </form>
        </AffectCard>

        <AffectCard title="Model weight gate" subtitle="Only .safetensors files are accepted. Pickle and ZIP payloads are rejected by content, not by name.">
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <AffectButton
                onClick={() => {
                  const hdr = JSON.stringify({ __metadata__: { format: "pt" }, weight: { dtype: "F32", shape: [1], data_offsets: [0, 4] } });
                  const hBytes = new TextEncoder().encode(hdr);
                  const buf = new Uint8Array(8 + hBytes.length + 4);
                  new DataView(buf.buffer).setBigUint64(0, BigInt(hBytes.length), true);
                  buf.set(hBytes, 8);
                  const b64 = btoa(String.fromCharCode(...buf));
                  void onValidateWeights("policy_v1.safetensors", b64).then((r) =>
                    setWeightStatus({ ok: true, text: `ACCEPTED ${r.filename}: header keys [${r.header_keys.join(", ")}]` })
                  );
                }}
              >
                <CheckCircle2 className="h-4 w-4 text-ok" aria-hidden="true" />
                Test Valid .safetensors
              </AffectButton>
              <AffectButton
                onClick={() => {
                  const fakeZip = btoa("PK\x03\x04pickle-payload");
                  void onValidateWeights("rogue_weights.pt", fakeZip)
                    .then(() => setWeightStatus({ ok: false, text: "Unexpectedly accepted" }))
                    .catch((err: Error) => setWeightStatus({ ok: false, text: `BLOCKED: ${err.message}` }));
                }}
              >
                <ShieldCheck className="h-4 w-4 text-bad" aria-hidden="true" />
                Test Forbidden .pt
              </AffectButton>
            </div>
            {weightStatus ? (
              <Notice tone={weightStatus.ok ? "success" : "danger"}>
                <span className="font-mono text-xs">{weightStatus.text}</span>
              </Notice>
            ) : (
              <p className="text-[13px] text-muted">Run either check to see how the gate responds.</p>
            )}
          </div>
        </AffectCard>
      </div>

      <AffectCard title="Persisted Simulation Runs" subtitle={`${simRuns.length} run(s)`} padded={false}>
        {simRuns.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={<Play className="h-8 w-8" aria-hidden="true" />} title="No simulation runs recorded yet." />
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {simRuns.map((s) => (
              <li key={s.run_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-sm">
                <div className="min-w-0">
                  <code className="font-semibold">{s.scenario_id}</code>
                  <span className="text-muted"> on </span>
                  <code>{s.robot_id}</code>
                  <div className="mt-0.5 text-xs text-muted">
                    Final pose <code>{JSON.stringify(s.final_pose)}</code> · {relativeTime(s.created_at)}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="tabular-nums text-xs text-muted">
                    {s.steps_executed} steps ({s.sim_time_s}s sim)
                  </span>
                  <AffectBadge tone={s.passed ? "success" : "danger"}>{s.passed ? "PASSED" : "FAILED"}</AffectBadge>
                </div>
              </li>
            ))}
          </ul>
        )}
      </AffectCard>
    </div>
  );
}

/* ================================================================== */
/* Diagnostics, Agents, Billing, Deployment                            */
/* ================================================================== */

const CAPABILITIES = ["nav.navigate_to_pose@1.0.0"];

export function AgentsDiagnosticsBillingDeploymentPage({
  page,
  orgId,
  editionMeta,
  entitlements,
  diagnostics,
  agents,
  gateways,
  enterpriseStatus,
  workspaces = [],
  sites = [],
  members = [],
  onRegisterAgent,
  onRevokeAgent,
  onInstallLicense,
  onRefresh,
}: {
  page: "diagnostics" | "agents" | "billing" | "deployment";
  orgId: string;
  editionMeta: EditionMeta | null;
  entitlements?: EntitlementSummary | null;
  diagnostics: DiagnosticsSummary | null;
  agents: AgentSummary[];
  gateways: GatewaySummary[];
  enterpriseStatus: {
    edition: string;
    installation_id: string;
    four_eyes_enforced: boolean;
    billing_state: string;
    offline_license: Record<string, unknown> | null;
  } | null;
  workspaces?: WorkspaceSummary[];
  sites?: SiteSummary[];
  members?: OrgMemberSummary[];
  onRegisterAgent: (p: {
    agent_id: string;
    delegated_user_id: string;
    display_name: string;
    role_scope: string;
    allowed_workspace_ids: string[];
    allowed_site_ids: string[];
    allowed_capabilities: string[];
    max_risk_class: RiskClass;
  }) => Promise<void>;
  onRevokeAgent: (agentId: string) => Promise<void>;
  onInstallLicense: (jws: string) => Promise<void>;
  onRefresh: () => Promise<void>;
}) {
  const [agentSheet, setAgentSheet] = useState(false);
  const [agentId, setAgentId] = useState("");
  const [agentName, setAgentName] = useState("");
  const [agentUser, setAgentUser] = useState("");
  const [agentRole, setAgentRole] = useState("operator");
  const [agentWs, setAgentWs] = useState("");
  const [agentSite, setAgentSite] = useState("");
  const [agentRisk, setAgentRisk] = useState<RiskClass>("low_motion");
  const [licJws, setLicJws] = useState("");
  const [showRaw, setShowRaw] = useState(false);

  if (page === "diagnostics") {
    const p = diagnostics?.persistence;
    const checks: { label: string; ok: boolean; detail: string }[] = [
      { label: "Database isolation (RLS)", ok: !!p?.rls_enforced, detail: p?.rls_enforced ? `Runtime role ${p.role} cannot bypass row-level security` : `Mode: ${p?.mode ?? "unknown"} (development)` },
      { label: "Runtime role is not superuser", ok: p?.rolsuper === false, detail: p?.rolsuper === false ? "NOSUPERUSER" : "Not reported" },
      { label: "Audit chain", ok: !!diagnostics?.audit_chain_valid, detail: `${diagnostics?.audit_entries ?? 0} entries` },
      { label: "Telemetry archive", ok: !!diagnostics?.telemetry_archive, detail: diagnostics?.telemetry_archive ?? "—" },
    ];
    return (
      <div className="space-y-6">
        <PageHeader
          title="Diagnostics"
          description="Runtime health of the control plane: database isolation, storage, fleet and audit chain."
          actions={
            <AffectButton size="sm" onClick={() => void onRefresh()}>
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Refresh Diagnostics
            </AffectButton>
          }
        />

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <AffectStatTile label="Persistence" value={p?.mode ?? "loading"} hint={p?.rls_enforced ? `Role: ${p.role} (NOBYPASSRLS)` : "Dev sandbox mode"} icon={<Database className="h-4 w-4" aria-hidden="true" />} />
          <AffectStatTile label="Robots online" value={`${diagnostics?.online_robots ?? 0}/${diagnostics?.robot_count ?? 0}`} hint="Active health check passing" />
          <AffectStatTile label="Edge gateways" value={diagnostics?.gateway_count ?? 0} hint="Outbound mTLS sync" icon={<Server className="h-4 w-4" aria-hidden="true" />} />
          <AffectStatTile label="Audit chain" value={diagnostics?.audit_chain_valid ? "VALID" : "CHECK"} tone={diagnostics?.audit_chain_valid ? "success" : "warning"} hint={`${diagnostics?.audit_entries ?? 0} entries`} />
        </div>

        <AffectCard title="Health checks">
          <ul className="divide-y divide-line">
            {checks.map((c) => (
              <li key={c.label} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                <span className="flex items-center gap-2.5 text-sm">
                  <StatusDot tone={c.ok ? "success" : "warning"} />
                  {c.label}
                </span>
                <span className="text-right text-[13px] text-muted">{c.detail}</span>
              </li>
            ))}
          </ul>
        </AffectCard>

        <AffectCard
          title="Control Plane Runtime Manifest"
          subtitle="Raw diagnostics as returned by the API."
          action={
            <AffectButton size="sm" variant="ghost" aria-expanded={showRaw} onClick={() => setShowRaw((v) => !v)}>
              {showRaw ? "Hide" : "Show"} JSON
            </AffectButton>
          }
        >
          {showRaw ? (
            <CodeBlock label="Diagnostics JSON output">{JSON.stringify(diagnostics, null, 2)}</CodeBlock>
          ) : (
            <p className="text-[13px] text-muted">Edition {diagnostics?.edition ?? "—"} · environment {diagnostics?.environment ?? "—"} · org {diagnostics?.org_id ?? "—"}</p>
          )}
        </AffectCard>
      </div>
    );
  }

  if (page === "agents") {
    const wsOpts = workspaces.length ? workspaces : [{ workspace_id: "ws-sim", display_name: "ws-sim" } as WorkspaceSummary];
    const ws = agentWs || wsOpts[0].workspace_id;
    const siteOpts = sites.filter((s) => s.workspace_id === ws);
    const site = agentSite && siteOpts.some((s) => s.site_id === agentSite) ? agentSite : siteOpts[0]?.site_id ?? sites[0]?.site_id ?? "site-munich-1";
    const delegate = agentUser || members.find((m) => m.role === "owner")?.user_id || members[0]?.user_id || "usr-owner";
    return (
      <div className="space-y-6">
        <PageHeader
          title="AI agents"
          description="Agents reach your fleet through the governed MCP server. Each one acts for a named member, inside the scope and risk level you set, and can be revoked instantly."
          actions={
            <AffectButton variant="primary" onClick={() => setAgentSheet(true)}>
              <KeyRound className="h-4 w-4" aria-hidden="true" />
              New agent
            </AffectButton>
          }
        />

        <Notice tone="accent" icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}>
          Agents can never approve missions or manage the organization, billing or deployment. Risky missions they propose wait for a person.
        </Notice>

        <AffectCard title="Registered Agents" subtitle={`${agents.length} agent(s)`} padded={false}>
          {agents.length === 0 ? (
            <div className="p-5">
              <EmptyState
                icon={<KeyRound className="h-8 w-8" aria-hidden="true" />}
                title="No AI agent principals registered."
                action={<AffectButton size="sm" variant="primary" onClick={() => setAgentSheet(true)}>New agent</AffectButton>}
              />
            </div>
          ) : (
            <ul className="divide-y divide-line">
              {agents.map((a) => (
                <li key={a.agent_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{a.display_name}</span>
                      <code className="text-xs text-muted">{a.agent_id}</code>
                      <AffectBadge tone={a.revoked ? "danger" : "success"} dot>
                        {a.revoked ? "REVOKED" : "ACTIVE"}
                      </AffectBadge>
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5 text-xs">
                      <AffectBadge>for {a.delegated_user_id}</AffectBadge>
                      <AffectBadge>role ≤ {a.role_scope}</AffectBadge>
                      <AffectBadge tone="warning">max risk {a.max_risk_class}</AffectBadge>
                      {a.allowed_workspace_ids.map((w) => (
                        <AffectBadge key={w} tone="sim">{w}</AffectBadge>
                      ))}
                      {a.allowed_capabilities.map((c) => (
                        <AffectBadge key={c}>{c}</AffectBadge>
                      ))}
                    </div>
                  </div>
                  {!a.revoked && (
                    <AffectButton size="sm" variant="danger" onClick={() => void onRevokeAgent(a.agent_id)}>
                      Revoke Agent
                    </AffectButton>
                  )}
                </li>
              ))}
            </ul>
          )}
        </AffectCard>

        <Sheet open={agentSheet} onClose={() => setAgentSheet(false)} title="Register delegated AI agent" description="The agent can never exceed the delegating member’s permissions.">
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void onRegisterAgent({
                agent_id: agentId.trim(),
                delegated_user_id: delegate,
                display_name: agentName.trim(),
                role_scope: agentRole,
                allowed_workspace_ids: [ws],
                allowed_site_ids: [site],
                allowed_capabilities: CAPABILITIES,
                max_risk_class: agentRisk,
              }).then(() => {
                setAgentId("");
                setAgentName("");
                setAgentSheet(false);
              });
            }}
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Agent ID">
                <input aria-label="Agent ID" placeholder="agent-nav-1" value={agentId} onChange={(e) => setAgentId(e.target.value)} required className={inputClass} />
              </Field>
              <Field label="Display name">
                <input aria-label="Agent Display Name" placeholder="Nav2 Planner" value={agentName} onChange={(e) => setAgentName(e.target.value)} required className={inputClass} />
              </Field>
            </div>
            <Field label="Acts on behalf of">
              <Select aria-label="Agent delegating member" value={delegate} onValueChange={(v) => setAgentUser(v)}>
                {(members.length ? members : [{ user_id: "usr-owner", email: "owner" } as OrgMemberSummary]).map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.email} ({m.user_id})
                  </option>
                ))}
              </Select>
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Role ceiling">
                <Select aria-label="Agent role scope" value={agentRole} onValueChange={(v) => setAgentRole(v)}>
                  {["viewer", "operator"].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Maximum risk class">
                <Select aria-label="Agent maximum risk" value={agentRisk} onValueChange={(v) => setAgentRisk(v as RiskClass)}>
                  {["read", "low_motion", "high_risk_actuation"].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Workspace">
                <Select aria-label="Agent workspace" value={ws} onValueChange={(v) => setAgentWs(v)}>
                  {wsOpts.map((w) => (
                    <option key={w.workspace_id} value={w.workspace_id}>{w.display_name || w.workspace_id}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Site">
                <Select aria-label="Agent site" value={site} onValueChange={(v) => setAgentSite(v)}>
                  {(siteOpts.length ? siteOpts : sites).map((s) => (
                    <option key={s.site_id} value={s.site_id}>{s.name}</option>
                  ))}
                </Select>
              </Field>
            </div>
            <p className="text-xs text-muted">Capabilities: {CAPABILITIES.join(", ")}</p>
            <AffectButton type="submit" variant="primary">
              Register Agent
            </AffectButton>
          </form>
        </Sheet>
      </div>
    );
  }

  if (page === "billing") {
    const ent = editionMeta?.edition === "enterprise";
    const hosted = editionMeta?.deployment_mode === "sensifai_hosted";
    return (
      <div className="space-y-6">
        <PageHeader
          title="Edition & billing"
          description={
            hosted
              ? "Your Sensifai subscription, usage against limits, and what it unlocks. Safety actions are never limited by any of these."
              : "Your edition, usage against limits, and licensing. Safety actions are never limited by any of these."
          }
        />

        {hosted && entitlements?.subscription && (
          <SubscriptionCard orgId={orgId} info={entitlements.subscription} canManage onChanged={onRefresh} />
        )}

        <AffectCard title="Active Control Plane Edition" subtitle={`Contracts v${editionMeta?.contract_version ?? "1.0.0"}`}>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <AffectStatTile label="Edition" value={(editionMeta?.edition ?? "community").toUpperCase()} hint={hosted ? "Hosted by Sensifai" : editionMeta?.environment ?? "runtime"} />
            <AffectStatTile label="Billing Hook" value={hosted ? "MARKETPLACE" : editionMeta?.billing_enabled ? "ENABLED" : "COMMUNITY"} hint="Safety ops never throttled" />
            <AffectStatTile
              label={hosted ? "Sign-in" : "Offline Licensing"}
              value={hosted ? "SENSIFAI" : editionMeta?.offline_license_enabled ? "ED25519" : "OPEN-CORE"}
              hint={hosted ? "auth.sensifai.com" : `Install: ${editionMeta?.installation_id ?? "local"}`}
            />
            <AffectStatTile label="Billing State" value={enterpriseStatus?.billing_state ?? "N/A"} hint="Grace / active / suspended" />
          </div>
        </AffectCard>

        {entitlements && (
          <AffectCard title="Live Organization Quotas, Entitlements & Safety Exemption" subtitle="Safety actions (E-Stop, Cancel, Reconcile, Probe, Audit Read) are never throttled">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Meter label="Workspaces Quota" used={entitlements.quotas.workspaces.used} limit={entitlements.quotas.workspaces.limit} hint={entitlements.edition === "community" ? "Community soft limit" : "Enterprise"} />
              <Meter label="Robots Quota" used={entitlements.quotas.robots.used} limit={entitlements.quotas.robots.limit} hint="Physical and simulated" />
              <Meter label="Users Quota" used={entitlements.quotas.users.used} limit={entitlements.quotas.users.limit} hint="Active members" />
              <AffectStatTile label="Audit Retention" value={`${entitlements.quotas.retention_days} days`} hint="SHA-256 hash chain" />
            </div>
            <div className="mt-5 grid gap-5 lg:grid-cols-2">
              <div>
                <div className="mb-2 text-[13px] font-semibold">Features</div>
                <div className="flex flex-wrap gap-2">
                  <AffectBadge tone={entitlements.features.four_eyes_approval ? "success" : "neutral"}>
                    4-Eyes: {entitlements.features.four_eyes_approval ? "ENFORCED" : "COMMUNITY"}
                  </AffectBadge>
                  <AffectBadge tone={entitlements.features.scim_2_0 ? "success" : "neutral"}>SCIM 2.0: {entitlements.features.scim_2_0 ? "ENABLED" : "ENTERPRISE"}</AffectBadge>
                  <AffectBadge tone={entitlements.features.ed25519_offline_license ? "success" : "neutral"}>
                    Offline .lic.jws: {entitlements.features.ed25519_offline_license ? "ENABLED" : "ENTERPRISE"}
                  </AffectBadge>
                  <AffectBadge tone={entitlements.features.gatekeeper_billing ? "success" : "neutral"}>
                    Gatekeeper: {entitlements.features.gatekeeper_billing ? "ENABLED" : "ENTERPRISE"}
                  </AffectBadge>
                </div>
              </div>
              <div>
                <div className="mb-2 text-[13px] font-semibold">Safety-exempt actions</div>
                <div className="flex flex-wrap gap-1.5">
                  {entitlements.safety_exempt_actions.map((act) => (
                    <AffectBadge key={act} tone="success">
                      {act}
                    </AffectBadge>
                  ))}
                </div>
              </div>
            </div>
          </AffectCard>
        )}

        {ent && hosted ? null : ent ? (
          <AffectCard title="Offline Ed25519 License Bundle (.lic.jws)" subtitle="No internet access needed — for air-gapped installations.">
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                void onInstallLicense(licJws.trim()).then(() => setLicJws(""));
              }}
            >
              <Field label="Signed .lic.jws token">
                <textarea aria-label="Offline License JWS" rows={4} value={licJws} onChange={(e) => setLicJws(e.target.value)} required className={textareaClass} />
              </Field>
              <AffectButton type="submit" variant="primary">
                Verify &amp; Install License
              </AffectButton>
            </form>
            {enterpriseStatus?.offline_license && (
              <div className="mt-4">
                <CodeBlock label="Active offline license claims">{JSON.stringify(enterpriseStatus.offline_license, null, 2)}</CodeBlock>
              </div>
            )}
          </AffectCard>
        ) : (
          <AffectCard title="Community Edition Quotas & Capabilities">
            <p className="text-sm text-muted">
              Community runs standalone under Apache-2.0 with PostgreSQL row-level security, ROS 2 and ROS 1 adapters, MCAP telemetry, E-stop
              exemption and the MCP gateway. Enterprise adds mandatory 4-eyes approval, SCIM 2.0, offline Ed25519 licences and Marketplace billing.
            </p>
          </AffectCard>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Edge gateways"
        description="One gateway per site. Gateways only dial out over TLS 1.3 mTLS — no inbound firewall ports — and keep a crash-safe local queue."
        actions={
          <AffectButton size="sm" onClick={() => void onRefresh()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh Gateways
          </AffectButton>
        }
      />

      <AffectCard title="Connected Edge Gateways" subtitle={`${gateways.length} gateway(s)`} padded={false}>
        {gateways.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={<Server className="h-8 w-8" aria-hidden="true" />} title="No Edge Gateways have synced yet">
              Start <code>robotops-edge</code> against <code>/api/v1/edge/sync</code> to register one automatically.
            </EmptyState>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {gateways.map((g) => (
              <li key={g.gateway_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusDot tone={g.status === "online" ? "success" : "warning"} live={g.status === "online"} />
                    <code className="text-sm font-semibold">{g.gateway_id}</code>
                    <AffectBadge tone={g.status === "online" ? "success" : "warning"}>{g.status}</AffectBadge>
                    <span className="text-[13px] text-muted">Site {g.site_id}</span>
                  </div>
                  <div className="mt-1 truncate font-mono text-[11px] text-faint">{g.spiffe_uri}</div>
                </div>
                <div className="text-right text-xs text-muted">
                  <div>Last sync {relativeTime(g.last_sync_at)}</div>
                  <div className="tabular-nums">Events synced: {g.last_events_count}</div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </AffectCard>

      <AffectCard title="Self-hosting">
        <ul className="grid gap-3 text-sm sm:grid-cols-3">
          <li className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3.5">
            <div className="font-semibold">Docker Compose</div>
            <div className="mt-1 text-[13px] text-muted">Community and Enterprise stacks in <code>deploy/</code>.</div>
          </li>
          <li className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3.5">
            <div className="font-semibold">Helm chart</div>
            <div className="mt-1 text-[13px] text-muted">Enterprise, for Kubernetes and air-gapped clusters.</div>
          </li>
          <li className="rounded-[var(--aui-radius-sm)] border border-line bg-bg p-3.5">
            <div className="font-semibold">Backup & restore</div>
            <div className="mt-1 text-[13px] text-muted"><code>deploy/scripts/backup-stack.sh</code> and <code>restore-stack.sh</code>.</div>
          </li>
        </ul>
      </AffectCard>
    </div>
  );
}
