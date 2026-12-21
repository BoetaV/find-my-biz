import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, newPhone, phone } from "./helpers";

/** Nobody can book in the past, so a test moves its own booking there. */
function moveToPast(businessId: string) {
  expect(businessId).toMatch(/^[0-9a-f-]{36}$/);
  const sql =
    "UPDATE bookings SET during = tstzrange(now() - interval '3 hours', now() - interval '2 hours')" +
    ` WHERE business_id = '${businessId}'`;
  execFileSync("docker", ["compose", "exec", "-T", "db", "psql", "-U", "khangela", "-qc", sql], {
    stdio: ["ignore", "pipe", "pipe"],
  });
}

test("a customer reviews a finished job, the owner answers, an admin hides it", async ({
  browser,
}) => {
  test.setTimeout(90_000);
  const { owner, admin, id, name, slug, close } = await liveBusiness(browser);
  const customer = await (await browser.newContext(phone)).newPage();
  const { services } = await (await customer.request.get(`/api/v1/businesses/${slug}`)).json();
  const slots = await customer.request.get(`/api/v1/businesses/${slug}/slots`, {
    params: { service_id: services[0].id },
  });
  const days: { starts: string[] }[] = await slots.json();
  const booked = await customer.request.post(`/api/v1/businesses/${slug}/bookings`, {
    data: {
      service_id: services[0].id,
      starts_at: days[2].starts[0],
      name: "Sipho Customer",
      phone: newPhone(),
      suburb: "Despatch",
    },
  });
  const { manage_token: token } = await booked.json();

  await owner.goto("/dashboard/bookings");
  await owner.getByRole("button", { name: "Confirm" }).click();
  await expect(owner.getByText("tell them on WhatsApp")).toBeVisible();
  moveToPast(id);
  await customer.goto(`/booking/${token}`);
  await expect(customer.getByRole("heading", { name: "Booking confirmed" })).toBeVisible();
  await expect(customer.getByRole("heading", { name: "How did it go?" })).toHaveCount(0);

  await owner.goto("/dashboard/bookings?view=unfinished");
  await owner.getByRole("button", { name: "Job done" }).click();
  await expect(owner.getByText("Marked as done.")).toBeVisible();

  await customer.reload();
  await expect(customer.getByRole("heading", { name: "How did it go?" })).toBeVisible();
  await customer.getByRole("button", { name: "Publish review" }).click();
  await expect(customer.getByText("Choose a rating from 1 to 5")).toBeVisible();
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/review-form-360.png", fullPage: true });
  await customer.getByLabel("2 – Bad").check();
  await customer.getByLabel("What should other people know?").fill("<i>Came</i> an hour late");
  await customer.getByRole("button", { name: "Publish review" }).click();
  await expect(customer.getByRole("button", { name: "Change review" })).toBeVisible();
  await expect(customer.getByText("<i>Came</i> an hour late")).toBeVisible();
  await expectAccessible(customer);

  await owner.goto("/dashboard/reviews");
  await expect(owner.getByText("<i>Came</i> an hour late")).toBeVisible();
  await owner.getByRole("button", { name: "Answer" }).click();
  await owner.getByLabel("Your answer").fill("Sorry, the road was closed.");
  await owner.getByRole("button", { name: "Publish answer" }).click();
  await expect(owner.getByText("Sorry, the road was closed.")).toBeVisible();
  await owner.getByRole("button", { name: "Report a problem" }).click();
  await owner.getByLabel("What is wrong with this review?").fill("I do not agree");
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.getByRole("button", { name: "Send report" }).click();
  await expect(owner.getByText("Until then it stays public")).toBeVisible();
  await owner.screenshot({ path: "screenshots/owner-reviews-360.png", fullPage: true });

  const profile = customer.getByRole("article");
  await customer.goto(`/b/${slug}`);
  await expect(profile.getByText("2.0 out of 5 (1 review)").first()).toBeVisible();
  await expect(profile.getByText("Sorry, the road was closed.")).toBeVisible();
  await expect(profile.getByText("Sipho,")).toBeVisible();
  await expect(profile.getByText("Sipho Customer")).toHaveCount(0);
  expect(await customer.content()).toContain('"@type":"AggregateRating"');
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/profile-reviews-360.png", fullPage: true });

  await admin.goto("/admin/reviews");
  const item = admin.getByRole("listitem").filter({ hasText: name });
  await expect(item.getByText("The owner says: “I do not agree”")).toBeVisible();
  await expectAccessible(admin);
  await admin.screenshot({ path: "screenshots/admin-reviews.png", fullPage: true });
  await item.getByRole("button", { name: "Hide: not a real job" }).click();
  await expect(item).toHaveCount(0);
  await customer.reload();
  await expect(profile.getByText("No reviews yet.")).toBeVisible();
  await customer.goto(`/booking/${token}`);
  await expect(customer.getByText("does not seem to be about a real job")).toBeVisible();
  await expect(customer.getByRole("button", { name: "Change review" })).toHaveCount(0);
  await close();
});
