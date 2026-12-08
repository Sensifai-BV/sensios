import { expect, test, type Page } from "@playwright/test";
import { choose, expectValue } from "./select.helpers";

const COMM_URL = "http://127.0.0.1:24173";
const HELPER_URL = "http://127.0.0.1:29331";

async function signInSandbox(
  page: Page,
  role: "Owner" | "Operator" | "Reviewer" | "Viewer" = "Owner",
  baseUrl = COMM_URL,
  orgId = "org-alpha"
) {
  await page.goto(`${baseUrl}/app/sites`);
  await expect(page.getByRole("tab", { name: "Dev Sandbox" })).toBeVisible();
  await page.getByRole("tab", { name: "Dev Sandbox" }).click();
  await page.getByLabel("Sandbox Organization ID").fill(orgId);
  if (role === "Owner") {
    await page.getByRole("button", { name: "Sign In with Local Sandbox (Owner)" }).click();
  } else {
    await page.getByRole("button", { name: `Sign In as ${role}` }).click();
  }
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
}

test("AC-01: Authentication, failed credentials, session persistence, and logout", async ({
  page,
  request,
}) => {
  await page.goto("/app/sites");
  await expect(page.getByRole("button", { name: "Sign In via OIDC" })).toBeVisible();

  const unauthResp = await request.get(`${COMM_URL}/api/v1/orgs`);
  expect(unauthResp.status()).toBe(401);

  await page.getByRole("tab", { name: "Bearer JWT" }).click();
  await page.getByLabel("Bearer Access Token").fill("not.a.valid.jwt");
  await page.getByRole("button", { name: "Authenticate with Token" }).click();
  await expect(page.getByText("Initialize Organization Tenant")).toBeVisible();
  const badJwtResp = await request.get(`${COMM_URL}/api/v1/orgs`, {
    headers: { Authorization: "Bearer not.a.valid.jwt" },
  });
  expect(badJwtResp.status()).toBe(401);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("tab", { name: "Dev Sandbox" })).toBeVisible();

  await signInSandbox(page, "Owner");
  await expect(page.getByLabel("Active Workspace")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Active Workspace")).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign In via OIDC" })).toBeVisible();
});

test("AC-02: Organization and Workspace creation and switching", async ({ page }) => {
  await signInSandbox(page, "Owner");

  // Community quota enforces 1 org -> second org fails cleanly
  await page.getByRole("button", { name: "New Organization" }).click();
  await page.getByLabel("New Organization ID").fill("org-comm-over");
  await page.getByLabel("New Organization Slug").fill("comm-over");
  await page.getByLabel("New Organization Name").fill("Over Quota Org");
  await page.getByRole("button", { name: "Save Organization" }).click();
  await expect(page.getByRole("alert")).toContainText("Community quota reached");

  // Create and switch Workspaces in Community
  await page.getByRole("button", { name: "New Workspace" }).click();
  await page.getByLabel("Workspace ID").fill("ws-ac02-stg");
  await page.getByLabel("Workspace Slug").fill("ac02-stg");
  await choose(page.getByLabel("Workspace Kind"), "stg");
  await page.getByLabel("Workspace Display Name").fill("Staging AC02");
  await page.getByRole("button", { name: "Save Workspace" }).click();

  const wsSelect = page.getByLabel("Active Workspace");
  await choose(wsSelect, "ws-ac02-stg");
  await expect(page.getByText("STAGING", { exact: true })).toBeVisible();
  await choose(wsSelect, "ws-prod");
  await expect(page.getByText("PRODUCTION", { exact: true })).toBeVisible();
  await choose(wsSelect, "ws-sim");
  await expect(page.getByText("SIMULATION", { exact: true })).toBeVisible();

});

