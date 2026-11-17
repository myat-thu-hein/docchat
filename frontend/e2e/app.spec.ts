import { expect, test } from "@playwright/test";

import { mockApi } from "./fixtures";

test("landing page explains the product and offers the demo", async ({ page }) => {
  await mockApi(page, { signedIn: false });
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toContainText("Ask your documents");
  await expect(page.getByRole("button", { name: "Try the demo" })).toBeVisible();
});

test("'Try demo' signs in and opens the dashboard", async ({ page }) => {
  await mockApi(page, { signedIn: false });
  await page.goto("/");

  await page.getByRole("button", { name: "Try the demo" }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("link", { name: "Sample documents" }).first()).toBeVisible();
  await expect(page.getByText(/Demo account: private to you/)).toBeVisible();
});

test("protected pages redirect signed-out visitors to login", async ({ page }) => {
  await mockApi(page, { signedIn: false });
  await page.goto("/settings");

  await expect(page).toHaveURL(/\/login\?next=%2Fsettings$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});

test("asking a question streams a cited answer that opens the source", async ({ page }) => {
  await mockApi(page, { signedIn: true });
  await page.goto("/collections/c1");
  // Asking from the collection page creates a chat and sends the question in one step.
  await page.getByLabel("Ask a question about this collection").fill("When is the launch?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page).toHaveURL(/\/chat\/v1$/);

  await expect(page.getByText("March 14", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Source 1: notes.md, page 1", exact: true }).click();
  await expect(page.locator("mark.citation-mark")).toHaveText("The launch date moved to March 14.");
});

test("dark mode toggle switches the theme", async ({ page }) => {
  await mockApi(page, { signedIn: false });
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");

  const html = page.locator("html");
  await expect(html).not.toHaveClass(/dark/);
  await page.getByRole("button", { name: "Toggle dark mode" }).click();
  await expect(html).toHaveClass(/dark/);
});
