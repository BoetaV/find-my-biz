/** Whole cents to "R1 250.00". A no-break space keeps the amount on one line. */
export function formatRand(cents: number) {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const rand = digits.slice(0, -2).replace(/\B(?=(\d{3})+$)/g, "\u00a0");
  return `${cents < 0 ? "-" : ""}R${rand}.${digits.slice(-2)}`;
}

/** "1 250", "R450,50" or "450.5" to whole cents, without using floats. Null if not an amount. */
export function parseRand(text: string) {
  const match = /^R?(\d{1,6})(?:[.,](\d{1,2}))?$/i.exec(text.replace(/\s/g, ""));
  return match ? Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0")) : null;
}

/** Cents to the plain text used in a form field. */
export function centsToInput(cents: number | null) {
  if (cents === null) return "";
  const digits = String(cents).padStart(3, "0");
  return digits.endsWith("00") ? digits.slice(0, -2) : `${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** "2026-12-21" to "21 December 2026". */
export function formatDate(isoDate: string) {
  return new Intl.DateTimeFormat("en-ZA", { dateStyle: "long", timeZone: "UTC" }).format(
    new Date(`${isoDate}T00:00:00Z`),
  );
}

/** The South African date of a moment. */
export function formatDateOf(moment: string) {
  return new Intl.DateTimeFormat("en-ZA", {
    dateStyle: "long",
    timeZone: "Africa/Johannesburg",
  }).format(new Date(moment));
}

export function whatsappLink(phone: string, message: string) {
  return `https://wa.me/${phone.replace(/\D/g, "")}?text=${encodeURIComponent(message)}`;
}

/** JSON for a script tag. Escaping "<" stops owner text from closing the tag. */
export function safeJson(value: unknown) {
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

const ZONE = "Africa/Johannesburg";
const dayParts = new Intl.DateTimeFormat("en-ZA", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: ZONE,
});
const clock = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: ZONE,
});

function dayText(moment: string, length?: number) {
  const parts = dayParts.formatToParts(new Date(moment));
  const get = (type: string) => parts.find((part) => part.type === type)?.value ?? "";
  // Joined by hand, because browsers differ on the comma and the leading zero.
  return `${get("weekday").slice(0, length)} ${Number(get("day"))} ${get("month").slice(0, length)}`;
}

/** "Monday 21 December". */
export const formatDay = (moment: string) => dayText(moment);

/** "Mon 21 Dec". */
export const formatDayShort = (moment: string) => dayText(moment, 3);

/** "08:00" in South African time, wherever the reader's phone is set. */
export const formatTime = (moment: string) => clock.format(new Date(moment));

/** The value of a datetime-local field, read as South African time (always UTC+2). */
export const localInputToIso = (value: string) => `${value}:00+02:00`;
