import { expect, it } from "vitest";
import { formatMonth, localToday, parseMonth, shiftMonth, weeksOf } from "@/lib/month";

it("reads a month from the address", () => {
  expect(parseMonth("2026-12")).toBe("2026-12-01");
  for (const wrong of ["2026-13", "2026-1", "2026-12-01", "x", undefined, ["2026-12"]]) {
    expect(parseMonth(wrong)).toBeNull();
  }
});

it("moves across a year", () => {
  expect(shiftMonth("2026-12-01", 1)).toBe("2027-01-01");
  expect(shiftMonth("2026-01-01", -1)).toBe("2025-12-01");
  expect(formatMonth("2026-12-01")).toBe("December 2026");
});

it("covers a month with whole weeks from Monday to Sunday", () => {
  const weeks = weeksOf("2026-12-01"); // a Tuesday
  expect(weeks).toHaveLength(5);
  expect(weeks[0]).toEqual({ from: "2026-11-30", to: "2026-12-06" });
  expect(weeks.at(-1)).toEqual({ from: "2026-12-28", to: "2027-01-03" });
  expect(weeksOf("2027-02-01")).toHaveLength(4); // starts on a Monday
});

it("knows the day in South Africa", () => {
  expect(localToday(Date.parse("2026-12-21T21:59:00Z"))).toBe("2026-12-21");
  expect(localToday(Date.parse("2026-12-21T22:00:00Z"))).toBe("2026-12-22");
});
