import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, newPhone, phone } from "./helpers";

/** A small blue picture with a clear corner, made in the browser. */
async function picture(page: import("@playwright/test").Page) {
  const data = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 400;
    canvas.height = 200;
    const context = canvas.getContext("2d");
    if (context) {
      context.fillStyle = "#1438a6";
      context.fillRect(0, 0, 300, 200);
    }
    return canvas.toDataURL("image/png").split(",")[1] ?? "";
  });
  return { name: "logo.png", mimeType: "image/png", buffer: Buffer.from(data, "base64") };
}

test("an owner adds a logo, a picture and a price per hour, and shares tracked links", async ({
  browser,
}) => {
  test.setTimeout(90_000);
  const shop = await liveBusiness(browser, { name: `Test Cooling ${Date.now()}` });
  const { owner } = shop;

  await owner.goto("/dashboard/profile");
  const leak = owner.getByRole("group", { name: "Service 1" });
  await leak.getByLabel("This is what I charge for one hour").check();
  await leak.getByLabel(/Show this one large/).check();
  await owner.getByRole("group", { name: "Service 2" }).getByLabel(/Show this one large/).check();
  await expect(leak.getByLabel(/Show this one large/)).not.toBeChecked();
  await leak.getByLabel(/Show this one large/).check();
  await owner.getByRole("button", { name: "Save profile" }).click();
  await expect(owner).toHaveURL("/dashboard");

  await owner.getByLabel("Add picture: Your logo").setInputFiles(await picture(owner));
  await expect(owner.getByLabel("Replace picture: Your logo")).toBeAttached();
  await owner.getByLabel("Add picture: Picture of: Fix a leak").setInputFiles(await picture(owner));
  await expect(owner.getByLabel("Replace picture: Picture of: Fix a leak")).toBeAttached();
  await expectAccessible(owner);
  await expectNoOverflow(owner);

  await owner.getByRole("link", { name: "Your links and QR code" }).click();
  await expect(owner.getByRole("heading", { name: "Facebook page" })).toBeVisible();
  await expect(owner.getByAltText("QR code that opens your page")).toBeVisible();
  await expectAccessible(owner);
  await expectNoOverflow(owner);
  const facebook = owner.getByRole("listitem").filter({ hasText: "Facebook page" });
  const address = new URL((await facebook.locator("code").first().textContent()) ?? "");
  expect(address.pathname).toBe(`/b/${shop.slug}`);

  // A customer opens the link from Facebook on a phone, and books.
  const customer = await (await browser.newContext(phone)).newPage();
  await customer.goto(address.pathname + address.search);
  await expect(customer.getByRole("heading", { level: 1 }).getByAltText(shop.name)).toBeVisible();
  await expect(customer.getByText("from R450.00 an hour")).toBeVisible();
  await expectAccessible(customer);
  await expectNoOverflow(customer);
  await customer.screenshot({ path: "screenshots/profile-brand-360.png", fullPage: true });
  const preview = customer.locator('meta[property="og:image"]').first();
  await expect(preview).toHaveAttribute("content", new RegExp(`/${shop.slug}/share-image$`));
  await customer.getByRole("link", { name: "Book: Fix a leak" }).click();
  await customer.getByRole("group", { name: "Choose a day" }).getByRole("button").nth(1).click();
  await customer.getByRole("group", { name: /Free times/ }).getByRole("button").first().click();
  await customer.getByLabel("Your name").fill("Thandi");
  await customer.getByLabel("Cellphone number").fill(newPhone());
  await customer.getByLabel("Suburb or town").fill("Despatch");
  await customer.getByRole("button", { name: "Check your request" }).click();
  await customer.getByRole("button", { name: "Send request" }).click();
  await expect(customer.getByRole("heading", { name: "Request sent" })).toBeVisible();
  // One tap sends the same request to the owner's own WhatsApp.
  const chat = await customer
    .getByRole("link", { name: `WhatsApp ${shop.name}` })
    .getAttribute("href");
  expect(decodeURIComponent(chat ?? "")).toMatch(/booking request on Khangela: Fix a leak, .* Ref: /);

  // The WhatsApp link opens a chat with the reference of the place it was shared in.
  const tap = await customer.request.get(`/w/${shop.slug}${address.search}`, { maxRedirects: 0 });
  const code = address.searchParams.get("c");
  expect(decodeURIComponent(tap.headers().location ?? "")).toContain(`Ref: ${code}`);

  // The owner sees which link it came from.
  await owner.goto("/dashboard/leads");
  await expect(owner.getByText("Source: Facebook")).toBeVisible();
  await owner.goto("/dashboard/links");
  await expect(
    owner.getByText("1 page view, 1 WhatsApp tap, 1 booking form opened, 1 lead, 0 confirmed bookings"),
  ).toBeVisible();
  await shop.close();
});
