import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, phone } from "./helpers";

test("the prices are public", async ({ page }) => {
  await page.setViewportSize(phone.viewport);
  await page.goto("/");
  await page.getByRole("contentinfo").getByRole("link", { name: "Pricing" }).click();
  await expect(page).toHaveURL("/pricing");
  // The home page shows the prices too, and stays in the document, hidden.
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { level: 1, name: "What it costs" })).toBeVisible();
  await expect(main.getByText(/R349\.00 a month/)).toBeVisible();
  await expect(main.getByText(/R999\.00 a month/)).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/pricing-360.png", fullPage: true });
});

test("an owner starts a plan, pays by bank transfer and cancels", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, admin, name, close } = await liveBusiness(browser);
  await owner.goto("/dashboard");
  await owner.getByRole("link", { name: "Plan and invoices" }).click();
  await expect(owner.getByText("You are on the free plan")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/billing-360.png", fullPage: true });

  const amount = owner.getByLabel("Ad money each month, in rand");
  await owner.getByRole("radio", { name: /Grow/ }).check();
  await expect(amount).toHaveValue("800"); // moves up to the minimum of this plan
  await owner.getByRole("radio", { name: /Promote/ }).check();
  await amount.fill("299");
  await owner.getByRole("button", { name: "Start plan" }).click();
  await expect(owner.getByText("Enter at least R300.00")).toBeVisible();
  await expectAccessible(owner);
  await amount.fill("500");
  await expect(owner.getByText("R849.00 a month")).toBeVisible();
  await owner.getByRole("button", { name: "Start plan" }).click();

  await owner.getByRole("link", { name: /Pay invoice KH-/ }).click();
  const heading = owner.getByRole("heading", { level: 1 });
  await expect(heading).toHaveText(/Invoice KH-\d{6}/);
  const number = ((await heading.textContent()) ?? "").replace("Invoice ", "");
  await expect(owner.getByText(`Use ${number} as the reference`)).toBeVisible();
  await expect(owner.getByRole("article").getByText("To pay")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/invoice-360.png", fullPage: true });

  await admin.setViewportSize(phone.viewport);
  await admin.goto("/admin/billing");
  const row = admin.getByRole("listitem").filter({ hasText: `${number}: ${name}` });
  await row.getByText("Record a payment").click();
  await row.getByRole("button", { name: "Mark R849.00 as paid" }).click();
  await expect(row.getByText("Write one sentence")).toBeVisible();
  await expectAccessible(admin);
  await expectNoOverflow(admin);
  await admin.screenshot({ path: "screenshots/admin-billing-360.png", fullPage: true });
  await row.getByLabel("Reference on the bank statement").fill("TEST PLUMBERS");
  await row.getByRole("button", { name: "Mark R849.00 as paid" }).click();
  await expect(row).toHaveCount(0);
  const account = admin.getByRole("listitem").filter({ hasText: name });
  await expect(account.getByText("R500.00").first()).toBeVisible();

  await owner.reload();
  await expect(owner.getByRole("article").getByText("Paid", { exact: true })).toBeVisible();
  await expect(owner.getByRole("heading", { name: "Pay by bank transfer" })).toHaveCount(0);
  await owner.getByRole("link", { name: "Back to plan and invoices" }).click();
  await expect(owner.getByText("Your next invoice comes on")).toBeVisible();
  await owner.getByRole("button", { name: "Cancel plan" }).click();
  await owner.getByRole("button", { name: "Yes, cancel my plan" }).click();
  await expect(owner.getByText("Cancelled. It runs until")).toBeVisible();
  await expect(owner.getByRole("button", { name: "Continue with this plan" })).toBeVisible();
  await expectAccessible(owner);
  await close();
});
