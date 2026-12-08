import { expect, test } from "@playwright/test";
import { choose } from "./select.helpers";
import AxeBuilder from "@axe-core/playwright";

async function expectNoSeriousAxeViolations(page: import("@playwright/test").Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  const severe = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical"
  );
  expect(severe, JSON.stringify(severe, null, 2)).toEqual([]);
}

test("E2E real backend Auth, Workspace switch, CRUD, Mission+MCAP, Agents, Sim, Telemetry, IAM 409, a11y", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  page.on("pageerror", (err) => consoleErrors.push(err.message));

  await page.setViewportSize({ width: 1440, height: 900 });

  // 1. Marketing landing page & Docs route
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/one set of rules/i);
  await expectNoSeriousAxeViolations(page);

  await page.getByRole("navigation", { name: "Site navigation" }).getByRole("link", { name: "How it works" }).click();
  await expect(page).toHaveURL(/\/docs$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("How SensiOS RobotOps works");
  await expectNoSeriousAxeViolations(page);

  // 2. Enter Console -> explicit Sign-In Gate (no silent bypass!) -> authenticate via Dev Sandbox tab
  await page.getByRole("link", { name: "Open console" }).first().click();
  await expect(page).toHaveURL(/\/app\/overview$/);
  await expect(page.getByRole("button", { name: "Sign In via OIDC" })).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  await page.getByRole("tab", { name: "Dev Sandbox" }).click();
  await page.getByRole("button", { name: "Sign In with Local Sandbox (Owner)" }).click();

  await expect(page.getByText("rob-lyrical-01", { exact: true })).toBeVisible();
  await expect(page.getByText("SIMULATION", { exact: true })).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  // Switch active workspace between sim -> prod -> sim
  const wsSelect = page.getByLabel("Active Workspace");
  await choose(wsSelect, "ws-prod");
  await expect(page.getByText("PRODUCTION", { exact: true })).toBeVisible();
  await choose(wsSelect, "ws-sim");
  await expect(page.getByText("SIMULATION", { exact: true })).toBeVisible();

  // Toggle Dark theme & verify a11y holds cleanly
  await page.getByRole("button", { name: "Toggle color theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expectNoSeriousAxeViolations(page);
  await page.getByRole("button", { name: "Toggle color theme" }).click();

  // Create Site + Register Robot + Probe Health + E-Stop cycle
  await page.getByRole("link", { name: "Sites", exact: true }).click();
  await page.getByRole("button", { name: "Create Site" }).click();
  await page.getByLabel("New Site ID").fill("site-e2e-2");
  await page.getByLabel("New Site Name").fill("Munich Arena Bay 2");
  await page.getByRole("button", { name: "Save Site" }).click();
  await expect(page.getByText("Munich Arena Bay 2")).toBeVisible();

  await page.getByRole("button", { name: "Register Robot" }).click();
  await page.getByLabel("Register Robot ID").fill("rob-e2e-99");
  await page.getByRole("button", { name: "Save Robot Registration" }).click();
  await expect(page.getByText("rob-e2e-99")).toBeVisible();

  await page.getByRole("link", { name: "Robots", exact: true }).click();
  const firstRow = page.locator("tr", { hasText: "rob-lyrical-01" });
  await firstRow.getByRole("button", { name: "Probe Health" }).click();
  await expect(page.getByRole("status")).toContainText("Live probe succeeded for rob-lyrical-01");

  await firstRow.getByRole("button", { name: "Assert E-Stop" }).click();
  await expect(firstRow.getByRole("button", { name: "Clear E-Stop" })).toBeVisible();
  await firstRow.getByRole("button", { name: "Clear E-Stop" }).click();
  await firstRow.getByRole("button", { name: "Confirm clear" }).click();
  await expect(firstRow.getByRole("button", { name: "Assert E-Stop" })).toBeVisible();

  // 3. Create Mission -> Approve SHA-256 -> Dispatch -> SUCCEEDED -> Inspect MCAP Evidence
  await page.getByRole("link", { name: "Missions", exact: true }).click();
  await expect(page).toHaveURL(/\/app\/missions$/);
  await page.getByRole("button", { name: "Create Mission" }).click();

  const approveBtn = page.getByRole("button", { name: "Approve (SHA-256)" }).first();
  await expect(approveBtn).toBeVisible();
  await approveBtn.click();

  const dispatchBtn = page.getByRole("button", { name: "Dispatch Step" }).first();
  await expect(dispatchBtn).toBeVisible();
  await dispatchBtn.click();
  await expect(page.getByText("SUCCEEDED").first()).toBeVisible();

  await page.getByRole("button", { name: "Inspect Evidence" }).first().click();
  await expect(page.getByText(/Decoded MCAP Frames/)).toBeVisible();
  await page.getByRole("button", { name: "Close Evidence" }).click();
  await expectNoSeriousAxeViolations(page);

  // 4. Verify MCAP Telemetry screen, Sim & Safetensors screen, MCP Agents, Diagnostics, Edge & Billing
  await page.getByRole("link", { name: "Telemetry", exact: true }).click();
  await page.getByRole("button", { name: "Record Sample MCAP Trace" }).click();
  await page.getByRole("button", { name: "Read MCAP Frames" }).first().click();
  await expect(page.getByText(/Decoded MCAP Messages/)).toBeVisible();
  await page.getByRole("button", { name: "Close Reader" }).click();

  await page.getByRole("link", { name: "Simulation", exact: true }).click();
  await page.getByRole("button", { name: "Run Sim Scenario" }).click();
  await expect(page.getByText("PASSED").first()).toBeVisible();
  await page.getByRole("button", { name: "Test Valid .safetensors" }).click();
  await expect(page.getByText(/ACCEPTED policy_v1.safetensors/)).toBeVisible();
  await page.getByRole("button", { name: "Test Forbidden .pt" }).click();
  await expect(page.getByText(/BLOCKED:/)).toBeVisible();

  await page.getByRole("link", { name: "AI agents", exact: true }).click();
  await page.getByRole("button", { name: "New agent" }).first().click();
  await page.getByLabel("Agent ID").fill("agent-e2e-1");
  await page.getByLabel("Agent Display Name").fill("E2E Planner");
  await page.getByRole("button", { name: "Register Agent" }).click();
  await expect(page.getByText("agent-e2e-1")).toBeVisible();
  await page.getByRole("button", { name: "Revoke Agent" }).first().click();
  await expect(page.getByText("REVOKED", { exact: true }).first()).toBeVisible();

  await page.getByRole("link", { name: "Diagnostics", exact: true }).click();
  await expect(page.getByText("Control Plane Runtime Manifest")).toBeVisible();

  await page.getByRole("link", { name: "Edge gateways", exact: true }).click();
  await expect(page.getByText("gw-munich-01", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Edition & billing", exact: true }).click();
  await expect(page.getByText("Community Edition Quotas & Capabilities")).toBeVisible();

  // 5. Verify Audit SHA-256 Hash Chain on /app/audit
  await page.getByRole("link", { name: "Audit log", exact: true }).click();
  await page.getByRole("button", { name: "Verify SHA-256 Hash Chain" }).click();
  await expect(page.getByText(/Cryptographic Hash Chain Valid/)).toBeVisible();

  // 6. Verify IAM Team create, member invite & Last-Owner 409 Protection on /app/team
  await page.getByRole("link", { name: "Team & access", exact: true }).click();
  await page.getByLabel("Team ID").fill("team-e2e");
  await page.getByLabel("Team Name").fill("Safety Verification");
  await page.getByRole("button", { name: "Create Team" }).click();
  await expect(page.getByText("Safety Verification")).toBeVisible();

  await page.getByRole("button", { name: "Remove member owner@alpha-robotics.local" }).click();

  await page.getByRole("button", { name: "Confirm remove" }).click();
  await expect(page.getByRole("alert")).toContainText("final active owner");

  // 7. Responsive viewports (Tablet 768x1024 + Mobile 375x812) zero horizontal overflow
  for (const vp of [
    { width: 768, height: 1024 },
    { width: 375, height: 812 },
  ]) {
    await page.setViewportSize(vp);
    await page.goto("/app/robots");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow, `Horizontal overflow detected at ${vp.width}x${vp.height}`).toBe(false);
    await expectNoSeriousAxeViolations(page);
  }

  // 8. Sign Out returns cleanly to authentication gate
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign In via OIDC" })).toBeVisible();

  expect(consoleErrors).toEqual([]);
});
