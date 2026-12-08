import { useState } from "react";
import {
  AffectBadge,
  AffectButton,
  AffectCard,
  AffectStatTile,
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
} from "../lib/api";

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
  onAddMember: (p: { user_id: string; email: string; role: string }) => Promise<void>;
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

  if (mode === "team") {
    return (
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-bold">Organization &amp; Team IAM ({orgId})</h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Last-Owner 409 protection active at both domain and PostgreSQL trigger layers
          </p>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <AffectCard title="Invite Organization Member" subtitle="Persisted in PostgreSQL">
            <form
              className="flex flex-wrap items-end gap-2.5"
              onSubmit={(e) => {
                e.preventDefault();
                void onAddMember({
                  user_id: newUserId.trim(),
                  email: newUserEmail.trim(),
                  role: newUserRole,
                }).then(() => {
                  setNewUserId("");
                  setNewUserEmail("");
                });
              }}
            >
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">User ID</span>
                <input
                  aria-label="Member User ID"
                  placeholder="usr-eva"
                  value={newUserId}
                  onChange={(e) => setNewUserId(e.target.value)}
                  required
                  className="w-32 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Email</span>
                <input
                  aria-label="Member Email"
                  type="email"
                  placeholder="eva@alpha.local"
                  value={newUserEmail}
                  onChange={(e) => setNewUserEmail(e.target.value)}
                  required
                  className="w-44 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Role</span>
                <select
                  aria-label="Member Role"
                  value={newUserRole}
                  onChange={(e) => setNewUserRole(e.target.value)}
                  className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1.5 text-sm"
                >
                  <option value="operator">operator</option>
                  <option value="reviewer">reviewer</option>
                  <option value="admin">admin</option>
                  <option value="auditor">auditor</option>
                  <option value="viewer">viewer</option>
                  <option value="owner">owner</option>
                </select>
              </label>
              <AffectButton type="submit" size="sm" variant="primary">
                Add Member
              </AffectButton>
            </form>
          </AffectCard>

          <AffectCard title="Create Robotics Team" subtitle="Scoped team grouping">
            <form
              className="flex flex-wrap items-end gap-2.5"
              onSubmit={(e) => {
                e.preventDefault();
                void onCreateTeam({
                  team_id: teamId.trim(),
                  name: teamName.trim(),
                  description: teamDesc.trim(),
                }).then(() => {
                  setTeamId("");
                  setTeamName("");
                  setTeamDesc("");
                });
              }}
            >
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Team ID</span>
                <input
                  aria-label="Team ID"
                  placeholder="team-nav"
                  value={teamId}
                  onChange={(e) => setTeamId(e.target.value)}
                  required
                  className="w-32 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Name</span>
                <input
                  aria-label="Team Name"
                  placeholder="Nav2 Integration"
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value)}
                  required
                  className="w-40 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Description</span>
                <input
                  aria-label="Team Description"
                  placeholder="ROS 2 motion operators"
                  value={teamDesc}
                  onChange={(e) => setTeamDesc(e.target.value)}
                  className="w-40 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
                />
              </label>
              <AffectButton type="submit" size="sm" variant="primary">
                Create Team
              </AffectButton>
            </form>
          </AffectCard>
        </div>

        <AffectCard title="Organization Members" subtitle={`${members.length} active member(s)`}>
          <div className="space-y-2.5">
            {members.map((m) => (
              <div
                key={m.user_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <strong className="text-sm">{m.email}</strong>
                    <AffectBadge tone={m.role === "owner" ? "accent" : "neutral"}>
                      {m.role}
                    </AffectBadge>
                  </div>
                  <div className="text-xs text-[var(--aui-ink-muted)]">
                    User ID: <code>{m.user_id}</code>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    aria-label={`Change role for ${m.email}`}
                    value={m.role}
                    onChange={(e) => void onChangeMemberRole(m.user_id, e.target.value)}
                    className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
                  >
                    <option value="owner">owner</option>
                    <option value="admin">admin</option>
                    <option value="reviewer">reviewer</option>
                    <option value="operator">operator</option>
                    <option value="auditor">auditor</option>
                    <option value="viewer">viewer</option>
                  </select>
                  <AffectButton
                    size="sm"
                    variant="danger"
                    aria-label={`Remove member ${m.email}`}
                    onClick={() => void onRemoveMember(m.user_id)}
                  >
                    Remove
                  </AffectButton>
                </div>
              </div>
            ))}
          </div>
        </AffectCard>

        <AffectCard title="Teams" subtitle={`${teams.length} team(s)`}>
          {onAddTeamMember && teams.length > 0 && members.length > 0 && (
            <form
              className="mb-3 flex flex-wrap items-end gap-2 border-b border-[var(--aui-border)] pb-3 text-xs"
              onSubmit={(e) => {
                e.preventDefault();
                const tid = assignTeamId || teams[0].team_id;
                const uid = assignUserId || members[0].user_id;
                void onAddTeamMember(tid, uid).then(() =>
                  setTeamAssignMsg(`Assigned ${uid} to team ${tid}`)
                );
              }}
            >
              <label className="block font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Team</span>
                <select
                  aria-label="Assign Team"
                  value={assignTeamId || teams[0].team_id}
                  onChange={(e) => setAssignTeamId(e.target.value)}
                  className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
                >
                  {teams.map((t) => (
                    <option key={t.team_id} value={t.team_id}>
                      {t.team_id}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Member</span>
                <select
                  aria-label="Assign Team Member"
                  value={assignUserId || members[0].user_id}
                  onChange={(e) => setAssignUserId(e.target.value)}
                  className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1 text-xs"
                >
                  {members.map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.user_id}
                    </option>
                  ))}
                </select>
              </label>
              <AffectButton type="submit" size="sm" variant="secondary">
                Assign to Team
              </AffectButton>
              {teamAssignMsg && (
                <span role="status" className="text-[var(--aui-success)]">
                  {teamAssignMsg}
                </span>
              )}
            </form>
          )}
          {teams.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">No teams registered yet.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {teams.map((t) => (
                <div
                  key={t.team_id}
                  className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
                >
                  <strong className="text-sm">{t.name}</strong>
                  <p className="text-xs text-[var(--aui-ink-muted)]">{t.description || t.team_id}</p>
                </div>
              ))}
            </div>
          )}
        </AffectCard>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Tamper-Evident Audit Hash Chain</h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Every actuation decision is chained per-org via SHA-256 over immutable log entries
          </p>
        </div>
        <AffectButton variant="primary" onClick={() => void onVerifyAudit()}>
          Verify SHA-256 Hash Chain
        </AffectButton>
      </div>

      {auditValid && (
        <AffectCard title="Verification Result">
          <div className="flex items-center gap-3">
            <AffectBadge tone={auditValid.chain_valid ? "success" : "danger"}>
              {auditValid.chain_valid ? "Cryptographic Hash Chain Valid" : "TAMPER DETECTED"}
            </AffectBadge>
            <span className="tabular-nums text-sm text-[var(--aui-ink-muted)]">
              Verified {auditValid.count} sequential decision entry(s)
            </span>
          </div>
        </AffectCard>
      )}

      <AffectCard title="Recent Policy Decision Logs" subtitle={`${auditEntries.length} recorded`}>
        <div className="space-y-2">
          {auditEntries.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Dispatch a mission to record policy decisions into the SHA-256 audit chain.
            </p>
          ) : (
            auditEntries.map((a) => (
              <div
                key={a.decision_id}
                className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AffectBadge tone={a.decision === "ALLOW" ? "success" : "danger"}>
                      {a.decision}
                    </AffectBadge>
                    <code>{a.action.capability}</code> on <code>{a.robot_id}</code>
                  </div>
                  <span className="text-[var(--aui-ink-muted)]">{a.occurred_at}</span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-[var(--aui-ink-muted)]">
                  hash: {a.entry_sha256.slice(0, 20)}… prev: {a.prev_audit_sha256.slice(0, 12)}…
                </div>
              </div>
            ))
          )}
        </div>
      </AffectCard>
    </div>
  );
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
  onRecordTelemetry: (p: {
    workspace_id: string;
    site_id: string;
    robot_id: string;
    topic: string;
    records: Record<string, unknown>[];
  }) => Promise<void>;
  onReadTelemetryMessages: (artifactId: string) => Promise<{
    artifact: TelemetryArtifactSummary;
    messages: Record<string, unknown>[];
  }>;
  onRunSim: (p: {
    scenario_id: string;
    robot_id: string;
    workspace_id: string;
    site_id: string;
    target_x_m: number;
    target_y_m: number;
    linear_speed_mps: number;
  }) => Promise<void>;
  onValidateWeights: (filename: string, contentBase64: string) => Promise<{
    valid: boolean;
    filename: string;
    header_keys: string[];
  }>;
  mode: "telemetry" | "sim";
}) {
  const [selectedArt, setSelectedArt] = useState<{
    artifact: TelemetryArtifactSummary;
    messages: Record<string, unknown>[];
  } | null>(null);
  const [scenarioId, setScenarioId] = useState("sim-nav-check");
  const [simRobotId, setSimRobotId] = useState(robots[0]?.robot_id ?? "rob-lyrical-01");
  const [targetX, setTargetX] = useState("2.4");
  const [targetY, setTargetY] = useState("1.0");
  const [weightStatus, setWeightStatus] = useState<string | null>(null);

  if (mode === "telemetry") {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold">MCAP Telemetry &amp; Org-Isolated Archive</h1>
            <p className="text-xs text-[var(--aui-ink-muted)]">
              Real binary MCAP flight recordings stored under org-isolated S3 / POSIX keys
            </p>
          </div>
          <AffectButton
            size="sm"
            variant="primary"
            onClick={() => {
              const targetBot = robots[0]?.robot_id ?? "rob-lyrical-01";
              const targetSite = sites[0]?.site_id ?? "site-munich-1";
              void onRecordTelemetry({
                workspace_id: activeWorkspaceId,
                site_id: targetSite,
                robot_id: targetBot,
                topic: "/odom",
                records: [
                  { seq: 1, pose: [0.1, 0.0, 0.0], linear_mps: 0.4 },
                  { seq: 2, pose: [0.5, 0.1, 0.02], linear_mps: 0.4 },
                ],
              });
            }}
          >
            Record Sample MCAP Trace
          </AffectButton>
        </div>

        {selectedArt && (
          <AffectCard
            title={`Decoded MCAP Messages (${selectedArt.artifact.artifact_id})`}
            subtitle={`Topic: ${selectedArt.artifact.topic} • SHA-256: ${selectedArt.artifact.sha256.slice(0, 16)}…`}
            action={
              <AffectButton size="sm" onClick={() => setSelectedArt(null)}>
                Close Reader
              </AffectButton>
            }
          >
            <pre
              tabIndex={0}
              aria-label={`Decoded MCAP messages for ${selectedArt.artifact.artifact_id}`}
              className="max-h-56 overflow-auto rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-2 font-mono text-[11px]"
            >
              {JSON.stringify(selectedArt.messages, null, 2)}
            </pre>
          </AffectCard>
        )}

        <AffectCard
          title="Archived MCAP Recordings"
          subtitle={`${telemetryArtifacts.length} persisted artifact(s)`}
        >
          {telemetryArtifacts.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">
              No MCAP telemetry recordings yet. Dispatch a mission or click Record Sample MCAP Trace.
            </p>
          ) : (
            <div className="space-y-2">
              {[...telemetryArtifacts]
                .sort((a, b) => b.created_at.localeCompare(a.created_at))
                .map((t) => (
                <div
                  key={t.artifact_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <strong>
                        <code>{t.artifact_id}</code>
                      </strong>
                      <AffectBadge tone="accent">{t.topic}</AffectBadge>
                      <span>Robot: {t.robot_id}</span>
                      {t.mission_id && <span>Mission: {t.mission_id}</span>}
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-[var(--aui-ink-muted)]">
                      {t.message_count} frames • {t.size_bytes} bytes • SHA-256:{" "}
                      {t.sha256.slice(0, 16)}… • {t.storage_uri}
                    </div>
                  </div>
                  <AffectButton
                    size="sm"
                    onClick={() => {
                      void onReadTelemetryMessages(t.artifact_id).then(setSelectedArt);
                    }}
                  >
                    Read MCAP Frames
                  </AffectButton>
                </div>
              ))}
            </div>
          )}
        </AffectCard>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Deterministic Simulation &amp; .safetensors Weight Gate</h1>
        <p className="text-xs text-[var(--aui-ink-muted)]">
          Run deterministic kinematics trajectories producing archived MCAP traces and validate
          model weight binaries (pickle/.pt blocked)
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <AffectCard title="Run Kinematics Simulation Scenario">
          <form
            className="flex flex-wrap items-end gap-2.5"
            onSubmit={(e) => {
              e.preventDefault();
              void onRunSim({
                scenario_id: `${scenarioId.trim()}-${Date.now().toString().slice(-4)}`,
                robot_id: simRobotId || (robots[0]?.robot_id ?? "rob-lyrical-01"),
                workspace_id: activeWorkspaceId,
                site_id: sites[0]?.site_id ?? "site-munich-1",
                target_x_m: Number(targetX) || 2.0,
                target_y_m: Number(targetY) || 1.0,
                linear_speed_mps: 0.8,
              });
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Scenario Prefix</span>
              <input
                aria-label="Scenario Prefix"
                value={scenarioId}
                onChange={(e) => setScenarioId(e.target.value)}
                required
                className="w-36 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Robot</span>
              <select
                aria-label="Sim Target Robot"
                value={simRobotId}
                onChange={(e) => setSimRobotId(e.target.value)}
                className="rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1.5 text-sm"
              >
                {robots.map((r) => (
                  <option key={r.robot_id} value={r.robot_id}>
                    {r.robot_id}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Target X (m)</span>
              <input
                aria-label="Target X"
                type="number"
                step="0.5"
                value={targetX}
                onChange={(e) => setTargetX(e.target.value)}
                className="w-24 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Target Y (m)</span>
              <input
                aria-label="Target Y"
                type="number"
                step="0.5"
                value={targetY}
                onChange={(e) => setTargetY(e.target.value)}
                className="w-24 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2 py-1.5 text-sm"
              />
            </label>
            <AffectButton type="submit" size="sm" variant="primary">
              Run Sim Scenario
            </AffectButton>
          </form>
        </AffectCard>

        <AffectCard title="Safetensors Security Gate Check">
          <div className="space-y-2 text-xs">
            <p className="text-[var(--aui-ink-muted)]">
              Uploads undergo strict binary header inspection; ZIP/PyTorch <code>.pt</code> and
              Python pickle opcodes are rejected fail-closed.
            </p>
            <div className="flex flex-wrap gap-2">
              <AffectButton
                size="sm"
                variant="primary"
                onClick={() => {
                  const hdr = JSON.stringify({
                    __metadata__: { format: "pt" },
                    weight: { dtype: "F32", shape: [1], data_offsets: [0, 4] },
                  });
                  const hBytes = new TextEncoder().encode(hdr);
                  const buf = new Uint8Array(8 + hBytes.length + 4);
                  new DataView(buf.buffer).setBigUint64(0, BigInt(hBytes.length), true);
                  buf.set(hBytes, 8);
                  const b64 = btoa(String.fromCharCode(...buf));
                  void onValidateWeights("policy_v1.safetensors", b64).then((r) =>
                    setWeightStatus(`ACCEPTED ${r.filename}: header keys [${r.header_keys.join(", ")}]`)
                  );
                }}
              >
                Test Valid .safetensors
              </AffectButton>
              <AffectButton
                size="sm"
                variant="danger"
                onClick={() => {
                  const fakeZip = btoa("PK\x03\x04pickle-payload");
                  void onValidateWeights("rogue_weights.pt", fakeZip)
                    .then(() => setWeightStatus("Unexpectedly accepted"))
                    .catch((err: Error) => setWeightStatus(`BLOCKED: ${err.message}`));
                }}
              >
                Test Forbidden .pt
              </AffectButton>
            </div>
            {weightStatus && (
              <div className="rounded-[6px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-2 font-mono">
                {weightStatus}
              </div>
            )}
          </div>
        </AffectCard>
      </div>

      <AffectCard title="Persisted Simulation Runs" subtitle={`${simRuns.length} run(s)`}>
        <div className="space-y-2 text-xs">
          {simRuns.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">No simulation runs recorded yet.</p>
          ) : (
            simRuns.map((s) => (
              <div
                key={s.run_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
              >
                <div>
                  <strong>
                    <code>{s.scenario_id}</code>
                  </strong>{" "}
                  on <code>{s.robot_id}</code> • Pose:{" "}
                  <code>{JSON.stringify(s.final_pose)}</code>
                </div>
                <div className="flex items-center gap-2">
                  <AffectBadge tone={s.passed ? "success" : "danger"}>
                    {s.passed ? "PASSED" : "FAILED"}
                  </AffectBadge>
                  <span className="tabular-nums text-[var(--aui-ink-muted)]">
                    {s.steps_executed} steps ({s.sim_time_s}s sim)
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </AffectCard>
    </div>
  );
}

export function AgentsDiagnosticsBillingDeploymentPage({
  page,
  editionMeta,
  entitlements,
  diagnostics,
  agents,
  gateways,
  enterpriseStatus,
  onRegisterAgent,
  onRevokeAgent,
  onInstallLicense,
  onRefresh,
}: {
  page: "diagnostics" | "agents" | "billing" | "deployment";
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
  const [agentId, setAgentId] = useState("");
  const [agentName, setAgentName] = useState("");
  const [licJws, setLicJws] = useState("");

  if (page === "diagnostics") {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold">Runtime &amp; ROS Diagnostics</h1>
            <p className="text-xs text-[var(--aui-ink-muted)]">
              Live database RLS enforcement, storage backend &amp; fleet health snapshot
            </p>
          </div>
          <AffectButton size="sm" onClick={() => void onRefresh()}>
            Refresh Diagnostics
          </AffectButton>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <AffectStatTile
            label="Persistence"
            value={diagnostics?.persistence.mode ?? "loading"}
            hint={
              diagnostics?.persistence.rls_enforced
                ? `Role: ${diagnostics.persistence.role} (NOBYPASSRLS)`
                : "Dev sandbox mode"
            }
          />
          <AffectStatTile
            label="Robots Online"
            value={`${diagnostics?.online_robots ?? 0}/${diagnostics?.robot_count ?? 0}`}
            hint="Active ping passing"
          />
          <AffectStatTile
            label="Edge Gateways"
            value={diagnostics?.gateway_count ?? 0}
            hint="Outbound SPIFFE sync"
          />
          <AffectStatTile
            label="Audit Chain"
            value={diagnostics?.audit_chain_valid ? "VALID" : "CHECK"}
            hint={`${diagnostics?.audit_entries ?? 0} entries`}
          />
        </div>

        <AffectCard title="Control Plane Runtime Manifest">
          <pre
            tabIndex={0}
            aria-label="Diagnostics JSON output"
            className="overflow-auto rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3 font-mono text-xs"
          >
            {JSON.stringify(diagnostics, null, 2)}
          </pre>
        </AffectCard>
      </div>
    );
  }

  if (page === "agents") {
    return (
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-bold">MCP 2026-07-28 AI Agent Principals</h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Every autonomous planner runs under delegated user authority, capability bounds &amp;
            instant revocation
          </p>
        </div>

        <AffectCard title="Register Delegated AI Agent">
          <form
            className="flex flex-wrap items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void onRegisterAgent({
                agent_id: agentId.trim(),
                delegated_user_id: "usr-owner",
                display_name: agentName.trim(),
                role_scope: "operator",
                allowed_workspace_ids: ["ws-sim"],
                allowed_site_ids: ["site-munich-1"],
                allowed_capabilities: ["nav.navigate_to_pose@1.0.0"],
                max_risk_class: "low_motion",
              }).then(() => {
                setAgentId("");
                setAgentName("");
              });
            }}
          >
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Agent ID</span>
              <input
                aria-label="Agent ID"
                placeholder="agent-nav-1"
                value={agentId}
                onChange={(e) => setAgentId(e.target.value)}
                required
                className="w-40 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <label className="block text-xs font-medium">
              <span className="mb-1 block text-[var(--aui-ink-muted)]">Display Name</span>
              <input
                aria-label="Agent Display Name"
                placeholder="Nav2 Planner"
                value={agentName}
                onChange={(e) => setAgentName(e.target.value)}
                required
                className="w-48 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] px-2.5 py-1.5 text-sm"
              />
            </label>
            <AffectButton type="submit" size="sm" variant="primary">
              Register Agent
            </AffectButton>
          </form>
        </AffectCard>

        <AffectCard title="Registered Agents" subtitle={`${agents.length} agent(s)`}>
          {agents.length === 0 ? (
            <p className="text-sm text-[var(--aui-ink-muted)]">No AI agent principals registered.</p>
          ) : (
            <div className="space-y-2.5">
              {agents.map((a) => (
                <div
                  key={a.agent_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <strong>{a.display_name}</strong>
                      <code>{a.agent_id}</code>
                      <AffectBadge tone={a.revoked ? "danger" : "success"}>
                        {a.revoked ? "REVOKED" : "ACTIVE"}
                      </AffectBadge>
                    </div>
                    <div className="mt-1 text-[var(--aui-ink-muted)]">
                      Delegated by: {a.delegated_user_id} • Role: {a.role_scope} • Max Risk:{" "}
                      {a.max_risk_class}
                    </div>
                  </div>
                  {!a.revoked && (
                    <AffectButton
                      size="sm"
                      variant="danger"
                      onClick={() => void onRevokeAgent(a.agent_id)}
                    >
                      Revoke Agent
                    </AffectButton>
                  )}
                </div>
              ))}
            </div>
          )}
        </AffectCard>
      </div>
    );
  }

  if (page === "billing") {
    return (
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-bold">Edition &amp; Commercial Governance</h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Apache-2.0 Community Core vs Proprietary Enterprise Edition boundaries
          </p>
        </div>

        <AffectCard
          title="Active Control Plane Edition"
          subtitle={`Contracts v${editionMeta?.contract_version ?? "1.0.0"}`}
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <AffectStatTile
              label="Edition"
              value={(editionMeta?.edition ?? "community").toUpperCase()}
              hint={editionMeta?.environment ?? "runtime"}
            />
            <AffectStatTile
              label="Billing Hook"
              value={editionMeta?.billing_enabled ? "ENABLED" : "COMMUNITY"}
              hint="Safety ops never throttled"
            />
            <AffectStatTile
              label="Offline Licensing"
              value={editionMeta?.offline_license_enabled ? "ED25519" : "OPEN-CORE"}
              hint={`Install: ${editionMeta?.installation_id ?? "local"}`}
            />
            <AffectStatTile
              label="Billing State"
              value={enterpriseStatus?.billing_state ?? "N/A"}
              hint="Grace / active / suspended"
            />
          </div>
        </AffectCard>

        {entitlements && (
          <AffectCard
            title="Live Organization Quotas, Entitlements & Safety Exemption"
            subtitle="Safety actions (E-Stop, Cancel, Reconcile, Probe, Audit Read) are never throttled"
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <AffectStatTile
                label="Workspaces Quota"
                value={`${entitlements.quotas.workspaces.used} / ${entitlements.quotas.workspaces.limit ?? "∞"}`}
                hint={entitlements.edition === "community" ? "Community soft limit" : "Enterprise"}
              />
              <AffectStatTile
                label="Robots Quota"
                value={`${entitlements.quotas.robots.used} / ${entitlements.quotas.robots.limit ?? "∞"}`}
                hint="Envelope-bounded physical/sim"
              />
              <AffectStatTile
                label="Users Quota"
                value={`${entitlements.quotas.users.used} / ${entitlements.quotas.users.limit ?? "∞"}`}
                hint="Active tenant members"
              />
              <AffectStatTile
                label="Audit Retention"
                value={`${entitlements.quotas.retention_days} days`}
                hint="SHA-256 hash chain"
              />
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
              <span className="font-medium text-[var(--aui-ink-muted)]">Features:</span>
              <AffectBadge tone={entitlements.features.four_eyes_approval ? "success" : "neutral"}>
                4-Eyes: {entitlements.features.four_eyes_approval ? "ENFORCED" : "COMMUNITY"}
              </AffectBadge>
              <AffectBadge tone={entitlements.features.scim_2_0 ? "success" : "neutral"}>
                SCIM 2.0: {entitlements.features.scim_2_0 ? "ENABLED" : "ENTERPRISE"}
              </AffectBadge>
              <AffectBadge tone={entitlements.features.ed25519_offline_license ? "success" : "neutral"}>
                Offline .lic.jws: {entitlements.features.ed25519_offline_license ? "ENABLED" : "ENTERPRISE"}
              </AffectBadge>
              <AffectBadge tone={entitlements.features.gatekeeper_billing ? "success" : "neutral"}>
                Gatekeeper: {entitlements.features.gatekeeper_billing ? "ENABLED" : "ENTERPRISE"}
              </AffectBadge>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
              <span className="font-medium text-[var(--aui-ink-muted)]">Safety-Exempt:</span>
              {entitlements.safety_exempt_actions.map((act) => (
                <AffectBadge key={act} tone="success">
                  {act}
                </AffectBadge>
              ))}
            </div>
          </AffectCard>
        )}

        {editionMeta?.edition === "enterprise" ? (
          <AffectCard
            title="Offline Ed25519 License Bundle (.lic.jws)"
            subtitle="Zero internet egress required for air-gapped factory installations"
          >
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                void onInstallLicense(licJws.trim()).then(() => setLicJws(""));
              }}
            >
              <label className="block text-xs font-medium">
                <span className="mb-1 block text-[var(--aui-ink-muted)]">Signed .lic.jws Token</span>
                <textarea
                  aria-label="Offline License JWS"
                  rows={3}
                  value={licJws}
                  onChange={(e) => setLicJws(e.target.value)}
                  required
                  className="w-full rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface)] p-2 font-mono text-xs"
                />
              </label>
              <AffectButton type="submit" size="sm" variant="primary">
                Verify &amp; Install License
              </AffectButton>
            </form>
            {enterpriseStatus?.offline_license && (
              <pre
                tabIndex={0}
                aria-label="Active offline license claims"
                className="mt-3 overflow-auto rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-2 font-mono text-[11px]"
              >
                {JSON.stringify(enterpriseStatus.offline_license, null, 2)}
              </pre>
            )}
          </AffectCard>
        ) : (
          <AffectCard title="Community Edition Quotas & Capabilities">
            <p className="text-sm text-[var(--aui-ink-muted)]">
              Community Edition runs completely standalone under Apache-2.0 with PostgreSQL 17 RLS,
              ROS 2 &amp; ROS 1 adapters, MCAP telemetry, E-Stop safety exemption, and MCP gateway
              enabled. Enterprise features (4-eyes, SCIM 2.0, Ed25519 offline licenses, Gatekeeper
              billing) are enforced only in Enterprise builds.
            </p>
          </AffectCard>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Zone 2 Outbound-Only Edge Gateways</h1>
          <p className="text-xs text-[var(--aui-ink-muted)]">
            Zero inbound factory firewall ports • SQLite WAL recovery • TLS 1.3 SPIFFE SAN mTLS
          </p>
        </div>
        <AffectButton size="sm" onClick={() => void onRefresh()}>
          Refresh Gateways
        </AffectButton>
      </div>

      <AffectCard title="Connected Edge Gateways" subtitle={`${gateways.length} gateway(s)`}>
        {gateways.length === 0 ? (
          <p className="text-sm text-[var(--aui-ink-muted)]">
            No Edge Gateways have synced to this organization yet. Start <code>robotops-edge</code>{" "}
            against <code>/api/v1/edge/sync</code> to register one automatically.
          </p>
        ) : (
          <div className="space-y-2.5 text-xs">
            {gateways.map((g) => (
              <div
                key={g.gateway_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--aui-border)] bg-[var(--aui-surface-subtle)] p-3"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <strong className="text-sm">
                      <code>{g.gateway_id}</code>
                    </strong>
                    <AffectBadge tone={g.status === "online" ? "success" : "warning"}>
                      {g.status}
                    </AffectBadge>
                    <span>Site: {g.site_id}</span>
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-[var(--aui-ink-muted)]">
                    SPIFFE: {g.spiffe_uri} • Last Sync: {g.last_sync_at ?? "Never"}
                  </div>
                </div>
                <span className="tabular-nums text-[var(--aui-ink-muted)]">
                  Events synced: {g.last_events_count}
                </span>
              </div>
            ))}
          </div>
        )}
      </AffectCard>
    </div>
  );
}