test("AC-03: Site, Fleet and Robot management", async ({ page }) => {
  await signInSandbox(page, "Owner");

  await page.getByRole("button", { name: "Create Site" }).click();
  await page.getByLabel("New Site ID").fill("site-ac03");
  await page.getByLabel("New Site Name").fill("Munich AC03 Bay");
  await page.getByRole("button", { name: "Save Site" }).click();
  await expect(page.getByText("Munich AC03 Bay")).toBeVisible();

  await page.getByRole("link", { name: "Robots", exact: true }).click();
  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-ac03-alpha");
  await choose(page.getByLabel("Register Robot Site"), "site-ac03");
  await page.getByLabel("Register Robot Fleet").fill("fleet-ac03-pick");
  await page.getByRole("button", { name: "Save Robot Registration" }).click();
  await expect(page.getByText("rob-ac03-alpha")).toBeVisible();

  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-ac03-bravo");
  await choose(page.getByLabel("Register Robot Site"), "site-ac03");
  await page.getByLabel("Register Robot Fleet").fill("fleet-ac03-haul");
  await page.getByRole("button", { name: "Save Robot Registration" }).click();
  await expect(page.getByText("rob-ac03-bravo")).toBeVisible();

  await choose(page.getByLabel("Filter by Fleet"), "fleet-ac03-pick");
  await expect(page.getByText("rob-ac03-alpha")).toBeVisible();
  await expect(page.getByText("rob-ac03-bravo")).toHaveCount(0);

  await choose(page.getByLabel("Filter by Fleet"), "ALL");
  await expect(page.getByText("rob-ac03-bravo")).toBeVisible();
});

test("AC-04: Team membership, roles, team assignment and Last-Owner 409 permissions", async ({
  page,
}) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Team & access", exact: true }).click();

  await page.getByLabel("Member User ID").fill("usr-ac04");
  await page.getByLabel("Member Email").fill("ac04@alpha-robotics.local");
  await choose(page.getByLabel("Member Role"), "operator");
  await page.getByRole("button", { name: "Add Member" }).click();
  await expect(page.getByText("ac04@alpha-robotics.local", { exact: true })).toBeVisible();

  await page.getByLabel("Team ID").fill("team-ac04");
  await page.getByLabel("Team Name").fill("Acceptance Safety Team");
  await page.getByRole("button", { name: "Create Team" }).click();
  await expect(page.getByText("Acceptance Safety Team")).toBeVisible();

  await choose(page.getByLabel("Assign Team", { exact: true }), "team-ac04");
  await choose(page.getByLabel("Assign Team Member", { exact: true }), "usr-ac04");
  await page.getByRole("button", { name: "Assign to Team" }).click();
  await expect(page.getByRole("status")).toContainText("Assigned usr-ac04 to team team-ac04");

  await choose(page.getByLabel("Change role for ac04@alpha-robotics.local"), "viewer");
  await expectValue(page.getByLabel("Change role for ac04@alpha-robotics.local"), "viewer");

  await page.getByRole("button", { name: "Remove member owner@alpha-robotics.local" }).click();

  await page.getByRole("button", { name: "Confirm remove" }).click();
  await expect(page.getByRole("alert")).toContainText("final active owner");

  // Viewer principal is blocked fail-closed from mutating missions
  await page.getByRole("button", { name: "Sign out" }).click();
  await signInSandbox(page, "Viewer");
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Create Mission" }).click();
  await expect(page.getByRole("alert")).toContainText("viewer");
});

test("AC-05: Live HTTP adapter discovery, health probing, and unreachable transitions", async ({
  page,
  request,
}) => {
  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=ok`);
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Robots", exact: true }).click();

  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-ac05-live");
  await page.getByLabel("Adapter Endpoint URL").fill(HELPER_URL);
  await page.getByRole("button", { name: "Save Robot Registration" }).click();

  const row = page.locator("tr", { hasText: "rob-ac05-live" });
  await expect(row).toContainText("UNAVAILABLE");
  await row.getByRole("button", { name: "Probe Health" }).click();
  await expect(page.getByRole("status")).toContainText("Live probe succeeded for rob-ac05-live");
  await expect(row).toContainText("AVAILABLE");

  await request.post(`${HELPER_URL}/_control/mode?health_ok=false&step_mode=ok`);
  await row.getByRole("button", { name: "Probe Health" }).click();
  await expect(page.getByRole("status")).toContainText("unavailable");
  await expect(row).toContainText("UNAVAILABLE");

  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=ok`);
});

