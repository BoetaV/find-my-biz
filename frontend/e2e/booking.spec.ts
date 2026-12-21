import { expect, type Browser, type Page, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, logIn } from "./helpers";

const phone = { viewport: { width: 360, height: 800 } };

/** A new number each time, because bookings are limited per phone number. */
const newPhone = () => `083${Math.floor(Math.random() * 1e7).toString().padStart(7, "0")}`;

/** A signed-in owner whose business is live and open every day. Set up through the API. */
async function liveBusiness(browser: Browser) {
  const owner = await (await browser.newContext(phone)).newPage();
  const admin = await (await browser.newContext()).newPage();
  const id = `${Date.now()}-${test.info().parallelIndex}`;
  const send = async (page: Page, method: string, path: string, data?: object) => {
    const response = await page.request.fetch(`/api/v1${path}`, { method, data });
    expect(response.ok(), `${method} ${path}: ${response.status()}`).toBe(true);
    return response.json();
  };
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
  });
  await send(owner, "POST", "/owner/business/submit");
  await logIn(admin, "admin@demo.example");
  await expect(admin).toHaveURL("/admin");
  const setStatus = (status: string, note = "") =>
    send(admin, "POST", `/admin/businesses/${business.id}/status`, { status, note });
  await setStatus("active");
  return { owner, slug: business.slug as string, close: () => setStatus("suspended", "End of test") };
}

/** Goes through the steps up to the check. The second day always has all its times free. */
async function fillBooking(page: Page, slug: string, name: string, time: string) {
  await page.goto(`/b/${slug}/book`);
  await page.getByRole("button", { name: "Fix a leak" }).click();
  await page.getByRole("group", { name: "Choose a day" }).getByRole("button").nth(2).click();
  await page.getByRole("button", { name: time }).click();
  await page.getByLabel("Your name").fill(name);
  await page.getByLabel("Cellphone number").fill(newPhone());
  await page.getByLabel("Suburb or town").fill("Despatch");
  await page.getByRole("button", { name: "Check your request" }).click();
  await expect(page.getByRole("heading", { name: "Check and send" })).toBeVisible();
}

test("a customer books, the owner confirms, the customer cancels", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, slug, close } = await liveBusiness(browser);
  const customer = await (await browser.newContext(phone)).newPage();
  const number = newPhone();

  await customer.goto(`/b/${slug}`);
  const book = customer.getByRole("link", { name: /^Book Test Booking/ });
  await expect(book).toBeInViewport();
  await expect(customer.getByRole("link", { name: /^WhatsApp Test/ })).toBeInViewport();
  await customer.screenshot({ path: "screenshots/profile-book-360.png" });
  await book.click();

  await customer.getByRole("button", { name: "Fix a leak" }).click();
  await expect(customer.getByRole("heading", { name: "When?" })).toBeFocused();
  const days = customer.getByRole("group", { name: "Choose a day" }).getByRole("button");
  await days.nth(1).click();
  await expect(customer.getByRole("button", { name: "15:30" })).toBeVisible();
  // 90 minutes no longer fit before closing time.
  await expect(customer.getByRole("button", { name: "16:00" })).toHaveCount(0);
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/book-time-360.png", fullPage: true });
  await customer.getByRole("button", { name: "09:00" }).click();

  await customer.getByRole("button", { name: "Check your request" }).click();
  await expect(customer.getByText("Enter your name")).toBeVisible();
  await customer.getByLabel("Your name").fill("Sipho Customer");
  await customer.getByLabel("Cellphone number").fill(number);
  await customer.getByLabel("Suburb or town").fill("Despatch");
  await customer.getByLabel("What is the problem?").fill("<b>Kitchen</b> tap leaks");
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/book-details-360.png", fullPage: true });

  // The phone's back button goes one step back and keeps what was typed.
  await customer.goBack();
  await expect(customer.getByRole("heading", { name: "When?" })).toBeVisible();
  await customer.goForward();
  await expect(customer.getByLabel("Your name")).toHaveValue("Sipho Customer");

  await customer.getByRole("button", { name: "Check your request" }).click();
  await expect(customer.getByText("still needs to confirm the time")).toBeVisible();
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/book-confirm-360.png", fullPage: true });
  await customer.getByRole("button", { name: "Send request" }).click();
  await expect(customer.getByRole("heading", { name: "Request sent" })).toBeVisible();
  await expect(customer.getByText("<b>Kitchen</b> tap leaks")).toBeVisible();
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/booking-360.png", fullPage: true });
  const page = await customer.request.get(customer.url());
  expect(page.headers()["referrer-policy"]).toBe("no-referrer");
  expect(await page.text()).toContain('content="noindex, nofollow"');

  await owner.goto("/dashboard");
  await expect(owner.getByText("1 request needs an answer")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/dashboard-bookings-360.png" });
  await owner.getByRole("link", { name: "1 request needs an answer" }).click();
  await expect(owner.getByText("Sipho Customer")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/bookings-360.png", fullPage: true });
  await owner.getByRole("button", { name: "Confirm" }).click();
  await expect(owner.getByText("tell them on WhatsApp")).toBeVisible();
  await expect(owner.getByRole("link", { name: "WhatsApp customer" })).toHaveAttribute(
    "href",
    new RegExp(`^https://wa\\.me/27${number.slice(1)}\\?text=.*confirms`),
  );

  await customer.reload();
  await expect(customer.getByRole("heading", { name: "Booking confirmed" })).toBeVisible();
  await customer.getByRole("button", { name: "Cancel booking" }).click();
  await customer.getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(customer.getByRole("heading", { name: "Booking cancelled" })).toBeVisible();
  await owner.getByRole("link", { name: "History" }).click();
  await expect(owner.getByText("Cancelled", { exact: true })).toBeVisible();
  await close();
});

