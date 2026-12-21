/** Months are "2026-12" in addresses and "2026-12-01" for the API. Days are "2026-12-21". */

const DAY = 86_400_000;
const toDay = (time: number) => new Date(time).toISOString().slice(0, 10);

/** Today in South Africa, which is always two hours ahead of UTC. */
export const localToday = (now = Date.now()) => toDay(now + 2 * 3_600_000);

/** "2026-12" to "2026-12-01". Null for anything else, as it comes from the address. */
export function parseMonth(value: unknown) {
  return typeof value === "string" && /^20\d\d-(0[1-9]|1[0-2])$/.test(value) ? `${value}-01` : null;
}

export function shiftMonth(month: string, by: number) {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return toDay(Date.UTC(year, number - 1 + by, 1));
}

export const monthParam = (month: string) => month.slice(0, 7);

/** Every week, Monday to Sunday, that has at least one day in the month. */
export function weeksOf(month: string) {
  const first = Date.parse(month);
  const after = Date.parse(shiftMonth(month, 1));
  const weeks: { from: string; to: string }[] = [];
  let monday = first - ((new Date(first).getUTCDay() + 6) % 7) * DAY;
  for (; monday < after; monday += 7 * DAY) {
    weeks.push({ from: toDay(monday), to: toDay(monday + 6 * DAY) });
  }
  return weeks;
}

export function formatMonth(month: string) {
  return new Intl.DateTimeFormat("en-ZA", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${month}T00:00:00Z`));
}
