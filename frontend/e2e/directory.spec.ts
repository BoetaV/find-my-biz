import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, logIn } from "./helpers";

test("from sign-up to a live listing, and off again", async ({ browser, page }) => {
  test.setTimeout(60_000);
  // Long on purpose, to check that names wrap on a small screen.
  const name = `Test Upholstery and Carpet Cleaning Services ${Date.now()}-${test.info().parallelIndex}`;
  await page.setViewportSize({ width: 360, height: 800 });

  await page.goto("/register");
  await page.getByLabel("Your name").fill("Test Owner");
  await page.getByLabel("Cellphone number").fill("082 123 4567");
  await page.getByLabel("Email").fill(`e2e-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("a-long-password");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("link", { name: "Add your business" }).click();

  // An empty form explains what is missing and keeps what was typed.
  await page.getByLabel("Business name").fill(name);
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Choose your main trade")).toBeVisible();
  await expect(page.getByLabel("Business name")).toHaveValue(name);
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/profile-form-360.png", fullPage: true });

  await page.getByLabel("WhatsApp number").fill("082 123 4567");
  await page.getByLabel("What do you do?").fill("</script><b>Carpets</b> and couches");
  // The jobs belong to the trade: changing it takes the old ones away.
  await page.getByLabel("Main trade").selectOption({ label: "Plumbers" });
  await page.getByLabel("Repair leak").check();
  await page.getByLabel("Main trade").selectOption({ label: "Carpet & upholstery cleaning" });
  await expect(page.getByRole("group", { name: "Repair leak" })).toHaveCount(0);
  await page.getByText("Nelson Mandela Bay", { exact: true }).click();
  await page.getByLabel("Kariega (Uitenhage)").check();
  await page.getByLabel("Clean couch").check();
  await page
    .getByRole("group", { name: "Clean couch", exact: true })
    .getByLabel("Amount in rand")
    .fill("1 250,50");
  await page.getByLabel("Open on Monday").check();
  await page.getByLabel("Registered plumber (PIRB) number").fill("TEST-1");
  await page.getByRole("button", { name: "Save profile" }).click();

  await expect(page).toHaveURL("/dashboard");
  const photo = await page.screenshot();
  await page.getByLabel("Add a photo").setInputFiles({
    name: "job.png",
    mimeType: "image/png",
    buffer: photo,
  });
  await expect(page.getByRole("button", { name: "Remove photo 1" })).toBeVisible();
  await page.getByRole("button", { name: "Send for approval" }).click();
  await expect(page.getByText("We are checking your listing")).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/dashboard-360.png", fullPage: true });

  // The admin checks the registration and publishes.
  const admin = await (await browser.newContext()).newPage();
  await logIn(admin, "admin@demo.example");
  await admin.getByRole("link", { name: `Review ${name}` }).click();
  await admin.getByRole("button", { name: "Mark as checked" }).click();
  await expect(admin.getByText("Enter an expiry date")).toBeVisible();
  await admin.getByLabel("Expiry date on the register").fill("2099-12-31");
  await admin.getByRole("button", { name: "Mark as checked" }).click();
  await expect(admin.getByText("Expires 31 December 2099")).toBeVisible();
  await expectAccessible(admin);
  await admin.screenshot({ path: "screenshots/review-1280.png", fullPage: true });
  await admin.getByRole("button", { name: "Approve and publish" }).click();
  await expect(admin.getByRole("button", { name: "Suspend" })).toBeVisible();

  // A visitor finds it with the old town name.
  const visitor = await (
    await browser.newContext({ viewport: { width: 360, height: 800 } })
  ).newPage();
  await visitor.goto("/");
  await visitor.getByLabel("What do you need?").selectOption({
    label: "Carpet & upholstery cleaning",
  });
  await visitor.getByLabel("Where are you?").fill("uitenhage");
  await visitor.getByRole("button", { name: "Search" }).click();
  await expect(visitor).toHaveURL("/carpet-upholstery-cleaning/kariega");
  const card = visitor.getByRole("listitem").filter({ hasText: name });
  await expect(card.getByText("From R1\u00a0250.50")).toBeVisible();
  const picture = card.locator("img");
  await expect(picture).toBeVisible();
  await expect
    .poll(() => picture.evaluate((img: HTMLImageElement) => img.naturalWidth))
    .toBeGreaterThan(0);
  await expectNoOverflow(visitor);
  await visitor.screenshot({ path: "screenshots/results-360.png", fullPage: true });

  // Choosing the job shows the price of that job.
  await visitor.goto("/carpet-upholstery-cleaning/kariega?service=clean-couch");
  await expect(card.getByText("Clean couch: from R1\u00a0250.50")).toBeVisible();
  await expectAccessible(visitor);
  await expectNoOverflow(visitor);
  await visitor.screenshot({ path: "screenshots/results-service-360.png", fullPage: true });

  await card.getByRole("link", { name: "View profile" }).click();
  await expect(visitor.getByRole("heading", { level: 1, name })).toBeVisible();
  const profile = visitor.getByRole("article");
  await expect(profile.getByText("Checked: Registered plumber (PIRB)")).toBeVisible();
  await expect(visitor.getByRole("link", { name: `WhatsApp ${name}` })).toHaveAttribute(
    "href",
    /^\/w\//,
  );
  const tap = await visitor.request.get(`/w/${visitor.url().split("/b/")[1]}`, { maxRedirects: 0 });
  expect(tap.headers().location).toMatch(/^https:\/\/wa\.me\/27821234567\?text=/);
  await expect(visitor.getByRole("link", { name: `WhatsApp ${name}` })).toBeInViewport();
  await expectAccessible(visitor);
  await expectNoOverflow(visitor);
  await visitor.screenshot({ path: "screenshots/profile-360.png" });
  const address = visitor.url();
  const html = await (await visitor.request.get(address)).text();
  expect(html).toContain('"@type":"LocalBusiness"');
  expect(html).not.toContain("TEST-1");
  const sitemap = await (await visitor.request.get("/sitemap.xml")).text();
  expect(sitemap).toContain(address);

  // Suspending needs a reason, and takes the page down at once.
  await admin.getByRole("button", { name: "Suspend" }).click();
  await expect(admin.getByText("Tell the owner why")).toBeVisible();
  await admin.getByLabel("Message to the owner").fill("End of automated test");
  await admin.getByRole("button", { name: "Suspend" }).click();
  await expect(admin.getByRole("button", { name: "Make live again" })).toBeVisible();
  const gone = await (await visitor.request.get(address)).text();
  expect(gone).not.toContain(name);
  expect(gone).toContain("noindex");
  await page.reload();
  await expect(page.getByText("Message from Khangela: End of automated test")).toBeVisible();
});

test("search copes with typos, unknown places and empty towns", async ({ page }) => {
  await page.goto("/find?trade=electricians&place=gqebera");
  await expect(page).toHaveURL("/electricians/gqeberha");
  await expect(page.getByText("No electricians in Gqeberha yet.")).toBeVisible();
  await page.getByRole("link", { name: "Kariega", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Demo Kariega Electrical" })).toBeVisible();

  await page.goto("/find?trade=plumbers&place=zzzzzz");
  await expect(page).toHaveURL("/place-not-found");
  await expectAccessible(page);
});

test("search works without JavaScript", async ({ browser }) => {
  const page = await (await browser.newContext({ javaScriptEnabled: false })).newPage();
  await page.goto("/plumbers/despatch");
  await expect(page.getByRole("heading", { name: "Demo Algoa Plumbing" })).toBeVisible();
  await page.getByLabel("Where are you?").fill("Port Elizabeth");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL("/plumbers/gqeberha");
});

test("search engines are told to skip missing and demo pages", async ({ request }) => {
  for (const path of ["/wizards/gqeberha", "/plumbers/atlantis", "/b/no-such-business"]) {
    const html = await (await request.get(path)).text();
    expect(html, path).toContain("We could not find that page");
    expect(html, path).toContain('<meta name="robots" content="noindex"');
  }
  for (const path of ["/plumbers/gqeberha", "/b/demo-algoa-plumbing"]) {
    const html = await (await request.get(path)).text();
    expect(html, path).toContain('<meta name="robots" content="noindex"');
  }
  const outside = await request.get("/find?trade=//evil.example&place=gqeberha", {
    maxRedirects: 0,
  });
  expect(outside.headers().location).toBe("/place-not-found");
});