test("AC-06: Mission creation and policy evaluation (bounds & stale health denial)", async ({
  page,
}) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Missions", exact: true }).click();

  // Out-of-envelope linear velocity rejected by Policy Engine fail-closed on dispatch
  await choose(page.getByLabel("Target Robot"), "rob-lyrical-01");
  await page.getByLabel("Linear velocity meters per second").fill("3.5");
  await choose(page.getByLabel("Risk Class"), "low_motion");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.locator('[data-robot-id="rob-lyrical-01"][data-mission-state="APPROVED"]').first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(page.getByRole("alert")).toContainText("Dispatch blocked by policy");

  // Stale/unhealthy ROS1 robot also denied on dispatch
  await choose(page.getByLabel("Target Robot"), "rob-noetic-03");
  await page.getByLabel("Linear velocity meters per second").fill("0.5");
  await choose(page.getByLabel("Risk Class"), "low_motion");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.locator('[data-robot-id="rob-noetic-03"][data-mission-state="APPROVED"]').first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(page.getByRole("alert")).toContainText("Dispatch blocked by policy");

  // Valid bounded high-risk mission creates PENDING_APPROVAL with SHA-256 digest
  await choose(page.getByLabel("Target Robot"), "rob-lyrical-01");
  await page.getByLabel("Linear velocity meters per second").fill("0.6");
  await choose(page.getByLabel("Risk Class"), "high_risk_actuation");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await expect(page.getByText("PENDING_APPROVAL").first()).toBeVisible();
  await expect(page.getByText("SHA-256 Digest:").first()).toBeVisible();
});

test("AC-07: Mission approvals, rejection, and step execution", async ({ page }) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  const cards = page.locator("[data-robot-id]");
  await expect(cards.first()).toBeVisible();

  // Reject path
  const count0 = await cards.count();
  await choose(page.getByLabel("Target Robot"), "rob-lyrical-01");
  await page.getByLabel("Linear velocity meters per second").fill("0.6");
  await choose(page.getByLabel("Risk Class"), "high_risk_actuation");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await expect(cards).toHaveCount(count0 + 1);
  await cards.first().getByRole("button", { name: "Reject" }).click();
  await expect(cards.first()).toHaveAttribute("data-mission-state", "REJECTED");

  // Approve + Dispatch path
  const count1 = await cards.count();
  await page.getByRole("button", { name: "Create Mission" }).click();
  await expect(cards).toHaveCount(count1 + 1);
  await cards.first().getByRole("button", { name: "Approve (SHA-256)" }).click();
  await expect(cards.first()).toHaveAttribute("data-mission-state", "APPROVED");

  await cards.first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(cards.first()).toHaveAttribute("data-mission-state", "SUCCEEDED");
});

test("AC-08: Live robot telemetry recording and MCAP evidence inspection", async ({ page }) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  const cards = page.locator("[data-robot-id]");
  await expect(cards.first()).toBeVisible();

  const count0 = await cards.count();
  await choose(page.getByLabel("Target Robot"), "rob-lyrical-01");
  await page.getByLabel("Linear velocity meters per second").fill("0.6");
  await choose(page.getByLabel("Risk Class"), "high_risk_actuation");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await expect(cards).toHaveCount(count0 + 1);
  await cards.first().getByRole("button", { name: "Approve (SHA-256)" }).click();
  await expect(cards.first()).toHaveAttribute("data-mission-state", "APPROVED");
  await cards.first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(cards.first()).toHaveAttribute("data-mission-state", "SUCCEEDED");

  await cards.first().getByRole("button", { name: "Inspect Evidence" }).click();
  await expect(page.getByText("Postcondition Verified:")).toBeVisible();
  await expect(page.getByText(/Decoded MCAP Frames/)).toBeVisible();
  await page.getByRole("button", { name: "Close Evidence" }).click();

  await page.getByRole("link", { name: "Telemetry", exact: true }).click();
  await page.getByRole("button", { name: "Record Sample MCAP Trace" }).click();
  await expect(page.getByText("/odom").first()).toBeVisible();
  await page.locator("div", { hasText: "/odom" }).getByRole("button", { name: "Read MCAP Frames" }).first().click();
  await expect(page.getByText(/Decoded MCAP Messages/)).toBeVisible();
  await expect(page.getByText(/"linear_mps": 0\.4/)).toBeVisible();
});