test("two customers want the same time, and only one gets it", async ({ browser }) => {
  test.setTimeout(60_000);
  const { owner, slug, close } = await liveBusiness(browser);
  const first = await (await browser.newContext(phone)).newPage();
  const second = await (await browser.newContext(phone)).newPage();
  await Promise.all([
    fillBooking(first, slug, "First Customer", "10:00"),
    fillBooking(second, slug, "Second Customer", "10:30"),
  ]);
  await first.getByRole("button", { name: "Send request" }).click();
  await expect(first.getByRole("heading", { name: "Request sent" })).toBeVisible();
  await second.getByRole("button", { name: "Send request" }).click();
  await expect(second.getByText("no longer free")).toBeVisible();
  await second.getByRole("button", { name: "Change time" }).click();
  const days = second.getByRole("group", { name: "Choose a day" }).getByRole("button");
  await days.nth(2).click();
  await expect(second.getByRole("button", { name: "11:30" })).toBeVisible();
  await expect(second.getByRole("button", { name: "10:30" })).toHaveCount(0);
  await second.getByRole("button", { name: "11:30" }).click();
  await second.getByRole("button", { name: "Send request" }).click();
  await expect(second.getByRole("heading", { name: "Request sent" })).toBeVisible();

  // Time off is entered in South African time and warns about bookings already made.
  await owner.goto("/dashboard/time-off");
  await owner.getByRole("button", { name: "Add time off" }).click();
  await expect(owner.getByText("Choose a start, and an end")).toBeVisible();
  const day = (offset: number) =>
    new Date(Date.now() + (offset * 24 + 2) * 3_600_000).toISOString().slice(0, 10);
  await owner.getByLabel("From").fill(`${day(1)}T00:00`);
  await owner.getByLabel("Until").fill(`${day(5)}T12:00`);
  await owner.getByRole("button", { name: "Add time off" }).click();
  await expect(owner.getByText("2 bookings are already in this time")).toBeVisible();
  await expect(owner.getByText(/, 00:00 to .*, 12:00/)).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/time-off-360.png", fullPage: true });
  await owner.getByRole("button", { name: /^Remove/ }).click();
  await expect(owner.getByText("No time off planned.")).toBeVisible();
  await close();
});

test("a wrong booking link shows nothing", async ({ request }) => {
  for (const token of ["short", "x".repeat(43)]) {
    const html = await (await request.get(`/booking/${token}`)).text();
    expect(html).toContain("We could not find that page");
  }
  expect(await (await request.get("/robots.txt")).text()).toContain("Disallow: /booking");
});
