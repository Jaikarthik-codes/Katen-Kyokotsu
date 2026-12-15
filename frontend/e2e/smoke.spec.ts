import { expect, test } from "@playwright/test";

test("first run to first completed routine", async ({ page }) => {
  await page.goto("/?setup=e2e-token");
  await page.getByLabel("PIN", { exact: true }).fill("246810");
  await page.getByLabel("Confirm PIN").fill("246810");
  await page.getByRole("button", { name: "Set PIN" }).click();
  await page.getByRole("link", { name: "Add your first routine" }).click();
  await page.getByLabel("Name").fill("Meditate");
  await page.getByRole("button", { name: "Save" }).click();
  await page.goto("/");
  await page.getByRole("button", { name: "Complete Meditate" }).click();
  await expect(page.getByText("1 of 1 done")).toBeVisible();
});
