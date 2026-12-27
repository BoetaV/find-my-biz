import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, logIn } from "./helpers";

for (const width of [360, 768, 1280]) {
  test(`public pages fit and are accessible at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const path of [
      "/",
      "/login",
      "/register",
      "/forgot-password",
      "/reset-password",
      "/pricing",
      "/privacy",
      "/terms",
      "/contact",
      "/plumbers/gqeberha",
      "/b/demo-algoa-plumbing",
    ]) {
      await page.goto(path);
      if (path === "/")
        await expect(page.getByText("Plumbers, Electricians, Builders")).toBeVisible();
      await expectNoOverflow(page);
      await expectAccessible(page);
      await page.screenshot({
        path: `screenshots/${path.slice(1).replaceAll("/", "-") || "home"}-${width}.png`,
        fullPage: true,
      });
    }
  });
}

test("a new owner signs up, sees their dashboard and logs out", async ({ page }) => {
  await page.goto("/register");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Enter your name")).toBeVisible();
  await expect(page.getByLabel("Your name")).toBeFocused();

  await page.getByLabel("Your name").fill("Demo Signup");
  await page.getByLabel("Cellphone number").fill("082 123 4567");
  await page.getByLabel("Email").fill(`e2e-${Date.now()}@demo.example`);
  await page.getByLabel("Password").fill("a-long-password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Hello, Demo Signup")).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/login");
  await page.goto("/dashboard");
  await expect(page).toHaveURL("/login");
});

test("an owner sees their own business and not the admin area", async ({ page }) => {
  await logIn(page, "owner1@demo.example");
  await expect(page.getByRole("heading", { name: "Demo Algoa Plumbing" })).toBeVisible();
  await expect(page.getByText("Demo Kariega Electrical")).toHaveCount(0);
  await page.goto("/admin");
  await expect(page).toHaveURL("/dashboard");
});

test("an admin sees every business, marked as demo", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await logIn(page, "admin@demo.example");
  for (const name of ["Demo Algoa Plumbing", "Demo Kariega Electrical", "Demo Bay Painters"]) {
    const card = page.getByRole("article").filter({ hasText: name });
    await expect(card.getByText("Demo", { exact: true })).toBeVisible();
  }
  await expectAccessible(page);
  await page.screenshot({ path: "screenshots/admin-360.png", fullPage: true });
});

test("a failed login keeps the email and explains the problem", async ({ page }) => {
  const email = `nobody-${Date.now()}@demo.example`;
  await logIn(page, email, "wrong-password");
  await expect(page.getByText("Email or password is incorrect")).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveValue(email);
});

test("the privacy notice, terms and contact page are one tap away", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/xh/register");
  await expect(page.getByRole("main").getByRole("link")).toHaveCount(3);
  for (const [path, heading] of [
    ["/xh/privacy", "Isaziso sabucala"],
    ["/xh/terms", "Imiqathango yokusebenzisa"],
    ["/xh/contact", "Qhagamshelana nathi"],
  ] as const) {
    await page.getByRole("contentinfo").getByRole("link", { name: heading }).click();
    await expect(page).toHaveURL(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    // A draft is marked, and hidden from search engines.
    await expect(page.getByText("Luyilo.").filter({ visible: true })).toHaveCount(1);
    await expectAccessible(page);
    await expectNoOverflow(page);
  }
  for (const path of ["/privacy", "/terms", "/contact"]) {
    expect(await (await page.request.get(path)).text()).toContain('content="noindex, follow"');
  }
});

test("a forgotten password can be replaced through a link", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("link", { name: "Forgot your password?" }).click();
  await expect(page.getByRole("heading", { name: "Forgot your password?" })).toBeVisible();
  await page.getByRole("textbox", { name: "Email" }).fill(`nobody-${Date.now()}@example.com`);
  await page.getByRole("button", { name: "Send the link" }).click();
  // The same answer for every address.
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();

  await page.goto("/reset-password#an-old-link-that-was-used");
  await page.getByLabel("New password").fill("a-brand-new-password");
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByText("This link no longer works. Ask for a new one.")).toBeVisible();
  await page.getByRole("link", { name: "Ask for a new link" }).click();
  await expect(page).toHaveURL("/forgot-password");
});
