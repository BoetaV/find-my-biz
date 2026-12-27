import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, payIn } from "./helpers";

const inDays = (days: number) =>
  new Date(Date.now() + (days * 24 + 2) * 3_600_000).toISOString().slice(0, 10);

/** "2026-11" for the month before this one, in South African time. */
function lastMonth() {
  const [year = 0, month = 1] = inDays(0).split("-").map(Number);
  return new Date(Date.UTC(year, month - 2, 1)).toISOString().slice(0, 7);
}

test("an ad goes from draft to the owner's approval and into a report", async ({ browser }) => {
  test.setTimeout(90_000);
  const { owner, admin, id, slug, name, close } = await liveBusiness(browser);
  const title = `Leaks ${slug}`;

  await admin.goto("/admin/campaigns");
  await admin.getByText("New campaign").click();
  await admin.getByRole("button", { name: "Create draft" }).click();
  await expect(admin.getByText("Choose one from the list")).toBeVisible();
  await expectAccessible(admin);
  await admin.getByLabel("Business", { exact: true }).selectOption({ label: name });
  await admin.getByLabel("Name of the ad or post").fill(title);
  await admin.getByLabel("Budget in rand").fill("500");
  await admin.getByLabel("Text").fill("Tap dripping in Despatch? From R50.");
  // It started last month, so there is a finished month to report on.
  await admin.getByLabel("First day").fill(`${lastMonth()}-10`);
  await admin.getByLabel("Last day").fill(inDays(7));
  await admin.getByRole("button", { name: "Create draft" }).click();
  await expect(admin.getByRole("heading", { name: title })).toBeVisible();
  await expect(admin.getByText("The links appear here once the owner approves")).toBeVisible();
  const adPage = admin.url();
  await admin.getByRole("button", { name: "Send to the owner" }).click();
  await expect(admin.getByText("has R0.00 paid in and free for ads")).toBeVisible();
  await payIn(admin, id);
  await admin.getByRole("button", { name: "Send to the owner" }).click();
  await expect(admin.getByText("Waiting for the owner").filter({ visible: true })).toBeVisible();

  // The owner finds a mistake first, and approves the corrected version.
  await owner.goto("/dashboard");
  await owner.getByRole("link", { name: "1 ad or post to check" }).click();
  await expect(owner.getByText("Budget: R500.00")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/ads-360.png", fullPage: true });
  await owner.getByRole("button", { name: "Ask for changes" }).click();
  await owner.getByRole("button", { name: "Send" }).click();
  await expect(owner.getByText("Write one sentence")).toBeVisible();
  await owner.getByLabel("What should we change?").fill("The price is R450");
  await owner.getByRole("button", { name: "Send" }).click();
  await expect(owner.getByText("We are changing it")).toBeVisible();

  await admin.goto("/admin/campaigns?status=changes");
  await admin.getByRole("link", { name: title }).click();
  await expect(admin.getByText("The owner wrote: The price is R450")).toBeVisible();
  await admin.getByLabel("Text").fill("Tap dripping in Despatch? From R450.");
  await admin.getByRole("button", { name: "Save changes" }).click();
  await admin.getByRole("button", { name: "Send to the owner" }).click();
  await expect(admin.getByText("Waiting for the owner").filter({ visible: true })).toBeVisible();
  await owner.reload();
  await expect(owner.getByText("From R450.")).toBeVisible();
  await owner.getByRole("button", { name: "Approve" }).click();
  await expect(owner.getByText("Running now")).toBeVisible();

  // Now it can run: the links are there, and the figures of last month go in.
  await admin.goto(adPage);
  await expect(admin.getByText(`/b/${slug}?c=`)).toBeVisible();
  await admin.getByLabel("Month").selectOption(`${lastMonth()}-01`);
  await admin.getByLabel("Spent, in rand").fill("199,99");
  await admin.getByLabel("People reached").fill("1 200");
  await admin.getByLabel("Link clicks").fill("40");
  await admin.getByRole("button", { name: "Save figures" }).click();
  await expect(
    admin.getByText(/spent R199\.99, 1\s200 people reached, 40 link clicks/),
  ).toBeVisible();
  await admin.setViewportSize({ width: 360, height: 800 });
  await expectAccessible(admin);
  await expectNoOverflow(admin);
  await admin.screenshot({ path: "screenshots/campaign-360.png", fullPage: true });

  await admin.goto(`/admin/calendar?month=${lastMonth()}`);
  await expect(admin.getByRole("link", { name: title }).first()).toBeVisible();
  await expect(admin.getByText(`${name}: 1 ad, 0 posts`).first()).toBeVisible();
  await expectAccessible(admin);
  await expectNoOverflow(admin);
  await admin.screenshot({ path: "screenshots/calendar-360.png", fullPage: true });

  await admin.goto("/admin/overview");
  await admin.getByRole("link", { name: /reports? to finish/ }).click();
  await admin.getByRole("link", { name }).click();
  await expect(admin.getByText("Spent R199.99. No confirmed bookings")).toBeVisible();
  await admin.getByRole("button", { name: "Publish and email the owner" }).click();
  await expect(admin.getByText("Write one sentence").first()).toBeVisible();
  await admin.getByLabel("What worked?").fill("Few people tapped, but 1200 saw it.");
  await admin.getByLabel("What changes next month?").fill("We try a photo of a finished job.");
  await expectAccessible(admin);
  await expectNoOverflow(admin);
  await admin.getByRole("button", { name: "Publish and email the owner" }).click();
  await expect(admin.getByText("The owner can see this report")).toBeVisible();

  await owner.goto("/dashboard/reports");
  await owner.getByRole("list").getByRole("link").click();
  await expect(owner.getByText("We try a photo of a finished job.")).toBeVisible();
  await expect(owner.getByText(/1\s200 people reached/)).toBeVisible();
  await expect(owner.getByText("Spent R199.99. No confirmed bookings")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  await owner.screenshot({ path: "screenshots/report-360.png", fullPage: true });
  await close();
});
