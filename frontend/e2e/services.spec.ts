import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, newPhone, phone } from "./helpers";

test("a second trade waits for an admin, and brings its own list of jobs", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, admin, id, slug, close } = await liveBusiness(browser);

  await owner.goto("/dashboard/profile");
  await expect(owner.getByText("Main trade: Plumbers.")).toBeVisible();
  await owner.getByLabel("Second trade").selectOption({ label: "Gas installers" });
  await owner.getByRole("button", { name: "Save profile" }).click();
  await expect(owner).toHaveURL("/dashboard");
  await expect(owner.getByText("Gas installers (waiting for approval)")).toBeVisible();

  await admin.goto("/admin/overview");
  await expect(admin.getByRole("link", { name: /second trades? to check/ })).toBeVisible();
  // The owner typed "Fix a leak", which is not in the list of plumbers.
  await expect(
    admin.getByRole("button", { name: "Add Fix a leak to the list for Plumbers" }),
  ).toBeVisible();
  await expectAccessible(admin);
  await admin.goto(`/admin/businesses/${id}`);
  await admin.getByRole("button", { name: "Approve second trade" }).click();
  await expect(admin.getByText("Gas installers (approved)")).toBeVisible();
  await expectAccessible(admin);

  await owner.goto("/dashboard/profile");
  await owner.getByRole("group", { name: "Jobs for Gas installers" }).getByLabel("leak").check();
  await owner
    .getByRole("group", { name: "Repair gas leak", exact: true })
    .getByLabel("Price")
    .selectOption({ label: "By quote" });
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/profile-services-360.png", fullPage: true });
  await owner.getByRole("button", { name: "Save profile" }).click();
  await expect(owner).toHaveURL("/dashboard");

  const visitor = await (await browser.newContext(phone)).newPage();
  await visitor.goto("/gas-installers/despatch?service=repair-gas-leak");
  await expect(visitor.getByRole("heading", { level: 1 })).toHaveText(
    "Repair gas leak: Gas installers in Despatch",
  );
  expect(await visitor.content()).toContain('<meta name="robots" content="noindex"');
  await visitor.locator(`a[href^="/b/${slug}/book?service="]`).click();
  // The job is already chosen, so the first question is the time.
  await expect(visitor.getByRole("heading", { name: "When?" })).toBeVisible();
  await close();
});

test("a customer asks for a job that is not in the list", async ({ browser }) => {
  test.setTimeout(60_000);
  const { owner, slug, close } = await liveBusiness(browser);
  const customer = await (await browser.newContext(phone)).newPage();
  await customer.goto(`/b/${slug}`);
  await customer.getByRole("link", { name: "Describe it and ask for a quote" }).click();
  await customer.getByRole("group", { name: "Choose a day" }).getByRole("button").nth(1).click();
  await customer.getByRole("button", { name: "09:00" }).click();
  await customer.getByLabel("Your name").fill("Sipho Customer");
  await customer.getByLabel("Cellphone number").fill(newPhone());
  await customer.getByLabel("Suburb or town").fill("Despatch");
  await customer.getByRole("button", { name: "Check your request" }).click();
  await expect(customer.getByText("Describe the job in a few words")).toBeVisible();
  await expectAccessible(customer);
  await customer.getByLabel("What do you need?").fill("The outside tap broke off the wall");
  await customer.getByRole("button", { name: "Check your request" }).click();
  await customer.getByRole("button", { name: "Send request" }).click();
  await expect(customer.getByRole("heading", { name: "Request sent" })).toBeVisible();
  await expect(customer.getByText("Something else, Quote")).toBeVisible();

  await owner.goto("/dashboard/bookings");
  await expect(owner.getByText("The outside tap broke off the wall")).toBeVisible();
  await close();
});

test("every trade on the home page opens its list of jobs, ready to search", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  await page.locator("#trades").getByRole("link", { name: "Plumbers", exact: true }).click();
  await expect(page).toHaveURL("/services#plumbers");
  const plumbers = page.locator("#plumbers");
  await expect(plumbers.getByRole("heading", { name: "Plumbers" })).toBeVisible();
  await expect(plumbers.getByText("Unblock toilet or drain")).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/services-360.png", fullPage: false });

  await plumbers.getByRole("link", { name: "Find one near you (Plumbers)" }).click();
  await expect(page).toHaveURL("/services?trade=plumbers#search");
  await expect(page.getByLabel("What do you need?")).toHaveValue("plumbers");
  await expect(page.getByLabel("Province")).toHaveValue("eastern-cape");
  await page.getByLabel("Where are you?").fill("Kariega");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL("/plumbers/kariega");

  await page.goto("/services?trade=not-a-trade");
  await expect(page.getByLabel("What do you need?")).toHaveValue("");
  await page.goto("/");
  await page.getByRole("link", { name: "See every job you can book" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Every job you can book");
});

test("a business that works in the whole province shows in every town", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, name, close } = await liveBusiness(browser, { trade: "plasterers" });
  await owner.goto("/dashboard/profile");
  await owner.getByLabel("Anywhere in Eastern Cape").check();
  await expectAccessible(owner);
  await owner.getByRole("button", { name: "Save profile" }).click();
  await expect(owner).toHaveURL("/dashboard");

  const customer = await (await browser.newContext(phone)).newPage();
  await customer.goto("/");
  await customer.getByLabel("What do you need?").selectOption({ label: "Plasterers" });
  await expect(customer.getByLabel("Province")).toHaveValue("eastern-cape");
  await customer.getByLabel("Where are you?").fill("Mthatha");
  await customer.getByRole("button", { name: "Search" }).click();
  await expect(customer).toHaveURL("/plasterers/mthatha");
  await expect(customer.getByRole("link", { name }).first()).toBeVisible();
  await expectNoOverflow(customer);
  await close();
});
