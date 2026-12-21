import { expect, test } from "@playwright/test";
import {
  expectAccessible,
  expectNoOverflow,
  liveBusiness,
  logIn,
  newPhone,
  phone,
} from "./helpers";

const inDays = (days: number) =>
  new Date(Date.now() + (days * 24 + 2) * 3_600_000).toISOString().slice(0, 10);

test("an ad is followed from click to cost per booking", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, admin, slug, name, close } = await liveBusiness(browser);

  await admin.goto("/admin/campaigns");
  await admin.getByText("New campaign").click();
  await admin.getByRole("button", { name: "Create campaign" }).click();
  await expect(admin.getByText("Choose one from the list")).toBeVisible();
  await expectAccessible(admin);
  await admin.getByLabel("Business", { exact: true }).selectOption({ label: name });
  await admin.getByLabel("Name of the ad").fill(`Leaks ${slug}`);
  await admin.getByLabel("Budget in rand").fill("500");
  await admin.getByLabel("First day").fill(inDays(0));
  await admin.getByLabel("Last day").fill(inDays(7));
  await admin.getByRole("button", { name: "Create campaign" }).click();
  const card = admin.getByRole("listitem").filter({ hasText: `Leaks ${slug}` });
  const link = await card.getByText(`/b/${slug}?c=`).innerText();
  const code = link.split("?c=")[1] ?? "";
  expect(code).toMatch(/^[A-Z2-9]{6}$/);

  // The visitor taps the ad, looks at the profile, asks on WhatsApp and then books.
  const visitor = await (await browser.newContext(phone)).newPage();
  const counted = visitor.waitForResponse((r) => r.url().endsWith("/clicks"));
  await visitor.goto(`/b/${slug}?c=${code}`);
  await counted;
  const tap = await visitor.request.get(`/w/${slug}`, { maxRedirects: 0 });
  expect(tap.status()).toBe(302);
  expect(decodeURIComponent(tap.headers().location ?? "")).toContain(`Ref: ${code}`);
  await visitor.getByRole("link", { name: /^Book / }).click();
  await visitor.getByRole("button", { name: "Fix a leak" }).click();
  await visitor.getByRole("group", { name: "Choose a day" }).getByRole("button").nth(1).click();
  await visitor.getByRole("button", { name: "09:00" }).click();
  await visitor.getByLabel("Your name").fill("Ad Customer");
  await visitor.getByLabel("Cellphone number").fill(newPhone());
  await visitor.getByLabel("Suburb or town").fill("Despatch");
  await visitor.getByRole("button", { name: "Check your request" }).click();
  await visitor.getByRole("button", { name: "Send request" }).click();
  await expect(visitor.getByRole("heading", { name: "Request sent" })).toBeVisible();

  // The owner sees the lead, answers it, and adds someone who only sent a WhatsApp.
  await owner.goto("/dashboard/leads");
  await expect(owner.getByText("Ad Customer")).toBeVisible();
  await expect(owner.getByText("Source: Facebook")).toBeVisible();
  await owner.getByText("Add someone who called").click();
  await owner.getByLabel("Customer's name").fill("Chat Customer");
  await owner.getByLabel("Cellphone number").fill(newPhone());
  await owner.getByLabel("Reference in their message").fill(code.toLowerCase());
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/leads-360.png", fullPage: true });
  await owner.getByRole("button", { name: "Add lead" }).click();
  const chat = owner.getByRole("listitem").filter({ hasText: "Chat Customer" });
  await chat.getByLabel("How is it going?").selectOption({ label: "Lost" });
  await chat.getByLabel("Why?").selectOption({ label: "Too expensive" });
  await chat.getByRole("button", { name: "Save" }).click();
  await expect(chat).toHaveCount(0);
  await owner.getByRole("link", { name: "Closed" }).click();
  await expect(chat.getByText("Lost: Too expensive")).toBeVisible();

  await owner.goto("/dashboard/bookings");
  await owner.getByRole("button", { name: "Confirm" }).click();
  await expect(owner.getByText("tell them on WhatsApp")).toBeVisible();
  await owner.goto("/dashboard");
  await expect(
    owner.getByText("1 page view, 1 WhatsApp tap, 2 leads, 1 confirmed booking"),
  ).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/results-owner-360.png", fullPage: true });

  await card.getByLabel("Spent so far").fill("199,99");
  await card.getByRole("button", { name: "Save amount" }).click();
  await expect(card.getByText("R199.99 for each confirmed booking (1).")).toBeVisible();
  await admin.screenshot({ path: "screenshots/campaigns-1280.png" });
  await close();
});

test("a barber with two chairs takes two bookings at once", async ({ browser }) => {
  test.setTimeout(60_000);
  const { owner, slug, close } = await liveBusiness(browser, { trades: ["barbers"] });
  await owner.goto("/dashboard/profile");
  await owner.getByLabel("How many customers can you help at once?").fill("2");
  await owner.screenshot({ path: "screenshots/profile-chairs-360.png", fullPage: true });
  await owner.getByRole("button", { name: "Save profile" }).click();
  await expect(owner).toHaveURL("/dashboard");
  const own = await (await owner.request.get("/api/v1/owner/business")).json();
  expect(own.bookings_at_once).toBe(2);

  const { services } = await (await owner.request.get(`/api/v1/businesses/${slug}`)).json();
  const customer = await browser.newContext();
  const book = async (time: string) => {
    const response = await customer.request.post(`/api/v1/businesses/${slug}/bookings`, {
      data: {
        service_id: services[0].id,
        starts_at: `${inDays(2)}T${time}:00+02:00`,
        name: "Test Customer",
        phone: newPhone(),
        suburb: "Despatch",
      },
    });
    return response.status();
  };
  expect([await book("09:00"), await book("09:30"), await book("09:00")]).toEqual([201, 201, 409]);
  await close();
});

test("an admin tracks a prospect until it says stop", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await logIn(page, "admin@demo.example");
  await expect(page).toHaveURL("/admin");
  // A search that finds nobody shows up for the admins.
  await page.request.get("/find?trade=driving-schools&place=humansdorp");

  const name = `Test Roofing ${Date.now()}`;
  await page.goto("/admin/prospects");
  await page.getByText("Add a business").click();
  await page.getByLabel("Business name").fill(name);
  await page.getByLabel("Phone number").fill(newPhone());
  await page.getByLabel("Trade").selectOption({ label: "Roofers" });
  await page.getByLabel("Town").selectOption({ label: "Despatch" });
  await page.getByLabel("Found on").fill(inDays(0));
  await page.getByRole("button", { name: "Add business" }).click();
  await expect(page.getByText("Choose the date of the next step")).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.getByLabel("Date of the next step").fill(inDays(0));
  await page.getByRole("button", { name: "Add business" }).click();
  const card = page.getByRole("listitem").filter({ hasText: name });
  await expect(card.getByText(/^Score \d+$/)).toBeVisible();
  await page.screenshot({ path: "screenshots/prospects-360.png", fullPage: true });

  await page.goto("/admin/overview");
  await expect(page.getByText(/follow-ups? due today/)).toBeVisible();
  await expect(page.getByText("Driving schools in Humansdorp")).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/overview-360.png", fullPage: true });

  await page.goto("/admin/prospects?due=1");
  await card.getByText(`Edit ${name}`).click();
  await card.getByLabel("Stage").selectOption({ label: "Do not contact" });
  await card.getByRole("button", { name: "Save changes" }).click();
  await expect(card).toHaveCount(0);
  await page.goto("/admin/prospects?stage=do_not_contact");
  await expect(card.getByText("This is permanent")).toBeVisible();
});
