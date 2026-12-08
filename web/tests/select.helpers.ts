import { expect, type Locator } from "@playwright/test";

/*
 * Pick a value in a select box. The console uses Radix Select (a combobox button with a listbox in a
 * portal, each option tagged with data-value); a few places may still use a native <select>.
 */
export async function choose(select: Locator, value: string): Promise<void> {
  const tag = await select.evaluate((el) => el.tagName);
  if (tag === "SELECT") {
    await select.selectOption(value);
    return;
  }
  await select.click();
  await select.page().locator(`[role="option"][data-value="${value}"]`).click();
  await expect(select).toHaveAttribute("data-value", value);
}

/** Assert the current value of a select box (Radix or native). */
export async function expectValue(select: Locator, value: string): Promise<void> {
  const tag = await select.evaluate((el) => el.tagName);
  if (tag === "SELECT") await expect(select).toHaveValue(value);
  else await expect(select).toHaveAttribute("data-value", value);
}
