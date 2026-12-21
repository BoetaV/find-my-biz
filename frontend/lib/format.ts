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

export function whatsappLink(phone: string, message: string) {
  return `https://wa.me/${phone.replace(/\D/g, "")}?text=${encodeURIComponent(message)}`;
}

/** JSON for a script tag. Escaping "<" stops owner text from closing the tag. */
export function safeJson(value: unknown) {
  return JSON.stringify(value).replace(/</g, "\\u003c");
}
