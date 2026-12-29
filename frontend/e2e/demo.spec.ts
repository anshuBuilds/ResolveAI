import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("new user investigates, checks a source, exports, confirms and signs out", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto("/");
  await page.getByText("Create a new account").click();
  await page.getByLabel("Email").fill(randomUUID() + "@example.org");
  await page.getByLabel("Password").fill(randomUUID());
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await page.getByRole("link", { name: "New investigation" }).first().click();
  await page.getByText("Order requests stall at checkout").click();
  await expect(
    page.getByText("Pool exhaustion", { exact: false }).first(),
  ).toBeVisible();
  await page.reload();
  await page
    .getByRole("button", { name: /^LOG-\d+$/ })
    .first()
    .click();
  await expect(page.getByRole("dialog")).toContainText("HikariPool");
  await page.getByLabel("Close").click();
  const download = page.waitForEvent("download");
  await page.getByText("PDF", { exact: true }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
  await page.getByRole("link", { name: "Investigation history" }).click();
  await page.getByText("Confirm or correct diagnosis").first().click();
  await page.getByLabel("Confirmed diagnosis").fill("Leaked connections");
  await page
    .getByLabel("Resolution")
    .fill("Closed transaction in error handler");
  await page.getByText("Resolve incident", { exact: true }).click();
  await expect(page.getByText(/Confirmed · Leaked/)).toBeVisible();
  await page.getByRole("link", { name: "Knowledge base" }).click();
  await page.getByLabel("Retrieval query").fill("HikariPool");
  await page.getByText("Compare", { exact: true }).click();
  await expect(page.getByText("hybrid", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Log explorer" }).click();
  await expect(page.getByText("Frequent errors")).toBeVisible();
  await page.getByLabel("Sign out").click();
  await expect(page.getByText("Sign in to your workspace")).toBeVisible();
  expect(errors).toEqual([]);
});

test("custom project, log upload, failed login and an inconclusive report", async ({
  page,
}) => {
  const email = randomUUID() + "@example.org";
  await page.goto("/");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(randomUUID());
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText(/Invalid credentials/)).toBeVisible();
  await page.getByText("Create a new account").click();
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("link", { name: "Projects" }).click();
  await page.getByLabel("Application name").fill("Shipping");
  await page.getByLabel("Language").fill("Ruby");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByText("Shipping", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "New investigation" }).click();
  await page.getByLabel("Incident title").fill("Delayed receipt");
  await page.getByLabel("Description").fill("No evidence yet");
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "receipt.log",
      mimeType: "text/plain",
      buffer: Buffer.from("INFO Started shipment"),
    });
  await page.getByRole("button", { name: "Start investigation" }).click();
  await expect(
    page.getByText(/Insufficient evidence to identify/),
  ).toBeVisible();
  await page.getByLabel("Switch theme").click();
  await expect(page.locator(".shell")).toHaveClass(/dark/);
});
