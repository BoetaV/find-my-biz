import AxeBuilder from "@axe-core/playwright";
import { type Browser, expect, type Page, test } from "@playwright/test";

const password = process.env.SEED_DEMO_PASSWORD ?? "demo-password-1";

export async function logIn(page: Page, email: string, secret = password) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(secret);
  await page.getByRole("main").getByRole("button", { name: "Log in" }).click();
}

export async function expectAccessible(page: Page) {
  // Next puts the title in just after the page itself.
  await expect(page).toHaveTitle(/\S/);
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(violations).toEqual([]);
}

export async function expectNoOverflow(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, page.url()).toBe(0);
}

export const phone = { viewport: { width: 360, height: 800 } };

/** A new number each time, because bookings are limited per phone number. */
export const newPhone = () =>
  `083${Math.floor(Math.random() * 1e7)
    .toString()
    .padStart(7, "0")}`;

async function send(page: Page, method: string, path: string, data?: object) {
  const response = await page.request.fetch(`/api/v1${path}`, { method, data });
  expect(response.ok(), `${method} ${path}: ${response.status()}`).toBe(true);
  return response.status() === 204 ? null : response.json();
}

/** Ads only go out on money that is paid in. */
export const payIn = (admin: Page, businessId: string, cents = 100_000) =>
  send(admin, "POST", `/admin/businesses/${businessId}/ad-money`, {
    amount_cents: cents,
    note: "Paid in for a test",
  });

/** An ad that the owner approved, made through the API. */
export async function approvedAd(
  owner: Page,
  admin: Page,
  changes: { business_id: string; [key: string]: unknown },
) {
  await payIn(admin, changes.business_id);
  const ad = await send(admin, "POST", "/admin/campaigns", {
    channel: "facebook",
    message: "Tap dripping?",
    budget_cents: 50000,
    ...changes,
  });
  const { sent_at } = await send(admin, "POST", `/admin/campaigns/${ad.id}/send`);
  await send(owner, "POST", `/owner/campaigns/${ad.id}/answer`, { answer: "approved", sent_at });
  return ad as { id: string; code: string };
}

/** A signed-in owner whose business is live and open every day. Set up through the API. */
export async function liveBusiness(browser: Browser, changes: object = {}) {
  const owner = await (await browser.newContext(phone)).newPage();
  const admin = await (await browser.newContext()).newPage();
  const id = `${Date.now()}-${test.info().parallelIndex}`;
  await send(owner, "POST", "/auth/register", {
    name: "Test Owner",
    phone: "0821234567",
    email: `booking-${id}@example.com`,
    password: "a-long-password",
  });
  const business = await send(owner, "PUT", "/owner/business", {
    name: `Test Booking Plumbers ${id}`,
    whatsapp_phone: "0821234567",
    trades: ["plumbers"],
    areas: ["despatch"],
    services: [
      { name: "Fix a leak", price_type: "from", price_cents: 45000, duration_minutes: 90 },
      { name: "New geyser", price_type: "quote" },
    ],
    hours: [0, 1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, opens: "08:00", closes: "17:00" })),
    registrations: [],
    ...changes,
  });
  await send(owner, "POST", "/owner/business/submit");
  await logIn(admin, "admin@demo.example");
  await expect(admin).toHaveURL("/admin");
  const setStatus = (status: string, note = "") =>
    send(admin, "POST", `/admin/businesses/${business.id}/status`, { status, note });
  await setStatus("active");
  return {
    owner,
    admin,
    id: business.id as string,
    name: business.name as string,
    slug: business.slug as string,
    close: () => setStatus("suspended", "End of test"),
  };
}
