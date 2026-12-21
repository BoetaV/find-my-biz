import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";
import { privacy } from "@/content/privacy";
import { terms } from "@/content/terms";
import type { Section } from "@/content/types";
import { COMPANY, FACTS, LEGAL_REVIEWED } from "@/lib/company";

const backend = (file: string) =>
  readFileSync(join(import.meta.dirname, "../../backend/app", file), "utf8");
const part = (sections: Section[], id: string) =>
  sections
    .find((item) => item.id === id)
    ?.body.flat()
    .join(" ") ?? "";

it("is not called approved while a fact is missing", () => {
  const missing = FACTS.filter((key) => !COMPANY[key].trim());
  expect(LEGAL_REVIEWED && missing).toBeFalsy();
});

it("promises only the periods that the code keeps to", () => {
  // Our words, where they stand, and the line in the backend that makes them true.
  for (const [words, text, file, line] of [
    ["for up to 14 days", part(privacy, "technical"), "core/config.py", "session_days: int = 14"],
    ["for 7 days", part(privacy, "technical"), "services/tracking.py", "ATTRIBUTION_DAYS = 7"],
    ["within 90 days", part(privacy, "reviews"), "services/reviews.py", "timedelta(days=90)"],
    ["30 days after", part(privacy, "keeping"), "jobs/worker.py", "timedelta(days=30)"],
    ["after 12 months", part(privacy, "prospects"), "services/prospects.py", "timedelta(days=365)"],
    ["due after 7 days", part(terms, "plans"), "services/billing.py", "DAYS_TO_PAY = 7"],
    ["unpaid 30 days", part(terms, "plans"), "services/billing.py", "DAYS_UNTIL_ENDED = 30"],
    ["two days after", part(terms, "plans"), "services/billing.py", "DAYS_UNTIL_CHARGE = 2"],
  ] as const) {
    expect(text).toContain(words);
    expect(backend(file), file).toContain(line);
  }
});
