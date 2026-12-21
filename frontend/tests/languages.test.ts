import { readFileSync } from "node:fs";
import { join } from "node:path";
import { createTranslator } from "next-intl";
import { describe, expect, it } from "vitest";
import { API_SENTENCES } from "@/lib/api-message";
import { makeDates } from "@/lib/dates";
import { isLanguage, languageOf, LANGUAGES, LOCALES, pathIn, splitPath } from "@/lib/languages";
import { serviceName } from "@/lib/service-names";
import { tradeName } from "@/lib/trade-names";
import af from "@/messages/af.json";
import en from "@/messages/en.json";
import services from "@/messages/services.json";
import trades from "@/messages/trades.json";
import xh from "@/messages/xh.json";

/** { Book: { title: "x" } } to { "Book.title": "x" } */
function flat(value: object, prefix = ""): Record<string, string> {
  return Object.fromEntries(
    Object.entries(value).flatMap(([key, item]) =>
      typeof item === "string"
        ? [[prefix + key, item]]
        : Object.entries(flat(item as object, `${prefix}${key}.`)),
    ),
  );
}
const english = flat(en);
const slots = (text: string) => [...new Set(text.match(/\{\w+(?=[},])/g))].sort();
/** Shared with the dashboard, which is in English, so only a few of these are translated. */
const PARTLY = ["Reviews", "Status"];

describe.each([
  ["xh", xh],
  ["af", af],
])("%s", (_, file) => {
  const texts = flat(file);

  it("has every text of the public pages, and nothing that no longer exists", () => {
    const parts = Object.keys(file).filter((part) => !PARTLY.includes(part));
    const wanted = Object.keys(english).filter((key) => parts.includes(key.split(".")[0] ?? ""));
    expect(Object.keys(texts).filter((key) => !(key in english))).toEqual([]);
    expect(wanted.filter((key) => !texts[key]?.trim())).toEqual([]);
  });

  it("fills in the same names, prices and dates as English", () => {
    for (const [key, text] of Object.entries(texts)) {
      expect(slots(text), key).toEqual(slots(english[key] ?? ""));
    }
  });
});

it("translates the same parts into both languages", () =>
  expect(Object.keys(flat(xh)).sort()).toEqual(Object.keys(flat(af)).sort()));

it("has a name for each trade, and keeps the English one for a new trade", () => {
  for (const [slug, names] of Object.entries(trades)) {
    expect(names.xh && names.af, slug).toBeTruthy();
  }
  expect(tradeName("af", { slug: "plumbers", name: "Plumbers" })).toBe("Loodgieters");
  expect(tradeName("en", { slug: "plumbers", name: "Plumbers" })).toBe("Plumbers");
  expect(tradeName("xh", { slug: "new-trade", name: "New trade" })).toBe("New trade");
});

it("has a name for each listed service, and leaves what an owner typed alone", () => {
  const file = join(import.meta.dirname, "../../backend/app/service_lists.json");
  const lists = JSON.parse(readFileSync(file, "utf8")) as Record<string, string[]>;
  const wanted = [...new Set([...Object.values(lists).flat(), en.Book.other])].sort();
  expect(Object.keys(services).sort()).toEqual(wanted);
  for (const [name, names] of Object.entries(services)) {
    expect(names.xh && names.af, name).toBeTruthy();
  }
  expect(serviceName("af", "Repair leak")).toBe("Herstel lek");
  expect(serviceName("en", "Repair leak")).toBe("Repair leak");
  expect(serviceName("xh", "My own job")).toBe("My own job");
});

it("recognises the sentences that the API really sends", () => {
  const code = ["services/bookings.py", "services/reviews.py", "main.py"]
    .map((file) => readFileSync(join(import.meta.dirname, "../../backend/app", file), "utf8"))
    .join("\n");
  for (const [key, sentence] of Object.entries(API_SENTENCES)) {
    expect(code).toContain(sentence);
    expect(english[`ApiErrors.${key}`]).toBe(sentence);
  }
});

it.each([
  ["en-ZA", en, "Tuesday 22 December", "Tue 22 Dec", "22 December 2026"],
  ["af-ZA", { ...en, ...af }, "Dinsdag 22 Desember", "Di 22 Des", "22 Desember 2026"],
  ["xh-ZA", { ...en, ...xh }, "Lwesibini 22 Disemba", "Bin 22 Dis", "22 Disemba 2026"],
] as const)("writes dates in %s, in South African time", (locale, messages, day, short, date) => {
  const dates = makeDates(
    createTranslator({ locale, messages: messages as typeof en, namespace: "Dates" }),
  );
  const lateEvening = "2026-12-21T22:30:00Z";
  expect([dates.day(lateEvening), dates.dayShort(lateEvening)]).toEqual([day, short]);
  expect([dates.date(lateEvening), dates.date("2026-12-22")]).toEqual([date, date]);
});

it("writes large numbers the South African way in every language", () => {
  for (const language of LOCALES) {
    const { tag } = LANGUAGES[language];
    expect(languageOf(tag)).toBe(language);
    const t = createTranslator({ locale: tag, messages: en, namespace: "Campaigns" });
    expect(t("reachPart", { count: 1200 })).toMatch(/^1\s200 /);
  }
});

it("moves an address between languages", () => {
  expect(splitPath("/xh/b/x")).toEqual({ language: "xh", rest: "/b/x" });
  expect(splitPath("/af")).toEqual({ language: "af", rest: "/" });
  expect(splitPath("/plumbers/gqeberha")).toEqual({ language: null, rest: "/plumbers/gqeberha" });
  expect(pathIn("xh", "/")).toBe("/xh");
  expect(pathIn("xh", "/pricing")).toBe("/xh/pricing");
  expect(pathIn("en", "/pricing")).toBe("/pricing");
  expect(["toString", "XH", "", null].some(isLanguage)).toBe(false);
});
