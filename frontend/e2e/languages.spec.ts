import { expect, test } from "@playwright/test";
import { expectAccessible, expectNoOverflow, liveBusiness, newPhone, phone } from "./helpers";

// These need PREVIEW_LANGUAGES=true, as in .env.example, until the translations are checked.

test("a customer searches and books in isiXhosa", async ({ browser }) => {
  test.setTimeout(90_000);
  const { slug, name, close } = await liveBusiness(browser);
  const page = await (await browser.newContext(phone)).newPage();
  const problems: string[] = [];
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  page.on("pageerror", (error) => problems.push(error.message));

  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "en-ZA");
  await page.getByRole("link", { name: "isiXhosa" }).click();
  await expect(page).toHaveURL("/xh");
  await expect(page.locator("html")).toHaveAttribute("lang", "xh-ZA");
  await expect(page.getByText("Le nguqulelo isalungiswa.")).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/home-xh-360.png", fullPage: true });

  await page.getByLabel("Udinga ntoni?").selectOption({ label: "Abatywini bemibhobho" });
  await page.getByLabel("Uphi?").fill("Despatch");
  await page.getByRole("button", { name: "Khangela", exact: true }).click();
  await expect(page).toHaveURL("/xh/plumbers/despatch");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Abatywini bemibhobho: Despatch",
  );
  await expectNoOverflow(page);

  await page.goto(`/xh/b/${slug}`);
  await expect(page.getByRole("link", { name: `WhatsApp ${name}` })).toHaveAttribute(
    "href",
    `/w/${slug}?l=xh`,
  );
  await page.getByRole("link", { name: `Bhukisha: ${name}` }).click();
  await expect(page).toHaveURL(`/xh/b/${slug}/book`);
  await page.getByRole("button", { name: "Fix a leak" }).click();
  const days = page.getByRole("group", { name: "Khetha usuku" }).getByRole("button");
  await expect(days.first()).toHaveText(/^(Mvu|Bin|Tha|Sin|Hla|Mgq|Caw) \d/);
  await days.nth(2).click();
  await page.getByRole("button", { name: "10:00" }).click();
  await page.getByRole("button", { name: "Jonga isicelo sakho" }).click();
  await expect(page.getByText("Faka igama lakho")).toBeVisible();
  await page.getByLabel("Igama lakho").fill("Sipho Customer");
  await page.getByLabel("Inombolo yeselfowuni").fill(newPhone());
  await page.getByLabel("Ihlomela okanye idolophu").fill("Despatch");
  await expectAccessible(page);
  await expectNoOverflow(page);
  await page.screenshot({ path: "screenshots/book-xh-360.png", fullPage: true });
  await page.getByRole("button", { name: "Jonga isicelo sakho" }).click();
  await page.getByRole("button", { name: "Thumela isicelo" }).click();
  await expect(page.getByRole("heading", { name: "Isicelo sithunyelwe" })).toBeVisible();
  expect(new URL(page.url()).pathname).toMatch(/^\/xh\/booking\//);
  // The private address stays private in every language.
  const answer = await page.request.get(page.url());
  expect(answer.headers()["referrer-policy"]).toBe("no-referrer");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Rhoxisa ukubhukisha" }).click();
  await page.getByRole("button", { name: "Ewe, kurhoxise" }).click();
  await expect(page.getByRole("heading", { name: "Ukubhukisha kurhoxisiwe" })).toBeVisible();
  expect(problems).toEqual([]);
  await close();
});

test("addresses, search engines and the dashboard keep to their language", async ({ page }) => {
  const get = (path: string) => page.request.get(path, { maxRedirects: 0 });
  const draft = await get("/af/pricing");
  expect(draft.headers()["x-robots-tag"]).toContain("noindex");
  expect(await draft.text()).toContain('lang="af-ZA"');
  const english = await get("/pricing");
  expect(english.headers()["x-robots-tag"]).toBeUndefined();
  // Shared links show a picture in every language.
  for (const path of ["/", "/xh", "/af/pricing"]) {
    const html = await (await get(path)).text();
    expect(html, path).toMatch(/property="og:image" content="[^"]+\/opengraph-image"/);
  }
  expect((await get("/opengraph-image")).headers()["content-type"]).toBe("image/png");
  // Languages that are not checked yet are not announced.
  expect(await english.text()).not.toContain('rel="alternate"');
  expect(await (await get("/sitemap.xml")).text()).not.toMatch(/\/(xh|af)\//);

  for (const [from, to] of [
    ["/en/pricing?x=1", "/pricing?x=1"],
    ["/en", "/"],
    ["/xh/dashboard/leads", "/dashboard/leads"],
    ["/af/admin", "/admin"],
  ] as const) {
    const moved = await get(from);
    expect(moved.status(), from).toBe(307);
    const target = new URL(moved.headers()["location"] ?? "", moved.url());
    expect(target.href).toBe(new URL(to, moved.url()).href);
  }

  await page.goto("/af/no/such/page/here");
  await expect(page.getByText("Ons kon nie daardie bladsy vind nie")).toBeVisible();
  await page.goto("/af/login");
  await page.getByRole("main").getByRole("button", { name: "Meld aan" }).click();
  await expect(page.getByText("Tik jou wagwoord in")).toBeVisible();
  await page.getByRole("link", { name: "English" }).click();
  await expect(page).toHaveURL("/login");
});