test("AC-09: Mission cancellation and mid-flight OUTCOME_UNKNOWN reconciliation", async ({
  page,
  request,
}) => {
  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=ok`);
  await signInSandbox(page, "Owner");

  // Register robot backed by our real HTTP adapter
  await page.getByRole("link", { name: "Robots", exact: true }).click();
  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-ac09-rec");
  await page.getByLabel("Adapter Endpoint URL").fill(HELPER_URL);
  await page.getByRole("button", { name: "Save Robot Registration" }).click();

  // 1) Cancellation from APPROVED
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.getByRole("button", { name: "Approve (SHA-256)" }).first().click();
  await page.getByRole("button", { name: "Abort" }).first().click();
  await expect(page.getByText("CANCELLED").first()).toBeVisible();

  // 2) Mid-flight step drop triggers RECONCILIATION_REQUIRED -> Reconcile via Inbox UI
  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=fail_502`);
  await choose(page.getByLabel("Target Robot"), "rob-ac09-rec");
  await choose(page.getByLabel("Risk Class"), "low_motion");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.locator('[data-robot-id="rob-ac09-rec"][data-mission-state="APPROVED"]').first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(page.locator('[data-robot-id="rob-ac09-rec"][data-mission-state="RECONCILIATION_REQUIRED"]').first()).toBeVisible();

  await page.getByRole("link", { name: /^Approvals/ }).click();
  await expect(page.getByText("RECONCILIATION_REQUIRED").first()).toBeVisible();
  await choose(page.locator("[aria-label^='Reconcile resolution for']").first(), "failed");
  await page.locator("input[aria-label^='Reconcile note for']").first().fill("Verified stopped in cell");
  await page.getByRole("button", { name: "Reconcile Postcondition" }).first().click();

  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await expect(page.getByText("FAILED").first()).toBeVisible();
  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=ok`);
});

test("AC-10: Organization isolation and instant AI agent access revocation", async ({
  page,
  request,
}) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "AI agents", exact: true }).click();

  await page.getByRole("button", { name: "New agent" }).first().click();
  await page.getByLabel("Agent ID").fill("agent-ac10");
  await page.getByLabel("Agent Display Name").fill("AC10 Planner");
  await page.getByRole("button", { name: "Register Agent" }).click();
  await expect(page.getByText("agent-ac10")).toBeVisible();
  await expect(page.getByText("ACTIVE").first()).toBeVisible();

  // Revoke in UI -> REVOKED badge updates cleanly
  await page.getByRole("button", { name: "Revoke Agent" }).first().click();
  await expect(page.getByText("REVOKED").first()).toBeVisible();

  // Verify cross-organization tenant isolation via Bearer API
  const betaTokRes = await request.get(`${COMM_URL}/api/v1/dev/sandbox-token?role=owner&org_id=org-beta`);
  const betaToken = ((await betaTokRes.json()) as { access_token: string }).access_token;
  const crossResp = await request.get(`${COMM_URL}/api/v1/orgs/org-alpha/robots`, {
    headers: { Authorization: `Bearer ${betaToken}` },
  });
  expect(crossResp.status()).toBe(403);
});

test("AC-11: Zone 2 Edge Gateway offline SQLite WAL operation and recovery", async ({
  page,
  request,
}) => {
  await request.post(`${HELPER_URL}/_control/mode?health_ok=true&step_mode=ok`);
  await signInSandbox(page, "Owner");

  // Register Edge-queued robot (no direct adapter URL, gateway_id = gw-e2e-edge)
  await page.getByRole("link", { name: "Robots", exact: true }).click();
  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-ac11-edge");
  await page.getByLabel("Robot Gateway ID").fill("gw-e2e-edge");
  await page.getByRole("button", { name: "Save Robot Registration" }).click();

  // Edge Gateway reports live health before mission dispatch
  const hSync = await request.post(`${HELPER_URL}/_control/edge-sync`, {
    data: {
      upstream_url: `${COMM_URL}/api`,
      adapter_url: HELPER_URL,
      robot_id: "rob-ac11-edge",
      gateway_id: "gw-e2e-edge",
      phase: "health",
    },
  });
  expect(hSync.ok()).toBe(true);

  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await choose(page.getByLabel("Target Robot"), "rob-ac11-edge");
  await choose(page.getByLabel("Risk Class"), "low_motion");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.locator('[data-robot-id="rob-ac11-edge"][data-mission-state="APPROVED"]').first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(page.locator('[data-robot-id="rob-ac11-edge"][data-mission-state="RUNNING"]').first()).toBeVisible();

  // Execute queued step + offline WAL close/reopen + reconnect flush
  const recSync = await request.post(`${HELPER_URL}/_control/edge-sync`, {
    data: {
      upstream_url: `${COMM_URL}/api`,
      adapter_url: HELPER_URL,
      robot_id: "rob-ac11-edge",
      gateway_id: "gw-e2e-edge",
      phase: "cycle",
    },
  });
  const recJson = (await recSync.json()) as {
    offline_drop: { online: boolean };
    recovered_sync: { online: boolean; acked: number };
  };
  expect(recJson.offline_drop.online).toBe(false);
  expect(recJson.recovered_sync.online).toBe(true);
  expect(recJson.recovered_sync.acked).toBeGreaterThanOrEqual(1);

  await page.getByRole("link", { name: "Edge gateways", exact: true }).click();
  await expect(page.getByText("gw-e2e-edge", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Refresh Queue" }).click();
  await expect(page.locator('[data-robot-id="rob-ac11-edge"][data-mission-state="SUCCEEDED"]').first()).toBeVisible();
});

test("AC-12: Audit log inspection and SHA-256 hash chain verification", async ({ page }) => {
  await signInSandbox(page, "Owner");
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.getByRole("button", { name: "Approve (SHA-256)" }).first().click();
  await page.getByRole("button", { name: "Dispatch Step" }).first().click();

  await page.getByRole("link", { name: "Audit log", exact: true }).click();
  await expect(page.getByText(/nav\.navigate_to_pose@1\.0\.0/).first()).toBeVisible();
  await page.getByRole("button", { name: "Verify SHA-256 Hash Chain" }).click();
  await expect(page.getByText("Cryptographic Hash Chain Valid")).toBeVisible();
  await expect(page.getByText(/Verified [1-9]\d* sequential decision entry/)).toBeVisible();
});

test("AC-13: Community Edition enforces fail-closed Enterprise endpoint boundaries", async ({
  request,
}) => {
  const tokRes = await request.get(`${COMM_URL}/api/v1/dev/sandbox-token?role=owner&org_id=org-alpha`);
  const commToken = ((await tokRes.json()) as { access_token: string }).access_token;
  for (const [method, endpoint, body] of [
    ["get", "/api/v1/orgs/org-alpha/enterprise/status", undefined],
    [
      "post",
      "/api/v1/orgs/org-alpha/enterprise/license",
      { license_jws: "dummy.license.token.123456" },
    ],
    ["post", "/api/v1/orgs/org-alpha/enterprise/scim/users", { user: {} }],
  ] as const) {
    const resp = await request[method](`${COMM_URL}${endpoint}`, {
      headers: { Authorization: `Bearer ${commToken}` },
      ...(body !== undefined ? { data: body } : {}),
    });
    expect(resp.status()).toBe(403);
  }
});

test("AC-14: Community billing quota visibility & E-Stop safety exemption", async ({ page }) => {
  await signInSandbox(page, "Owner", COMM_URL);
  await page.getByRole("link", { name: "Edition & billing", exact: true }).click();
  await expect(page.getByText("Live Organization Quotas, Entitlements & Safety Exemption")).toBeVisible();
  await expect(page.getByText("Workspaces Quota")).toBeVisible();
  await expect(page.getByText("robot.estop")).toBeVisible();
  await expect(page.getByText("4-Eyes: COMMUNITY")).toBeVisible();
  await expect(page.getByText("SCIM 2.0: ENTERPRISE")).toBeVisible();

  // Safety E-Stop still executes immediately in Community console, then restore clear state
  await page.getByRole("button", { name: "Emergency Stop" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  // The global stop latched every robot in the organization: clear each one so later tests start clean.
  await page.getByRole("link", { name: "Robots", exact: true }).click();
  const lyricalRow = page.locator("tr", { hasText: "rob-lyrical-01" });
  await expect(lyricalRow.getByRole("button", { name: "Clear E-Stop" })).toBeVisible();
  const latchedRows = page.locator("tr").filter({ has: page.getByRole("button", { name: "Clear E-Stop" }) });
  const latchedIds = (await latchedRows.allInnerTexts())
    .map((text) => /rob-[a-z0-9-]+/.exec(text)?.[0])
    .filter((id): id is string => Boolean(id));
  for (const robotId of latchedIds) {
    const row = page.locator("tr", { hasText: robotId });
    await row.getByRole("button", { name: "Clear E-Stop" }).click();
    await row.getByRole("button", { name: "Confirm clear" }).click();
    await expect(row.getByRole("button", { name: "Assert E-Stop" })).toBeVisible();
  }
  await expect(lyricalRow.getByRole("button", { name: "Assert E-Stop" })).toBeVisible();
});

test("AC-15: Simulation trajectories, .safetensors guard, and E-Stop safety lockouts", async ({
  page,
}) => {
  await signInSandbox(page, "Owner");

  await page.getByRole("link", { name: "Simulation", exact: true }).click();
  await page.getByRole("button", { name: "Run Sim Scenario" }).click();
  await expect(page.getByText("PASSED").first()).toBeVisible();

  await page.getByRole("button", { name: "Test Valid .safetensors" }).click();
  await expect(page.getByText(/ACCEPTED policy_v1.safetensors/)).toBeVisible();
  await page.getByRole("button", { name: "Test Forbidden .pt" }).click();
  await expect(page.getByText(/BLOCKED:/)).toBeVisible();

  // Assert E-Stop blocks motion dispatch until explicitly cleared
  await page.getByRole("link", { name: "Robots", exact: true }).click();
  const row = page.locator("tr", { hasText: "rob-jazzy-02" });
  await row.getByRole("button", { name: "Assert E-Stop" }).click();
  await expect(row.getByRole("button", { name: "Clear E-Stop" })).toBeVisible();

  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await choose(page.getByLabel("Target Robot"), "rob-jazzy-02");
  await choose(page.getByLabel("Risk Class"), "low_motion");
  await page.getByRole("button", { name: "Create Mission" }).click();
  await page.locator('[data-robot-id="rob-jazzy-02"][data-mission-state="APPROVED"]').first().getByRole("button", { name: "Dispatch Step" }).click();
  await expect(page.getByRole("alert")).toContainText("Dispatch blocked by policy");

  await page.getByRole("link", { name: "Robots", exact: true }).click();
  await row.getByRole("button", { name: "Clear E-Stop" }).click();
  await row.getByRole("button", { name: "Confirm clear" }).click();
  await expect(row.getByRole("button", { name: "Assert E-Stop" })).toBeVisible();
});
