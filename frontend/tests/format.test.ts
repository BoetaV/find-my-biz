import { expect, it } from "vitest";
import {
  centsToInput,
  formatDay,
  formatDayShort,
  formatRand,
  formatTime,
  localInputToIso,
  parseRand,
  safeJson,
  whatsappLink,
} from "@/lib/format";

it.each([
  [125000, "R1\u00a0250.00"],
  [5, "R0.05"],
  [45050, "R450.50"],
  [123456789, "R1\u00a0234\u00a0567.89"],
])("formats %i cents", (cents, text) => expect(formatRand(cents)).toBe(text));

it.each([
  ["450", 45000],
  ["R1 250", 125000],
  ["450,5", 45050],
  ["19.99", 1999],
  ["", null],
  ["-5", null],
  ["1.234", null],
  ["abc", null],
])("parses %s", (text, cents) => expect(parseRand(text)).toBe(cents));

it.each([1, 99, 1999, 45000, 45050])("%i cents survives the form", (cents) =>
  expect(parseRand(centsToInput(cents))).toBe(cents),
);

it("builds a WhatsApp link from the number only", () =>
  expect(whatsappLink("+27821234567", "Hi & hello")).toBe(
    "https://wa.me/27821234567?text=Hi%20%26%20hello",
  ));

it("cannot break out of a script tag", () =>
  expect(safeJson({ name: "</script><script>" })).not.toContain("<"));

it("shows booking times in South African time", () => {
  expect(formatDay("2026-12-21T22:30:00Z")).toBe("Tuesday 22 December");
  expect(formatDayShort("2026-12-31T22:30:00Z")).toBe("Fri 1 Jan");
  expect(formatTime("2026-12-21T22:30:00Z")).toBe("00:30");
  expect(new Date(localInputToIso("2026-12-22T08:00")).toISOString()).toBe(
    "2026-12-22T06:00:00.000Z",
  );
});
